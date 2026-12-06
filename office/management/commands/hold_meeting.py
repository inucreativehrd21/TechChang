"""
주간 편집회의 — 연구팀 6명이 지표를 놓고 다음 주 칼럼 주제·시리즈·개발 방향을 논의하고,
팀장이 안건별 선택지(2~3개)로 정리한다. 관리자는 /lab/admin/ 에서 하나씩 고른다.

사용법:
  python manage.py hold_meeting              # 이번 주(월요일 기준) 회의. 이미 있으면 건너뜀
  python manage.py hold_meeting --force      # 같은 주에 다시 개최 (기존 회의는 남고 새로 생성)
  python manage.py hold_meeting --email a@b  # 회의록 요약 메일

cron (일요일 20:00 → 다음 주 월요일 주차로 기록):
  0 20 * * 0  .../python manage.py hold_meeting --email seunghyunmoon55@gmail.com
"""
import json
import time
import traceback
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.core.management.base import BaseCommand
from django.db import transaction
from office.execution import commit_guard
from django.utils import timezone
from django.utils.html import escape

from common.services.claude import call_tags, track_calls
from office import live, trends
from office.topic_check import check_column_agenda, deadlines_text
from office.model_router import profile
from office.run_context import bounded_run
from office.agents import AGENTS, MEETING_ORDER
from office.models import Decision, Meeting
from office.services import (WEB_TOOLS, ask_agent, ask_agent_json, collect_site_snapshot, log, snapshot_as_text,
                             week_monday)

ROUND1 = (
    '{who} — 지금은 주간 편집회의 1라운드(제안)입니다.\n\n[사이트 지표·현황]\n{brief}\n\n[지금까지 발언]\n{transcript}\n\n'
    '{task}\n5문장 이내로, 회의에서 말하듯 자연스럽게 발언하세요. 목록 기호·헤더 없이 문단으로.'
)
ROUND2 = (
    '{who} — 2라운드(검토·조율)입니다. 1라운드 발언 전체를 읽고, 다른 팀원의 제안에 대해 찬성·우려·보완 의견을 '
    '3문장 이내로 말하세요. 새 제안은 하지 말고 이미 나온 것들의 우선순위를 좁히는 데 집중하세요.\n\n'
    '[사이트 지표·현황]\n{brief}\n\n[발언 기록]\n{transcript}'
)

# 심화·실용을 각각 편성한다. 검색 수요는 실용 안건에서만 순위 근거로 쓴다.
COLUMN_TASK = ('당신 분야에서 같은 발행일에 올릴 두 유형을 따로 제안하세요. '
               'research(학술·기술 심화)는 연구 질문·원리·대안·한계를 탐구하는 후보 2개와 직접 확인할 '
               '논문·공식 기술 문서 등 1차 자료를 제시하세요. 실제 기술 변화와 기초 심화 모두 가능하며 검색량으로 순위를 정하지 마세요. '
               'practical(일상·실용 팁)는 독자가 당장 해결할 문제 후보 2개와 적용 대상·구체적 효용·근거를 제시하세요. '
               '이 유형에만 검색 수요·검색 기회를 소재 선정 참고로 쓰세요. 두 글은 같은 내용의 재포장이면 안 돼요. '
               '최근 발행 칼럼과 무엇이 다른지도 밝히세요.')

TASKS = {
    'lead': ('회의를 열며 지표를 해석해 주세요: 무엇이 늘고 줄었는지, 어떤 분야·형식의 글이 반응이 좋았는지, '
             '이번 주 팀이 탐구할 연구·기술 쟁점과 독자의 실용 문제를 따로 짚으세요. '
             '각 분야에 심화와 실용 1편씩 필요하며 검색 수요로 심화 안건을 밀어내지 마세요.'),
    'hrd': COLUMN_TASK,
    'data': COLUMN_TASK,
    'coding': COLUMN_TASK,
    'checker': ('지금까지 나온 주제 제안 각각에 대해 (1) 기존 발행 칼럼과 핵심 소재가 겹치는지, (2) 실제 근거·출처로 검증 가능한 주제인지 '
                '짧게 판정하세요. 문제 있는 제안은 이름을 지목해 이유를 말하세요.'),
    'charter': ('나온 주제 제안 중 실제 수치·통계로 표나 차트를 만들 수 있는 것과 그렇지 않은 것을 구분해 말하고, '
                '사이트 지표에서 관리자가 봐야 할 숫자 하나를 짚어 주세요.'),
}

