"""편집회의 칼럼 후보의 원문 사전 확인 — 지금 열리는 원문으로 쓸 수 있는 주제만 고를 수 있게 한다(2026-12-06 운영자 요청).

왜: 12-06 회의 선택지에 '화요일까지 실태조사 원문을 확보한 경우에만 택하는 안'이 깔렸다. 화요일 공개분은 월요일 13시에
집필이 시작되므로(office.schedule 전날 준비) 그때까지 자료를 기다리는 안은 고를 수 없다. 회의 결론 뒤 검증관이 후보마다 웹에서
1차 자료를 직접 열어 보고, 쓸 수 없는 후보는 지금 확보된 원문으로 쓸 수 있는 대체 주제로 바꾼다. 확인을 통과하지 못한 후보는
checked=False 로 남아 관리 화면에서 고를 수 없다(decision_review). 확인한 원문은 집필 의뢰에 함께 넘어간다(pipeline.decision_choice).
"""
from __future__ import annotations

import re
from datetime import datetime, time, timedelta

from django.utils import timezone

# 아직 확보하지 못한 자료에 기대는 조건부 안 — 확인을 통과했다고 답해도 고를 수 없다
CONDITIONAL_RE = re.compile(r'(까지|전에|뒤에|후에)\s*\S*\s*(원문|자료|번호|공고|수치)?\S*\s*(을|를)?\s*'
                            r'(확보|특정|찾|확인|나오|발표)\S*\s*(한|된|하면|되면|경우)|'
                            r'(찾지|확보하지|특정하지|확인하지)\s*못(하면|한\s*경우|했을)|경우에만\s*택', re.S)
URL_RE = re.compile(r'^https?://[^\s<>"\']+$')
PREP_HOUR = 13
MAX_SOURCES = 4
WEEKDAYS = '월화수목금토일'

PROMPT = (
    '하경(검증관) — 편집회의가 정리한 칼럼 주제 후보를 관리자가 고르기 전에 확인합니다.\n\n'
    '[분야·유형] {label}\n[일정] {start} 집필 시작 → {slot} 공개. 집필 시작 뒤에는 자료를 더 기다릴 수 없습니다.\n'
    '[최근 발행 칼럼]\n{recent}\n\n[후보]\n{options}\n\n'
    '후보마다 웹 검색·열람으로 글의 핵심 주장을 받칠 1차 자료(논문·공식 문서·정부 보도자료·통계 원문·공식 저장소)를 지금 직접 찾아 여세요. '
    '지금 열리는 원문만으로 제목의 결론까지 쓸 수 있으면 feasible=true, 연 원문의 제목과 주소를 sources 에 적습니다(검색 결과 요약만 보고 적지 말 것). '
    '원문을 못 찾았거나, 아직 나오지 않은 공고·자료를 기다려야 하거나, "~까지 확보하면/못 하면" 같은 조건이 붙은 후보는 feasible=false 입니다. '
    'false 인 후보는 같은 분야·유형에서 지금 확보한 원문으로 쓸 수 있는 대체 주제를 replacement 로 내세요 — 최근 칼럼과 겹치지 않고, '
    '조건 문구 없이, 연 원문을 sources 에 적습니다. 대체할 주제가 없으면 null.\n'
    '출력 JSON: {{"options": [{{"key": "a", "feasible": true, "reason": "판정 이유 한 문장", '
    '"sources": [{{"title": "원문 제목", "url": "https://..."}}], '
    '"replacement": null 또는 {{"title": "구체적 주제", "detail": "관점·근거 한두 문장", "keywords": ["검색어"], '
    '"reason": "쓸 수 있는 이유 한 문장", "sources": [{{"title": "", "url": "https://..."}}]}}}}]}}'
)


def schedule_line(topic: str, now=None) -> tuple[datetime, datetime]:
    """그 분야 다음 공개 시각과 집필 시작 시각(전날 13시)."""
    from .schedule import column_slot
    slot = column_slot(topic, now)
    start = timezone.make_aware(datetime.combine(timezone.localtime(slot).date() - timedelta(days=1), time(PREP_HOUR)))
    return start, slot


def _fmt(at) -> str:
    at = timezone.localtime(at)
    return f'{at:%m/%d}({WEEKDAYS[at.weekday()]}) {at:%H:%M}'


def deadlines_text(now=None) -> str:
    """회의 프롬프트용 — 분야별 집필 시작·공개 시각."""
    from common.management.commands.auto_write_columns import TOPICS
    lines = []
    for topic in ('hrd', 'data', 'coding'):
        start, slot = schedule_line(topic, now)
        lines.append(f'- {TOPICS[topic]["label"]}: {_fmt(start)} 집필 시작 → {_fmt(slot)} 공개')
    return '\n'.join(lines)