SYNTHESIS = (
    '회의가 끝났습니다. 팀장으로서 아래 발언 기록을 결론으로 정리하세요.\n\n[사이트 지표·현황]\n{brief}\n\n[발언 기록]\n{transcript}\n\n'
    '다음 JSON 스키마로만 출력하세요:\n'
    '{{\n'
    '  "summary": "회의 결론 3~4문장",\n'
    '  "decisions": [\n'
    '    {{"kind": "column", "topic": "hrd", "column_track": "research", "question": "다음 주 HRD 심화 주제",\n'
    '      "options": [{{"key": "a", "title": "칼럼 주제(구체적)", "detail": "다룰 관점·근거·예상 출처 한두 문장", "proposed_by": "한빈", '
    '"keywords": ["독자가 네이버에 실제로 칠 검색어 2~3개"]}}, ...2~3개]}},\n'
    '    {{"kind": "column", "topic": "hrd", "column_track": "practical", ...}},\n'
    '    {{"kind": "column", "topic": "data", "column_track": "research", ...}},\n'
    '    {{"kind": "column", "topic": "data", "column_track": "practical", ...}},\n'
    '    {{"kind": "column", "topic": "coding", "column_track": "research", ...}},\n'
    '    {{"kind": "column", "topic": "coding", "column_track": "practical", ...}},\n'
    '    {{"kind": "series", "topic": "", "question": "연재 시리즈 다음 방향", "options": [...2개]}},\n'
    '    {{"kind": "dev", "topic": "", "question": "사이트 개발·개선 우선 과제", "options": [...2~3개]}},\n'
    '    {{"kind": "ops", "topic": "", "question": "운영·보안 점검 과제", "options": [...1~2개]}}\n'
    '  ]\n'
    '}}\n'
    '규칙: 검증관이 중복·검증 불가로 지목한 주제는 options 에 넣지 않는다. 각 option.key 는 a,b,c. '
    '"~까지 원문을 확보하면/못 하면 택하는 안"처럼 아직 손에 없는 자료에 기대는 조건부 선택지는 만들지 않는다 — '
    '모든 선택지는 지금 공개된 원문만으로 쓸 수 있어야 하고, 회의 뒤 검증관이 원문을 직접 열어 확인한다. '
    '세 분야 각각 research/practical 안건 하나씩 총 6개를 반드시 만들고 서로 중복하지 않는다. '
    'research 선택지는 연구 중요성·검증 가능한 1차 자료·원리·비교·한계로 정하고 생활 팁으로 대체하지 않는다. '
    '이후 검색 수요 규칙은 practical 안건에만 적용한다. '
    '[검색 기회]에 그 분야 검색어가 있으면 실용 칼럼 안건의 options 중 최소 1개는 그 검색어를 keywords 에 글자 그대로 넣은 주제로 한다. '
    '[이번 주 트렌드·검색 수요]에 그 분야 후보가 있으면 options 중 최소 1개는 발언에서 나온 트렌드 주제로 하고, 그 후보의 '
    '검색어를 keywords 에 글자 그대로 넣는다. keywords 는 독자가 검색창에 실제로 치는 짧은 한국어 검색어(문장 말고). '
    'dev/ops 는 지표·지적사항에 근거한 구체적 작업으로. 발언에 근거 없는 항목을 만들지 않는다.'
)


def _norm(text: str) -> str:
    return ''.join(str(text).lower().split())


def mark_gsc_targets(decisions, gaps) -> list:
    """선택지의 keywords·제목에 [검색 기회] 검색어가 (공백 무시) 들어 있으면 option['gsc_target'] 을 단다."""
    queries = [g['query'] for g in gaps if g.get('query')]
    hit = []
    for d in decisions:
        if d.get('column_track') == 'research':
            continue
        for o in d.get('options') or []:
            if not isinstance(o, dict):
                continue
            hay = [_norm(k) for k in (o.get('keywords') or []) if isinstance(k, str)] + [_norm(o.get('title', ''))]
            for q in queries:
                nq = _norm(q)
                if nq and any(nq in h for h in hay):
                    o['gsc_target'] = q
                    hit.append(q)
                    break
    return list(dict.fromkeys(hit))


def validate_column_agenda(decisions):
    """한 유형을 생략하거나 제목을 복제해 여섯 안건을 채운 회의는 저장하지 않아요."""
    from community.column_tracks import TRACKS
    expected = {(topic, track) for topic in ('hrd', 'data', 'coding') for track in TRACKS}
    columns = [d for d in decisions if d.get('kind') == 'column']
    pairs = [(d.get('topic'), d.get('column_track')) for d in columns]
    if len(pairs) != 6 or set(pairs) != expected:
        raise ValueError('세 분야의 심화·실용 안건 6개를 각각 한 번씩 정리해야 해요.')
    titles = []
    for d in columns:
        options = [o for o in d.get('options', []) if isinstance(o, dict) and o.get('title')]
        if len(options) < 2:
            raise ValueError('유형별 안건에 서로 다른 선택지가 2개 이상 필요해요.')
        titles.extend(_norm(o['title']) for o in options)
    if len(titles) != len(set(titles)):
        raise ValueError('심화·실용 안건의 제목을 복제해 채울 수 없어요.')


class Command(BaseCommand):
    help = '연구팀 주간 편집회의를 열고 안건별 선택지를 저장합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='같은 주차에 이미 회의가 있어도 새로 개최')
        parser.add_argument('--email', default='', help='회의록 요약을 보낼 주소')
        parser.add_argument('--dry-run', action='store_true', help='API 는 호출하되 DB 에 저장하지 않음')
        parser.add_argument('--recheck', type=int, help='이미 연 회의(번호)의 미결정 칼럼 후보만 원문을 다시 확인')

    def handle(self, *args, **opts):
        # 단계별 실행 기록 — 메일의 "실행 결과" 표가 된다. 폴백은 메일 본문에 담으므로 즉시 알림은 끈다
        self.steps = []
        self.started_at = timezone.localtime()
        with track_calls(alert=False) as calls:
            self.calls = calls
            try:
                meeting = self._recheck(opts['recheck']) if opts.get('recheck') else self._hold(opts)
            except Exception:
                if opts['email'] and not opts['dry_run']:
                    self._send_failure_mail(opts['email'], traceback.format_exc())
                raise
            finally:
                live.finish()
        if meeting and opts['email']:
            self._send_mail(opts['email'], meeting)

    def _step(self, label, fn):
        """fn 을 실행하고 그 안의 Claude 호출을 단계에 묶어 기록한다.
        호출은 꼬리표(step)로 모은다 — 목록 위치로 자르면 병렬로 돈 단계의 호출이 섞인다."""
        started = time.monotonic()
        step = {'label': label, 'ok': False, 'seconds': 0.0, 'calls': [], 'note': ''}
        self.steps.append(step)
        try:
            with call_tags(step=label):
                result = fn()
            step['ok'] = True
            return result
        except Exception as ex:
            step['note'] = f'{type(ex).__name__}: {ex}'[:300]
            raise
        finally:
            step['seconds'] = round(time.monotonic() - started, 1)
            step['calls'] = [c for c in self.calls if c.get('tags', {}).get('step') == label]

    @bounded_run
    def _hold(self, opts):
        # 일요일 저녁에 돌리면 '다음 주' 회의로 기록
        today = timezone.localdate()
        week = week_monday(today + timedelta(days=1)) if today.weekday() == 6 else week_monday(today)
        if not opts['force'] and Meeting.objects.filter(week_start=week).exists():
            self.stdout.write(f'{week} 주차 회의가 이미 있습니다. --force 로 다시 개최할 수 있습니다.')
            return None

        self.week = week
        live.mark('meeting', 'lead')
        self.stdout.write(f'[{timezone.localtime():%H:%M:%S}] {week} 주차 편집회의 소집 — 지표 수집 중...')
        snap = self._step('지표 수집', collect_site_snapshot)
        snap['trends'] = self._step('트렌드 정찰 · 은혜(분석관·팀장)', lambda: self._scout(snap))
        # 제안·결론 모두 집필 시작 시각을 알고 정하게 한다 — 그 뒤에 나올 자료를 기다리는 안은 못 쓴다(office.topic_check)
        brief = (snapshot_as_text(snap) + '\n\n[집필 일정] 각 칼럼은 공개 전날 13시에 집필을 시작해요. '
                 '그 뒤에는 자료를 기다릴 수 없어요. 지금 공개된 원문으로 쓸 수 있는 주제만 제안하세요.\n' + deadlines_text())

        transcript = []
        self.transcript = transcript  # 실패 메일에 "어디까지 말했는지" 남기기 위해

        def tx():
            return '\n'.join(f"{AGENTS[t['agent']]['name']}({AGENTS[t['agent']]['title']}): {t['text']}" for t in transcript) or '(아직 없음)'

        def who(k):
            return f"{AGENTS[k]['name']}({AGENTS[k]['title']})"

        if profile() == 'b':
            # 분야별 제안은 다른 작가의 발언을 읽지 않는다. 검토자는 고정된 제안만 읽는다.
            for key in ('lead', 'hrd', 'data', 'coding'):
                prompt = ROUND1.format(who=who(key), brief=brief, transcript='(독립 제안 단계예요.)', task=TASKS[key])
                text = self._step(f'1라운드 · {who(key)}', lambda: ask_agent(key, prompt, max_tokens=1500))
                transcript.append({'agent': key, 'round': 1, 'text': text})
            proposals = tx()
            for key in ('checker', 'charter', 'critic'):
                task = TASKS.get(key, '독자가 얻을 것과 제안 간의 논리적 충돌만 짚어 주세요.')
                prompt = ROUND2.format(who=who(key), brief=brief, transcript=proposals) + '\n' + task
                text = self._step(f'2라운드 · {who(key)}', lambda: ask_agent(key, prompt, max_tokens=1500))
                transcript.append({'agent': key, 'round': 2, 'text': text})
        else:
            for rnd, template in ((1, ROUND1), (2, ROUND2)):
                for key in MEETING_ORDER:
                    if rnd == 2 and key == 'lead':
                        continue
                    prompt = template.format(who=who(key), brief=brief, transcript=tx(), task=TASKS.get(key, ''))
                    text = self._step(f'{rnd}라운드 · {who(key)}', lambda: ask_agent(key, prompt, max_tokens=1500))
                    transcript.append({'agent': key, 'round': rnd, 'text': text})
                    self.stdout.write(f'  R{rnd} {who(key)}: {text[:60]}...')

        result = self._step('결론 정리 · ' + who('lead'),
                            lambda: ask_agent_json('lead', SYNTHESIS.format(brief=brief, transcript=tx()), max_tokens=8000))
        decisions = [d for d in result.get('decisions', []) if isinstance(d, dict) and d.get('options')]
        validate_column_agenda(decisions)
        self._step('주제 원문 확인 · ' + who('checker'),
                   lambda: self._check_sources(decisions, snap.get('all_column_titles') or []))
        self._step('검색 수요 측정·추천', lambda: self._rank(decisions))
        self._step('검색 기회 반영 점검', lambda: self._attach_gsc_targets(decisions, snap.get('gsc_gaps') or []))
        summary = str(result.get('summary', '')).strip()
        self.stdout.write(f'  결론: {summary[:80]}... / 안건 {len(decisions)}건')

        if opts['dry_run']:
            self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2)[:3000])
            return None

        return self._step('회의록·안건 저장', lambda: self._save(week, brief, transcript, snap, summary, decisions))

    def _scout(self, snap):
        """회의 전 트렌드 정찰(office/trends.py). 실패해도 회의는 계속 — 단계 메모에 남긴다."""
        titles = (snap or {}).get('all_column_titles') or []
        tr = trends.scout(titles, who='은혜(분석관·팀장)', tools=WEB_TOOLS,
                          ask_json=lambda p, tools: ask_agent_json('lead', p, max_tokens=5000, tools=tools))
        n = sum(len(v) for v in tr.get('fields', {}).values())
        src = tr.get('sources') or {}
        self.steps[-1]['note'] = (f"후보 {n}개 · GeekNews {src.get('geeknews', 0)} · 구글 트렌드 {src.get('google_trends', 0)}"
                                  + (f" · {trends.UNIT_LABEL[tr['unit']]}" if tr.get('unit') else '')
                                  + (f" · {tr['note']}" if tr.get('note') else ''))
        return tr

    def _check_sources(self, decisions, recent):
        """후보마다 지금 열리는 1차 자료가 있는지 검증관이 웹에서 확인한다(office.topic_check). 못 쓰는 후보는 대체하거나 잠근다."""
        self.steps[-1]['note'] = check_column_agenda(
            decisions, lambda p: ask_agent_json('checker', p, max_tokens=6000, tools=WEB_TOOLS), recent=recent)

    def _recheck(self, meeting_id):
        """이미 연 회의의 미결정 칼럼 안건을 다시 확인한다(--recheck). 고른 안건은 잠겨 있어 건드리지 않는다."""
        meeting = Meeting.objects.get(pk=meeting_id)
        recent = (meeting.snapshot or {}).get('all_column_titles') or []
        for d in meeting.decisions.filter(kind='column', chosen_key=''):
            item = {'kind': 'column', 'topic': d.topic, 'column_track': d.column_track, 'options': list(d.options)}
            note = self._step(f'원문 재확인 · {d.question}',
                              lambda: check_column_agenda([item], lambda p: ask_agent_json(
                                  'checker', p, max_tokens=6000, tools=WEB_TOOLS), recent=recent))
            trends.rank_options([item])
            with transaction.atomic():
                fresh = Decision.objects.select_for_update().get(pk=d.pk)
                if fresh.chosen_key:          # 확인하는 동안 관리자가 골랐으면 그대로 둔다
                    continue
                fresh.options = [self._clean_option(o, i) for i, o in enumerate(item['options'][:3])]
                fresh.save(update_fields=['options'])
            self.stdout.write(f'  {d.question}: {note}')
        return None

    def _rank(self, decisions):
        """칼럼 선택지를 검색 수요 순으로 세우고 1위에 '추천'을 단다."""
        r = trends.rank_options(decisions)
        self.steps[-1]['note'] = (f"측정 {r['measured']}개 · {trends.UNIT_LABEL[r['unit']]}" if r['measured']
                                  else '검색 수요 측정 안 됨(키 없음·호출 실패·검색어 없음)')

    def _attach_gsc_targets(self, decisions, gaps):
        """선택지 keywords 가 [검색 기회] 검색어와 맞으면 표시한다. 한 건도 없으면 단계 메모에 남긴다(메일 실행 결과)."""
        targets = mark_gsc_targets(decisions, gaps)
        if gaps and not targets:
            self.steps[-1]['note'] = f'검색 기회 {len(gaps)}개 중 안건에 반영된 검색어 없음'
        elif targets:
            self.steps[-1]['note'] = '반영: ' + ', '.join(targets)[:200]

    @staticmethod
    def _clean_option(o, i):
        clean = {'key': o.get('key') or 'abc'[i], 'title': str(o['title'])[:200],
                 'detail': str(o.get('detail', ''))[:600], 'proposed_by': str(o.get('proposed_by', ''))[:20],
                 'keywords': [str(k)[:30] for k in (o.get('keywords') or [])][:3],
                 'demand_note': str(o.get('demand_note', ''))[:160],
                 'demand': o.get('demand') if isinstance(o.get('demand'), (int, float)) else None,
                 'recommended': bool(o.get('recommended')),
                 'gsc_target': str(o.get('gsc_target', ''))[:60]}
        if 'checked' in o:      # 원문 확인 결과(office.topic_check) — 예전 회의 후보에는 없다
            clean.update(checked=bool(o['checked']), check_note=str(o.get('check_note', ''))[:200],
                         sources=list(o.get('sources') or [])[:4])
        return clean

    @transaction.atomic
    @commit_guard()
    def _save(self, week, brief, transcript, snap, summary, decisions):
        meeting = Meeting.objects.create(week_start=week, briefing=brief, transcript=transcript,
                                         snapshot=snap, summary=summary)
        for d in decisions:
            opts_clean = [self._clean_option(o, i) for i, o in enumerate(d['options'][:3])
                          if isinstance(o, dict) and o.get('title')]
            if not opts_clean:
                continue
            Decision.objects.create(
                meeting=meeting, kind=d.get('kind', 'dev') if d.get('kind') in dict(Decision.KIND_CHOICES) else 'dev',
                topic=d.get('topic', '') if d.get('topic') in ('hrd', 'data', 'coding') else '',
                column_track=d.get('column_track', '') if d.get('kind') == 'column' else '',
                question=str(d.get('question', ''))[:300], options=opts_clean,
            )
        # 연구원별 1라운드 발언을 작업 기록으로 (연구실 말풍선에서 "회의에서 한 말"로 보이게)
        for t in transcript:
            if t['round'] == 1 and t['agent'] != 'lead':
                log(t['agent'], 'meeting', f"편집회의 발언: {t['text'][:120]}", meeting=meeting)
        log('lead', 'meeting', f'{week} 주차 편집회의 종료 — 안건 {meeting.decisions.count()}건, 관리자 결정 대기', meeting=meeting)
        self.stdout.write(self.style.SUCCESS(f'회의 저장 완료 (id={meeting.id}, 안건 {meeting.decisions.count()}건)'))
        return meeting

    # ───────────────────────────── 메일
    # 섹션은 (제목, 텍스트 본문, HTML 본문) 묶음으로 만들어 평문·HTML 두 판을 같은 순서로 낸다.
    def _send_mail(self, to, meeting):
        decisions = list(meeting.decisions.all())
        usage = self._usage()
        sections = [
            ('결론 요약', meeting.summary or '(요약 없음)', _br(meeting.summary or '(요약 없음)')),
            self._execution_section(usage),
            self._decisions_section(decisions),
            self._transcript_section(meeting.transcript),
            ('지표 브리핑 (회의에 제공된 자료)', meeting.briefing, f'<pre style="{PRE}">{escape(meeting.briefing)}</pre>'),
        ]
        warn = ''
        if usage['codex']:
            warn += f" · Codex 구독 {usage['codex']}회"
        if usage['api_fallbacks']:
            warn += f" · ⚠ API 폴백 {usage['api_fallbacks']}회"
        subject = f'[TechChang] {meeting.week_start} 편집회의 결과 — 결정 {len(decisions)}건 대기{warn}'
        lead = f'{meeting.week_start} 주차 편집회의가 끝났습니다. 안건 {len(decisions)}건이 결정을 기다립니다.'
        self._deliver(to, subject, lead, sections)

    def _send_failure_mail(self, to, tb):
        usage = self._usage()
        week = getattr(self, 'week', '')
        transcript = getattr(self, 'transcript', [])
        failed = next((s for s in reversed(self.steps) if not s['ok']), None)
        where = failed['label'] if failed else '단계 밖(준비·메일 단계)'
        sections = [
            ('실패 지점', f'{where}\n\n{tb[-3000:]}', f'<b>{escape(where)}</b><pre style="{PRE}">{escape(tb[-3000:])}</pre>'),
            self._execution_section(usage),
        ]
        if transcript:
            sections.append(self._transcript_section(transcript))
        lead = (f'{week} 주차 편집회의가 도중에 실패해 회의록이 저장되지 않았습니다. '
                '원인을 확인한 뒤 `manage.py hold_meeting --force` 로 다시 열 수 있습니다.')
        self._deliver(to, f'[TechChang] {week} 편집회의 실패 — {where}', lead, sections)

    def _usage(self):
        calls = self.calls
        return {
            'total': len(calls),
            'cli': sum(1 for c in calls if c['backend'] == 'cli'),
            'codex': sum(1 for c in calls if c['backend'] == 'codex_cli'),
            'api': sum(1 for c in calls if c['backend'] == 'api'),
            'api_fallbacks': sum(1 for c in calls if c['backend'] == 'api' and c['fallback']),
            'errors': sum(1 for c in calls if not c['backend']),
            'fallbacks': sum(1 for c in calls if c['fallback']),
            'reasons': sorted({c['fallback'] for c in calls if c['fallback']}),
            'input': sum(c['input_tokens'] or 0 for c in calls),
            'output': sum(c['output_tokens'] or 0 for c in calls),
            'seconds': round((timezone.localtime() - self.started_at).total_seconds()),
        }

    def _execution_section(self, u):
        mins, secs = divmod(u['seconds'], 60)
        head = (f"AI 호출 {u['total']}회 — Claude 구독 {u['cli']}회 · Codex 구독 {u['codex']}회 · API {u['api']}회"
                f"{' · 실패 ' + str(u['errors']) + '회' if u['errors'] else ''} / "
                f"토큰 입력 {u['input']:,} · 출력 {u['output']:,} / 총 소요 {mins}분 {secs}초")
        if u['api_fallbacks']:
            fb = f"⚠ API 폴백 {u['api_fallbacks']}회 (과금 발생). 사유:\n" + '\n'.join(f'- {r}' for r in u['reasons'])
        elif u['codex']:
            fb = f"Codex 구독으로 {u['codex']}회 처리했어요. 유료 API 폴백은 없어요.\n" + '\n'.join(f'- {r}' for r in u['reasons'])
        elif u['fallbacks']:
            fb = '구독 호출 실패:\n' + '\n'.join(f'- {r}' for r in u['reasons'])
        else:
            fb = '폴백 없음 — 모든 호출이 구독 경로로 처리되었습니다.' if u['cli'] else 'CLI 백엔드를 쓰지 않았습니다(CLAUDE_BACKEND=api).'

        rows_txt, rows_html = [], []
        for s in self.steps:
            backends = '·'.join(c['backend'] or '실패' for c in s['calls']) or '-'
            if any(c['fallback'] for c in s['calls']):
                backends += ' (폴백)'
            tokens = (f"{sum(c['input_tokens'] or 0 for c in s['calls']):,}/{sum(c['output_tokens'] or 0 for c in s['calls']):,}"
                      if s['calls'] else '-')
            result = '성공' if s['ok'] else '실패'
            rows_txt.append(f"  {result} | {s['label']} | {backends} | {s['seconds']}s | {tokens}"
                            + (f" | {s['note']}" if s['note'] else ''))
            color = '#15803d' if s['ok'] else '#b91c1c'
            rows_html.append(
                f'<tr><td style="{TD};color:{color};font-weight:600">{result}</td><td style="{TD}">{escape(s["label"])}'
                + (f'<br><small style="color:#b91c1c">{escape(s["note"])}</small>' if s['note'] else '')
                + f'</td><td style="{TD}">{escape(backends)}</td><td style="{TD};text-align:right">{s["seconds"]}s</td>'
                f'<td style="{TD};text-align:right">{tokens}</td></tr>')

        text = f"{head}\n{fb}\n\n  결과 | 단계 | 경로 | 소요 | 토큰(입/출)\n" + '\n'.join(rows_txt)
        fb_color = '#b45309' if u['fallbacks'] else '#15803d'
        th = ''.join(f'<th style="{TD};background:#f3f4f6;text-align:left">{h}</th>'
                     for h in ('결과', '단계', '경로', '소요', '토큰(입/출)'))
        html = (f'<p style="margin:0 0 6px">{escape(head)}</p>'
                f'<p style="margin:0 0 10px;color:{fb_color};font-weight:600">{_br(fb)}</p>'
                f'<table style="border-collapse:collapse;width:100%;font-size:13px"><tr>{th}</tr>'
                + ''.join(rows_html) + '</table>')
        return '실행 결과', text, html

    def _decisions_section(self, decisions):
        txt, html = [], []
        for d in decisions:
            label = f"[{d.get_kind_display()}{' · ' + d.topic if d.topic else ''}{' · ' + d.get_column_track_display() if d.kind == 'column' else ''}] {d.question}"
            txt.append(label)
            html.append(f'<p style="margin:14px 0 4px;font-weight:600">{escape(label)}</p><ul style="margin:0;padding-left:20px">')
            for o in d.options:
                by = f" — 제안 {o['proposed_by']}" if o.get('proposed_by') else ''
                star = '★ 추천(검색 수요 1위) ' if o.get('recommended') else ''
                txt.append(f"  ({o['key']}) {star}{o['title']}{by}")
                if o.get('detail'):
                    txt.append(f"      {o['detail']}")
                if o.get('demand_note'):
                    txt.append(f"      ▸ {o['demand_note']}")
                if o.get('gsc_target'):
                    txt.append(f"      🔎 검색 기회 겨냥: {o['gsc_target']}")
                check = (f"고를 수 없음 — {o.get('check_note', '')}" if o.get('checked') is False
                         else f"원문 확인 {len(o.get('sources') or [])}건" if o.get('checked') else '')
                if check:
                    txt.append(f"      ✔ {check}" if o.get('checked') else f"      ✖ {check}")
                html.append(f'<li style="margin-bottom:6px"><b>({escape(o["key"])}) '
                            + ('<span style="color:#4f46e5">★ 추천</span> ' if o.get('recommended') else '')
                            + f'{escape(o["title"])}</b>'
                            f'<span style="color:#6b7280">{escape(by)}</span>'
                            + (f'<br><span style="color:#374151">{escape(o["detail"])}</span>' if o.get('detail') else '')
                            + (f'<br><span style="color:{"#047857" if o.get("checked") else "#b45309"};font-size:12px">'
                               f'{escape(check)}</span>' if check else '')
                            + (f'<br><span style="color:#4f46e5;font-size:12px">▸ {escape(o["demand_note"])}</span>'
                               if o.get('demand_note') else '')
                            + (f'<br><span style="color:#047857;font-size:12px">🔎 검색 기회 겨냥: {escape(o["gsc_target"])}</span>'
                               if o.get('gsc_target') else '')
                            + '</li>')
            txt.append('')
            html.append('</ul>')
        link = f'{SITE}/lab/admin/'
        txt.append(f'결정하러 가기: {link}')
        html.append(f'<p style="margin-top:14px"><a href="{link}">결정하러 가기 →</a></p>')
        return f'안건과 선택지 ({len(decisions)}건)', '\n'.join(txt), ''.join(html)

    def _transcript_section(self, transcript):
        txt, html = [], []
        for rnd, title in ((1, '1라운드 — 제안'), (2, '2라운드 — 검토·조율')):
            turns = [t for t in transcript if t.get('round') == rnd]
            if not turns:
                continue
            txt.append(f'■ {title}')
            html.append(f'<p style="margin:14px 0 6px;font-weight:700">{title}</p>')
            for t in turns:
                a = AGENTS.get(t['agent'], {'name': t['agent'], 'title': ''})
                txt += [f"{a['name']}({a['title']}):", t['text'], '']
                html.append(f'<div style="margin:0 0 10px;padding:8px 12px;border-left:3px solid #4f46e5;background:#f9fafb">'
                            f'<b>{escape(a["name"])}</b> <span style="color:#6b7280">{escape(a["title"])}</span>'
                            f'<div style="margin-top:4px">{_br(t["text"])}</div></div>')
        return '회의 내용 (발언 전문)', '\n'.join(txt), ''.join(html)

    def _deliver(self, to, subject, lead, sections):
        text = [lead, '']
        html = [f'<div style="font-family:-apple-system,Segoe UI,Malgun Gothic,sans-serif;font-size:14px;'
                f'line-height:1.6;color:#111827;max-width:760px"><p>{escape(lead)}</p>']
        for n, (title, body_txt, body_html) in enumerate(sections, 1):
            text += [f'{"=" * 8} {n}. {title} {"=" * 8}', body_txt, '']
            html.append(f'<h3 style="margin:28px 0 8px;padding-bottom:4px;border-bottom:2px solid #e5e7eb">'
                        f'{n}. {escape(title)}</h3>{body_html}')
        html.append('</div>')
        try:
            msg = EmailMultiAlternatives(subject=subject, body='\n'.join(text),
                                         from_email=settings.DEFAULT_FROM_EMAIL, to=[to])
            msg.attach_alternative(''.join(html), 'text/html')
            msg.send()
            self.stdout.write(f'메일 발송 → {to}')
        except Exception as ex:  # noqa: BLE001
            self.stderr.write(f'메일 발송 실패: {ex}')


SITE = 'https://techchang.com'
TD = 'padding:6px 8px;border:1px solid #e5e7eb;vertical-align:top'
PRE = 'white-space:pre-wrap;font-size:12px;background:#f9fafb;padding:10px;border-radius:6px'


def _br(text):
    return escape(text).replace('\n', '<br>')