def _sources(raw) -> list:
    out = []
    for s in raw if isinstance(raw, list) else []:
        if isinstance(s, dict) and URL_RE.match(str(s.get('url', '')).strip()):
            out.append({'title': str(s.get('title', ''))[:120], 'url': str(s['url']).strip()[:300]})
    return out[:MAX_SOURCES]


def _accept(option: dict, reason: str, sources: list) -> dict:
    """원문이 있고 조건부가 아니면 checked=True. 아니면 고를 수 없는 후보로 남긴다."""
    text = f"{option.get('title', '')} {option.get('detail', '')}"
    if CONDITIONAL_RE.search(text):
        return {**option, 'checked': False, 'check_note': '아직 확보하지 못한 자료에 기대는 조건부 안이라 고를 수 없어요.'}
    if not sources:
        return {**option, 'checked': False, 'check_note': (reason or '지금 열리는 원문을 찾지 못했어요.')[:200]}
    return {**option, 'checked': True, 'check_note': reason[:200], 'sources': sources}


def check_agenda(decision: dict, ask_json, *, recent=(), now=None) -> dict:
    """안건 하나의 후보를 확인해 decision['options'] 를 바꾼다. 반환: {'checked': 고를 수 있는 수, 'replaced': 대체 수}."""
    from common.management.commands.auto_write_columns import TOPICS
    from .editorial import LABELS
    options = [o for o in decision.get('options') or [] if isinstance(o, dict) and o.get('title')]
    start, slot = schedule_line(decision['topic'], now)
    listing = '\n'.join(f"- {o.get('key')}: {o['title']} — {o.get('detail', '')}" for o in options)
    try:
        result = ask_json(PROMPT.format(
            label=f"{TOPICS[decision['topic']]['label']} · {LABELS.get(decision.get('column_track'), '')}",
            start=_fmt(start), slot=_fmt(slot), recent='\n'.join(f'- {t}' for t in list(recent)[:30]) or '(없음)',
            options=listing))
        verdicts = {str(v.get('key')): v for v in result.get('options', []) if isinstance(v, dict)}
    except Exception as exc:  # noqa: BLE001 — 확인 실패면 고를 수 없게만 두고 회의는 저장한다
        decision['options'] = [{**o, 'checked': False, 'check_note': f'원문 확인 실패: {str(exc)[:120]}'} for o in options]
        return {'checked': 0, 'replaced': 0, 'error': str(exc)[:200]}
    out, replaced = [], 0
    for o in options:
        v = verdicts.get(str(o.get('key'))) or {}
        if v.get('feasible') is True:
            out.append(_accept(o, str(v.get('reason', '')), _sources(v.get('sources'))))
            continue
        rep = v.get('replacement')
        if isinstance(rep, dict) and rep.get('title'):
            new = {'title': str(rep['title']), 'detail': str(rep.get('detail', '')), 'proposed_by': '하경',
                   'keywords': [str(k) for k in (rep.get('keywords') or []) if isinstance(k, str)][:3]}
            accepted = _accept(new, str(rep.get('reason', '')), _sources(rep.get('sources')))
            if accepted['checked']:
                out.append(accepted)
                replaced += 1
                continue
        out.append({**o, 'checked': False, 'check_note': str(v.get('reason') or '지금 열리는 원문으로 쓸 수 있는지 확인하지 못했어요.')[:200]})
    out.sort(key=lambda o: not o['checked'])           # 고를 수 있는 후보를 앞에
    for i, o in enumerate(out[:3]):
        o['key'] = 'abc'[i]
    decision['options'] = out[:3]
    return {'checked': sum(o['checked'] for o in out[:3]), 'replaced': replaced}


def check_column_agenda(decisions, ask_json, *, recent=(), now=None) -> str:
    """회의의 칼럼 안건 전부를 확인하고 단계 메모를 돌려준다."""
    notes = []
    for d in decisions:
        if d.get('kind') != 'column' or d.get('topic') not in ('hrd', 'data', 'coding'):
            continue
        r = check_agenda(d, ask_json, recent=recent, now=now)
        notes.append(f"{d['topic']}·{d.get('column_track', '')} {r['checked']}개"
                     + (f"(대체 {r['replaced']})" if r['replaced'] else '') + (' 확인 실패' if r.get('error') else ''))
    return ' · '.join(notes)


def selectable(option) -> bool:
    """관리자가 고를 수 있는 후보 — 원문 확인을 거치지 않은 예전 회의 후보는 그대로 둔다."""
    return isinstance(option, dict) and option.get('checked') is not False
