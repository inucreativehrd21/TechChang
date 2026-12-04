"""연재 회차를 연구실 검증을 거쳐 만든다 — 새 회차 발행과 기존 회차 리메이크 공용.

칼럼(office_publish)과 같은 연구원·같은 기록(ColumnDraft·WorkLog·StageRun)을 쓰므로 연구실 화면과
운영진용 제작 기록에서 확인할 수 있다. 흐름:

  집필(윤성) → 자동 점검(코드) → 팩트체크(하경: 코드·명령·API 를 웹에서 공식 문서와 대조)
  → 지적 반영 → 평론(예원) → 편집 심사(승현, 100점·80점 이상 발행·프리미엄) → 미달이면 1회 보완·재심
  → 통과: 발행(새 회차) 또는 제자리 갱신(리메이크) / 미달: 보류 — 운영자가 /lab/admin/ 에서 판단

심사 기준표만 연재용(SERIES_RUBRIC)이다. 칼럼 기준(필수 섹션·공표 통계·차트)으로 재면 연재 회차는
부당하게 감점된다. 연재는 '따라 하면 실제로 되는가'와 '구체적인가'가 핵심이다.
리메이크는 심사를 통과했을 때만 덮어쓴다 — 발행된 글을 더 나쁜 판본으로 바꾸지 않는다.
"""
from __future__ import annotations

import json
import logging
import re
import statistics
import textwrap
from contextlib import nullcontext

from django.utils import timezone

from community.series_catalog import (DEFAULT_OUTLINE_LABELS, OUTLINES, REQUIRED_HEADINGS, SERIES, STRUCTURES,
                                      source_block)

from . import live
from . import pipeline as P
from .agents import AGENTS, TOPIC_AGENT
from .models import ColumnDraft
from . import review_protocol as R
from .recorder import StageRecorder
from .services import WEB_TOOLS, ask_agent, ask_agent_json, audit_style, log

logger = logging.getLogger(__name__)

TOPIC_KEY = 'coding'          # 두 연재 모두 프로그래밍 — 집필은 프로그래밍 칼럼니스트(윤성)
SERIES_RUBRIC = {
    'accuracy':     (0.30, '정확성 — 코드·명령·API가 실제 현재 버전과 맞고 그대로 따라 하면 동작하는지, 사실 주장의 근거'),
    'concreteness': (0.25, '구체성 — 실제 코드·실행 결과·에러 메시지·예시로 보여 주는지, 같은 말을 되풀이하지 않았는지(길이 자체는 평가하지 않음)'),
    'clarity':      (0.20, '이해 쉬움 — 입문자 눈높이, 용어를 비유와 정의로 풀었는지, 단계 사이에 비약이 없는지'),
    'practice':     (0.15, '실습 가능성 — 직접 해보기·미션을 독자가 실제로 따라 할 수 있는 크기와 안내로 줬는지'),
    'continuity':   (0.10, '연속성 — 지난 회차를 잇고 다음 회차로 넘기는지, 이미 설명한 것을 되풀이하지 않는지'),
}
MIN_CHARS = {'django': 2200, 'agent': 1600}
# 권장 분량은 '이 정도는 써야 한다'는 하한 안내일 뿐 — 길다고 감점하지 않는다(2026-10-11 운영자 지시)
TARGET = {'django': '2,600자 이상', 'agent': '1,800자 이상'}
MAX_TOKENS = 16000

CHECK_PROMPT = (
    '연재 회차 팩트체크입니다. 문체·구성은 평가하지 말고 아래만 확인하세요.\n'
    '(1) 코드·설치 명령·라이브러리·API 이름과 사용법이 실제로 존재하고 현재 버전과 맞는가 — 웹 검색으로 공식 문서를 확인\n'
    '(2) 코드를 그대로 따라 하면 동작하는가(빠진 import·설정, 오타, 존재하지 않는 옵션)\n'
    '(3) 수치·사실 주장에 근거가 있는가\n'
    '(4) 테크창 코드·연구실에 대한 서술이 아래 자료(발췌·사실 자료)와 맞는가\n'
    '(5) 회차 번호·다음 편 예고·연재 지도가 아래 전체 목차와 맞는가 — 어긋나면 critical\n\n'
    '{toc}{context}{sources}\n[원고]\nTITLE: {subject}\n{content}\n\n'
    '출력 JSON: {{"verdict": "pass" 또는 "revise", '
    '"claims": [{{"claim": "확인한 주장·코드 요약", "status": "verified|unverifiable|wrong|outdated", '
    '"note": "근거(공식 문서 URL) 또는 정확한 수정안"}}], '
    '"critical": ["그대로 따라 하면 실행이 안 되거나 사실이 틀린 항목 요약 — 없으면 빈 배열"]}}\n'
    '확인한 주요 주장 4~10개를 claims 에 넣고, wrong·outdated·unverifiable 이 하나라도 있으면 revise.'
)

FIX_PROMPT = (
    '{who} 아래 지적이 나왔습니다. **지적된 곳만** 고쳐 회차 전체를 다시 내보내세요. '
    '통과한 부분과 회차 구조는 그대로 두고, 분량을 줄이지 마세요.\n\n[지적]\n{issues}\n\n'
    '[현재 원고]\nTITLE: {subject}\n---\n{content}\n\n{structure}'
)

QA_PROMPT = (
    '연재 회차 편집 심사입니다. 기준표의 항목마다 1~5점(5=탁월, 4=발행 가능, 3=보완 필요, 2 이하=미흡)을 매기세요.\n'
    '총점과 발행 여부는 시스템이 계산합니다.\n\n'
    '[시리즈] {series} — 독자: {audience}\n[이 회차의 목표]\n{plan}\n\n'
    '[팩트체크 보고]\n{check}\n\n[평론가 의견]\n{critique}\n\n'
    '[분량] {length}자 (권장 {target}) · [문체] {style}\n'
    '**분량이 길다는 이유로 감점하거나 "분량을 줄이라"고 지적하지 마세요.** 길이는 결함이 아닙니다. '
    '같은 내용이 되풀이될 때만 "어디가 무엇과 반복되는지"를 짚으세요.\n\n[기준표]\n{rubric}\n\n'
    '[원고]\nTITLE: {subject}\n{content}\n\n'
    '치명 결함 코드(해당할 때만): code_wrong(따라 하면 동작하지 않는 코드), fabricated(지어낸 API·사실), '
    'off_plan(이 회차의 목표와 다른 내용).\n'
    '출력 JSON: {{"scores": {{"accuracy": 1-5, "concreteness": 1-5, "clarity": 1-5, "practice": 1-5, '
    '"continuity": 1-5}}, "fatal": [], "issues": ["어디를 어떻게 고칠지 구체적 지시"], '
    '"strengths": "잘한 점 한두 문장", "notes": "총평 한 문장"}}'
)

REMAKE_RULE = (
    '\n[리메이크 — 이미 발행된 회차를 더 구체적이고 자세하게 다시 씁니다]\n'
    '- 흐름과 핵심 비유는 살리되, 추상적인 설명을 실제 코드·실행 결과·화면·에러 메시지로 바꾸세요.\n'
    '- 기존 회차의 연재 지도·회차 번호·예고가 위 전체 목차와 다르면 **목차를 따르세요**(기존 글보다 목차가 우선).\n'
    '- 테크창 실제 코드 발췌가 있으면 예제를 그 코드로 바꾸고 파일 경로를 밝히세요.\n'
    '- 각 단계에서 "왜 이렇게 되는지"를 한 번 더 파고들고, 직접 해보기를 단계별 체크리스트로 만드세요.\n'
    '- 분량은 {target}(상한 없음). 같은 말을 되풀이해 늘리지만 마세요.\n\n'
    '[기존 회차]\nTITLE: {subject}\n---\n{content}\n'
)


# ───────────────────────────── 점수
def series_rubric_text() -> str:
    return '\n'.join(f'- {k} ({int(w * 100)}%): {desc}' for k, (w, desc) in SERIES_RUBRIC.items())


def compute_series_score(scores: dict) -> int:
    total = 0.0
    for key, (weight, _) in SERIES_RUBRIC.items():
        try:
            v = float(scores.get(key, 0))
        except (TypeError, ValueError):
            v = 0.0
        total += weight * min(5.0, max(1.0, v)) / 5 * 100
    return round(total)


def _median_scores(panel: list) -> dict:
    out = {}
    for key in SERIES_RUBRIC:
        vals = [float(qa['scores'][key]) for qa in panel
                if isinstance(qa.get('scores'), dict) and str(qa['scores'].get(key, '')).replace('.', '', 1).isdigit()]
        if vals:
            out[key] = statistics.median(vals)
    return out


# ───────────────────────────── 도우미
def episode_label(key: str, no: int) -> str:
    """서명에 들어가는 회차 표기. '총 9편 중'(0편 제외 계산)은 목차(0~9편, 10회)와 어긋나 검증관이
    매번 치명 결함으로 잡았다(2026-10-10 Django 1·2편 보류) — 범위와 회수를 함께 적는다."""
    last, count = OUTLINES[key][-1]['no'], len(OUTLINES[key])
    return '0편 · 오리엔테이션' if no == 0 else f'{no}편 (0~{last}편, 총 {count}회)'


def structure(key: str, no: int) -> str:
    return STRUCTURES[key].format(series_title=SERIES[key]['title'], episode_label=episode_label(key, no))


def outline_of(key: str, no: int) -> dict | None:
    return next((o for o in OUTLINES[key] if o['no'] == no), None)


def toc_text(key: str, no: int) -> str:
    """연재 전체 목차 — 회차 번호·예고·'연재 지도'가 실제 목차와 어긋나지 않게 집필·검증·심사에 모두 준다.
    (2026-10-10 에이전트 0편: 이번 회차 계획만 줬더니 연재 지도와 다음 편 예고가 한 칸씩 밀렸다)"""
    lines = [f"- {o['no']}편: {o['title']}" + ('  ← 이번 회차' if o['no'] == no else '') for o in OUTLINES[key]]
    return '\n[연재 전체 목차 — 회차 번호·제목·다음 편 예고는 반드시 이 목차를 따르세요]\n' + '\n'.join(lines) + '\n'


def code_blocks(content: str) -> list:
    return re.findall(r'```.*?```', content or '', re.S)


def plan_text(key: str, outline: dict) -> str:
    labels = SERIES[key].get('outline_labels') or DEFAULT_OUTLINE_LABELS
    lines = [f'{no_title(outline)}'] + [f'{label}: {outline[k]}' for k, label in labels.items() if outline.get(k)]
    return '\n'.join(lines)


def no_title(outline: dict) -> str:
    return f"{outline['no']}편 「{outline['title']}」"


# 회차 골격의 소제목 표지 — 이게 제목으로 잡히면 TITLE 줄이 없던 것이다(3편이 '😵 이런 적 있죠?'로 발행됨, 2026-10-11)
_SECTION_MARKS = ('😵', '🎬', '🤖', '🔍', '⚠️', '🎮', '⏭️', '🧩', '🛠️', '🔬', '이런 적 있죠', '지난 이야기', '오늘의 미션')


def normalize_title(no: int, title: str, key: str | None = None) -> str:
    """'N편 — 제목' 형식으로 맞춘다(목록·검색에서 몇 번째 회차인지 바로 보이게). 0편은 그대로.
    제목이 비었거나 회차 골격의 소제목이 잡혔으면 목차의 회차 제목을 쓴다."""
    title = re.sub(r'^\s*\d+\s*편\s*[—\-:·]?\s*', '', title or '').strip()
    if key and (not title or any(m in title for m in _SECTION_MARKS)):
        outline = outline_of(key, no)
        title = outline['title'] if outline else title
    return title if no == 0 else f'{no}편 — {title}'


def previous_summaries(series_obj, before_no: int, limit: int = 4) -> str:
    if series_obj is None or not series_obj.pk:
        return ''
    eps = [e for e in series_obj.published_episodes if e.episode_number < before_no][-limit:]
    if not eps:
        return ''
    parts = [f'- {e.episode_number}편 「{e.subject}」: '
             + textwrap.shorten(e.content.replace('\n', ' '), width=220, placeholder=' …') for e in eps]
    return ('\n[이전 회차 요약 — "지난 이야기"에서 이어받고, 이미 설명한 개념은 전제로 쓰세요]\n'
            + '\n'.join(parts) + '\n')


# 연재에서 추가로 보는 자리표시 — 주소가 빈 링크([링크]()). 나머지 작성 메모는 quality.meta_notes(칼럼과 공용)
_EMPTY_LINK = re.compile(r'\[[^\]]*\]\(\s*\)')


def precheck(key: str, content: str, pack: str = '') -> list:
    """기계로 판별되는 결함 — 분량·필수 소제목·H1·코드 블록·문체·서명·근거 없는 통계 수치."""
    from . import evidence as E
    issues = []
    loose = E.unmatched(content, pack, stats_only=True)
    if loose:
        issues.append(E.note_line(loose))
    length = P.body_length(content)
    if length < MIN_CHARS[key]:
        issues.append(f'분량 {length}자 — 하한 {MIN_CHARS[key]:,}자 미달(권장 {TARGET[key]})')
    missing = [h for h in REQUIRED_HEADINGS.get(key, []) if h not in content]
    if missing:
        issues.append('필수 소제목 누락: ' + ', '.join(missing))
    if re.search(r'^# ', re.sub(r'```.*?```', '', content, flags=re.S), re.M):   # 코드 속 주석(# …)은 제외
        issues.append('본문에 H1(#) 머리말 — 제목은 TITLE 줄에만')
    if key == 'django' and '```' not in content:
        issues.append('코드 블록 없음 — 이 연재는 실제 코드를 보여 줘야 함')
    offenders, st = audit_style(content)
    if st['total'] >= 5 and st['plain_ratio'] > P.PLAIN_STYLE_LIMIT:
        issues.append(f"평서체 {st['plain']}문장 — 존댓말로 통일. 예: {offenders[0][:50] if offenders else ''}")
    from .quality import meta_notes, orphan_refs
    memo = meta_notes(content) + [m.group(0) for m in _EMPTY_LINK.finditer(content)]
    if memo:     # 게재 전 메모가 남으면 편집장이 매번 치명 결함으로 잡았다(Django 0편 두 번, 칼럼 #36)
        issues.append(f'게재 전 메모가 본문에 남아 있음: 「{memo[0][:40]}」 — 메모·주석·자리표시를 모두 지우고 완성된 문장으로')
    orphans = orphan_refs(content)
    if orphans:
        issues.append(f'원고에 없는 표·그림을 가리킴: {", ".join(orphans[:3])} — 실제로 싣거나 언급을 지울 것')
    if '테크창 연구팀' not in content[-400:]:
        issues.append('마지막 서명(시리즈·회차·테크창 연구팀) 누락')
    return issues


def looks_truncated(key: str, content: str) -> str:
    """연재 회차가 끝까지 쓰였는지 — 마지막 소제목(다음 편 예고)과 끝 서명이 있어야 한다. 잘렸으면 사유.

    칼럼용 P.looks_truncated 는 '## 참고 자료' 섹션으로 판단하는데 연재 골격에는 그 섹션이 없어,
    재작성본이 매번 '잘림'으로 버려졌다(2026-10-10 에이전트 0편: 보완 기회 2번이 모두 무효).
    """
    text = (content or '').rstrip()
    if not text:
        return '응답이 비어 있습니다'
    last = (REQUIRED_HEADINGS.get(key) or [''])[-1]
    if last and last not in text:
        return f'마지막 소제목({last})이 없습니다 — 생성이 중간에 끊긴 것으로 보입니다'
    if '테크창 연구팀' not in text[-400:]:
        return '끝 서명이 없습니다 — 생성이 중간에 끊긴 것으로 보입니다'
    return ''


def safe_rewrite(key: str, raw: str, prev_subject: str, prev_content: str) -> tuple:
    """재작성 결과 검증 — 비었거나, 직전 원고의 60% 미만이거나, 잘렸으면 이전 원고를 유지한다.
    반환: (subject, content, ok, reason)"""
    subject, content = P.parse_output(raw)
    prev_len, new_len = P.body_length(prev_content), P.body_length(content)
    if not content.strip():
        return prev_subject, prev_content, False, '재작성 응답이 비어 이전 원고 유지'
    if prev_len and new_len < prev_len * 0.6:
        return prev_subject, prev_content, False, f'재작성본이 너무 짧아({new_len}자 < {prev_len}자의 60%) 이전 원고 유지'
    cut = looks_truncated(key, content)
    if cut:
        return prev_subject, prev_content, False, f'재작성본이 잘려 이전 원고 유지 — {cut}'
    return subject, content, True, ''


def _keep_block(keep) -> str:
    if not keep:
        return ''
    return ('\n\n[이미 반영된 운영자 수정 요청 — 그대로 유지하세요]\n'
            '아래 요구는 지금 원고에 반영돼 있어요. 지적을 고치면서 이 부분을 지우거나 되돌리지 마세요.\n'
            + '\n'.join(f'- {k}' for k in keep))


def _fix(writer, key, no, subject, content, who, issues, pack: str = '', keep=()) -> tuple:
    """지적 반영. 먼저 고칠 곳만 바꾸는 패치(office.patching)를 시도하고, 원고와 맞지 않으면 전체 재작성.
    pack: 근거 묶음 — 고칠 때 쓸 수 있는 확인된 수치.
    keep: 운영자 수정 요청을 반영한 뒤의 보완이면 그 요구 목록 — 고칠 지적이 아니라 지킬 조건으로 넘긴다."""
    from .patching import patch_revise
    p_subject, p_content, ok, why = patch_revise(
        writer, subject, content, issues, who=who, tools=tuple(SERIES[key].get('tools', ())),
        guide=f'[회차 골격 — 지켜야 할 구조]\n{structure(key, no)}' + P.pack_block(pack) + _keep_block(keep),
        ask_json=ask_agent_json)
    if ok and not looks_truncated(key, p_content):
        return p_subject, p_content, True, why
    from .model_router import profile
    if profile() == 'b':
        return subject, content, False, '부분 수정 실패로 검증된 원고를 보존해요. ' + why
    raw = ask_agent(writer, FIX_PROMPT.format(who=who, issues='\n'.join(f'- {i}' for i in issues),
                                              subject=subject, content=content, structure=structure(key, no))
                    + P.pack_block(pack) + _keep_block(keep), max_tokens=MAX_TOKENS,
                    tools=tuple(SERIES[key].get('tools', ())))
    return safe_rewrite(key, raw, subject, content)


@P.live_step('check', 'checker')
def check_episode(key: str, no: int, subject: str, content: str, pack: str = '',
                  previous=None, previous_content='') -> dict:
    from .model_router import profile
    from .research_contract import RULE as CLAIM_RULE
    from .delta_review import scope_check
    scope = scope_check(subject, content, previous_content, previous) if profile() == 'b' else None
    res = ask_agent_json('checker', CHECK_PROMPT.format(
        toc=toc_text(key, no), context=SERIES[key].get('context', ''), sources=source_block(key, no),
        subject=subject, content=scope['content'] if scope else content) + P.verified_block(pack, 'checker') + (CLAIM_RULE if profile() == 'b' else ''),
        max_tokens=6000, tools=WEB_TOOLS)
    from .evidence import validate_check
    if scope:
        res['claims'] = scope['preserved'] + list(res.get('claims') or [])
    res = validate_check(res)
    claims = [c for c in (res.get('claims') or []) if isinstance(c, dict) and c.get('claim')]
    bad = [c for c in claims if c.get('status') in P.BAD_CLAIMS]
    critical = [str(c) for c in (res.get('critical') or []) if str(c).strip()]
    verdict = 'revise' if (bad or critical) else 'pass'
    from .recorder import digest
    return {'verdict': verdict, 'claims': claims, 'bad': bad, 'critical': critical,
            'content_hash': digest(content), 'verification_hash': P.verification_hash(content), 'subject': subject}


@P.live_step('review', 'editor')
def review_episode(key: str, no: int, subject: str, content: str, check: dict, critique: dict,
                   previous: dict | None = None, pack: str = '', previous_content: str = '') -> dict:
    cfg, outline = SERIES[key], outline_of(key, no) or {'no': no, 'title': subject}
    length = P.body_length(content)
    offenders, st = audit_style(content)
    style = (f"평서체 {st['plain']}/{st['total']}문장" if st['plain_ratio'] > P.PLAIN_STYLE_LIMIT
             else f"존댓말 통일 ({st['polite']}문장)")
    prompt = QA_PROMPT.format(
        series=cfg['title'], audience=cfg['audience'], plan=plan_text(key, outline) + toc_text(key, no),
        check=json.dumps({k: check.get(k) for k in ('verdict', 'bad', 'critical')}, ensure_ascii=False)[:2500],
        critique=P.critique_text(critique), length=length, target=TARGET[key], style=style,
        rubric=series_rubric_text(), subject=subject, content=content) + P.verified_block(pack, 'editor')
    prompt += R.RULE + R.previous_block(previous)   # 필수 수정/제안 분리, 재심은 직전 필수 수정부터
    qa = ask_agent_json('editor', prompt, max_tokens=3000)
    first = compute_series_score(qa.get('scores') if isinstance(qa.get('scores'), dict) else {})
    from .adjudication import resolve as resolve_disagreement
    critique = resolve_disagreement(subject, content, qa, check, critique,
                                   ask_json=ask_agent_json, score=first)
    from .model_router import profile
    if profile() != 'b' and abs(first - P.ACCEPT_SCORE) <= P.REVIEW_PANEL_BAND:
        from common.services.claude import call_tags
        panel = [qa]
        for sample in ('panel_2', 'panel_3'):
            with call_tags(sample=sample):
                panel.append(ask_agent_json('editor', prompt, max_tokens=3000))
        qa = dict(qa, scores=_median_scores(panel))
    scores = qa.get('scores') if isinstance(qa.get('scores'), dict) else {}
    fatal = [f for f in (qa.get('fatal') or []) if isinstance(f, str)]
    qa = R.normalize(qa)
    qa['keep_passages'] = P.keep_passages(qa.pop('keep', None), critique, subject + '\n' + content)  # 지켜야 할 강점
    qa['demoted'] = R.demote_stale(qa, previous, previous_content, content)   # 바뀌지 않은 곳의 새 지적은 제안으로
    R.flag_numbers(qa, pack)                                                 # 수정 지시의 근거 없는 수치에 경고
    model_issues = list(qa['issues'])
    issues = list(model_issues)
    # 시스템이 직접 확인하는 결함 — 모델이 놓쳐도 강제
    if length < MIN_CHARS[key] and 'too_short' not in fatal:
        fatal.append('too_short')
        issues.append(f'본문 {length}자 — 하한 {MIN_CHARS[key]:,}자 미달')
    missing = [h for h in REQUIRED_HEADINGS.get(key, []) if h not in content]
    if missing and 'structure_broken' not in fatal:
        fatal.append('structure_broken')
        issues.append('필수 소제목 누락: ' + ', '.join(missing))
    if st['total'] >= 5 and st['plain_ratio'] > P.PLAIN_STYLE_LIMIT and 'style_broken' not in fatal:
        fatal.append('style_broken')
    if check.get('critical') and 'code_wrong' not in fatal:
        fatal.append('code_wrong')
        issues.append('팩트체크 치명 지적 미해결: ' + '; '.join(check['critical'])[:200])
    if critique and critique.get('verdict') == 'reject' and 'unreadable' not in fatal:
        fatal.append('unreadable')
    added = [i for i in issues if i not in model_issues]       # 코드가 강제한 결함도 필수 수정 — 맨 앞에
    qa['must_fix'] = [{'where': '자동 점검', 'problem': a, 'fix': '', 'done_when': ''} for a in added] + qa['must_fix']
    issues = added + model_issues
    score = compute_series_score(scores)
    qa = {**qa, 'scores': scores, 'fatal': fatal, 'issues': issues, 'score': score, 'length': length,
          'verdict': P.verdict_of(score, fatal), 'rubric': 'series'}
    if profile() == 'b':
        qa['must_fix'] += [{'where': '자동 점검', 'problem': flaw,
                            'fix': '해당 지적을 수정하고 원문 근거를 유지해요.', 'done_when': '자동 점검 통과'}
                           for flaw in precheck(key, content, pack)]
    R.require_check(qa, check, content, subject)
    return R.finalize(qa, previous)


def _repruned(check: dict, content: str) -> dict:
    """지운 수치에 대한 확인 불가 판정을 정리하고 bad·verdict 를 다시 계산한다(office.evidence.prune_check)."""
    from . import evidence as E
    check = E.prune_check(check, content)
    check['bad'] = [c for c in check.get('claims') or [] if isinstance(c, dict) and c.get('status') in P.BAD_CLAIMS]
    check['verdict'] = 'revise' if (check['bad'] or check.get('critical')) else 'pass'
    return check


def qa_line(qa: dict) -> str:
    v = {'accept': '발행', 'minor': '수정 요청', 'major': '보류(운영자 검수)'}.get(qa['verdict'], qa['verdict'])
    fatal = f" · 치명결함 {','.join(qa['fatal'])}" if qa.get('fatal') else ''
    return f"편집 심사 {qa['score']}/100 ({qa['length']}자){fatal} → {v}: {qa.get('notes', '')}"


def critique_line(cr: dict) -> str:
    ko = {'recommend': '추천', 'revise': '수정 후 재검토', 'reject': '반대'}
    head = f"평론 {ko.get(cr.get('verdict'), cr.get('verdict', ''))}"
    issues = cr.get('issues') or []
    if issues:
        head += f" · 지적 {len(issues)}건 — 「{issues[0].get('quote', '')[:32]}」 {issues[0].get('why', '')[:60]}"
    return f"{head}: {cr.get('reason', '')[:100]}"


# ───────────────────────────── 발행
from .publishing import guarded_publication


@guarded_publication
def publish(draft: ColumnDraft, *, by=None):
    """연재 원고 발행 — 리메이크면 대상 글을 제자리 갱신(URL·조회수 유지), 아니면 새 회차로 만든다."""
    from common.management.commands.auto_write_columns import _get_or_create_bot_user
    from community.models import Category, ColumnSeries, Question

    key, cfg = draft.series_key, SERIES[draft.series_key]
    if draft.target_question_id:
        q = Question.objects.select_for_update().get(pk=draft.target_question_id)
        q.subject, q.content, q.modify_date = draft.subject, draft.content, timezone.now()
        q.save()
    else:
        series = ColumnSeries.objects.get(slug=cfg['slug'])
        q = Question.objects.create(author=_get_or_create_bot_user(), subject=draft.subject, content=draft.content,
                                    create_date=timezone.now(), category=Category.objects.get(name=cfg['category_name']),
                                    series=series, episode_number=draft.episode_number)
    # 한 글에는 메이킹 오브 하나 — 이전 리메이크 원고가 붙어 있으면 떼어 낸다
    ColumnDraft.objects.filter(question=q).exclude(pk=draft.pk).update(question=None)
    draft.question, draft.status = q, ColumnDraft.STATUS_PUBLISHED
    if by is not None:
        draft.decided_by, draft.decided_at = by, timezone.now()
    draft.save()
    return q


# ───────────────────────────── 제작
def _recorder(draft, dry, out):
    def rec(agent, action, text):
        out(f'  [{AGENTS[agent]["name"] if agent in AGENTS else agent}] {text[:110]}')
        if not dry and draft is not None:
            log(agent, action, text, draft=draft)
    return rec


from .run_context import bounded_run


@bounded_run
def produce_episode(key: str, no: int, *, target=None, dry: bool = False, out=print, publish_at=None) -> dict:
    """회차 1편을 연구실 검증을 거쳐 만든다. target(Question)이 있으면 리메이크.

    반환: {'status': 'published'|'updated'|'hold'|'failed'|'dry', 'score', 'question', 'draft'}
    """
    from community.models import ColumnSeries

    cfg, outline = SERIES[key], outline_of(key, no)
    if outline is None:
        return {'status': 'failed', 'reason': f'목차에 {no}편 없음'}
    writer = TOPIC_AGENT[TOPIC_KEY]
    series_obj = ColumnSeries.objects.filter(slug=cfg['slug']).first()
    mode = '리메이크' if target is not None else '새 회차'
    draft = None if dry else ColumnDraft.objects.create(
        topic=TOPIC_KEY, status=ColumnDraft.STATUS_FAILED, series_key=key, episode_number=no,
        target_question=target, publish_at=publish_at,
        brief=f"[연재·{mode}] {cfg['title']} · {no_title(outline)}"[:300])
    rec = _recorder(draft, dry, out)
    try:
        live.mark('draft', writer, TOPIC_KEY)
        prompt = (f"[연재 지침]\n{cfg['system_prompt']}\n\n시리즈: {cfg['title']} — {cfg['subtitle']}\n"
                  f"독자: {cfg['audience']}\n\n이번 회차:\n{plan_text(key, outline)}\n{cfg.get('context', '')}"
                  f'{toc_text(key, no)}{source_block(key, no)}{previous_summaries(series_obj, no)}')
        if target is not None:
            prompt += REMAKE_RULE.format(target=TARGET[key], subject=target.subject, content=target.content)
        # 설계도 → 검증관 사전 검증: 코드·명령·API 주장을 본문 쓰기 전에 확인한다(office.blueprint).
        # 연재 첫 심사의 치명 결함 1위가 '따라 하면 안 되는 코드'(code_wrong)였다.
        from . import blueprint as B
        tools = tuple(cfg.get('tools', ())) or WEB_TOOLS
        bp = B.make_blueprint(writer, prompt + f'\n[회차 골격]\n{structure(key, no)}', ask_json=ask_agent_json, tools=tools)
        ver = B.verify_blueprint(bp, ask_json=ask_agent_json, tools=WEB_TOOLS,
                                 extra=f"{cfg.get('context', '')}{source_block(key, no)}\n")
        if bp:
            rec(writer, 'blueprint', B.summary(bp, ver))
        prompt += B.block(bp, ver)
        prompt += f'\n위 내용으로 아래 형식에 맞춰 회차를 작성하세요.\n{structure(key, no)}'
        subject, content = P.parse_output(ask_agent(writer, prompt, max_tokens=MAX_TOKENS,
                                                    tools=tuple(cfg.get('tools', ()))))
        if not content.strip():
            raise RuntimeError('집필 응답이 비었습니다')
        subject = normalize_title(no, subject, key)
        rec(writer, 'draft', f'초안 완성: {subject} ({P.body_length(content)}자)')
        return gate(draft, key, no, subject, content, target=target, dry=dry, out=out, pack=ver.get('pack', ''))
    except Exception as exc:
        return _failed(draft, key, no, exc)


_LENGTH_CUT = re.compile(r'분량.{0,30}(줄이|줄여|줄일|초과|과다|넘|길어|덜어)|(줄이|줄여)[^.]{0,20}분량')


def drop_length_notes(notes: list) -> list:
    """지적에서 '분량을 줄이라'는 문장만 걷어낸다 — 연재는 길이로 감점하지 않는다(2026-10-11 운영자 지시).
    지적 하나에 다른 내용이 섞여 있으면 그 문장만 빼고 나머지는 살린다."""
    out = []
    for n in notes:
        kept = [s for s in re.split(r'(?<=[.!?다요])\s+', str(n)) if s and not _LENGTH_CUT.search(s)]
        if kept:
            out.append(' '.join(kept))
    return out


def feedback_notes(draft: ColumnDraft) -> list:
    """보류 원고가 받은 지적 — 편집장 지적·총평, 검증관의 치명·확인 필요 항목. 분량 지적은 뺀다."""
    qa, check = draft.qa_report or {}, draft.check_report or {}
    notes = R.revision_notes(qa)                 # 필수 수정만 — 제안은 넘기지 않는다
    if qa.get('notes'):
        notes.append(f"편집장 총평: {qa['notes']}")
    notes += [f'검증관 치명 지적: {c}' for c in (check.get('critical') or [])]
    notes += [f"검증관: {c.get('claim', '')} — {c.get('note', '')}" for c in (check.get('bad') or []) if isinstance(c, dict)]
    return drop_length_notes(notes)


@bounded_run
def revise_draft(draft: ColumnDraft, note: str = '', *, by=None, out=print, feedback=None) -> dict:
    """보류된 연재 원고를 고쳐 다시 검증한다. note 가 있으면 운영자 지시(관리 화면 '수정 지시'),
    없으면 그 원고가 받은 편집장·검증관 지적(feedback_notes)으로 고친다."""
    key, no = draft.series_key, draft.episode_number
    from .run_context import current
    if current():
        current().metadata(draft_id=draft.pk, topic=draft.topic, column_track=draft.column_track)
    writer = TOPIC_AGENT[TOPIC_KEY]
    rec = _recorder(draft, False, out)
    revision = None
    try:
        if note:
            log('lead', 'admin_note', f'운영자 지시: {note}'[:300], draft=draft)
            notes, who, label = [note], '운영자 검토에서', '운영자 지시'
        else:
            notes, who, label = feedback_notes(draft), '편집 심사·팩트체크에서', '심사 지적'
        live.mark('revise', writer, TOPIC_KEY)
        from . import evidence as E
        pack = E.from_check(draft.check_report or {})
        if note:
            from .revision_requests import RevisionRequests
            revision = RevisionRequests(draft, note, writer, StageRecorder(draft=draft), selected=feedback,
                guide=structure(key, no)+'\n'+SERIES[key]['system_prompt']+'\n'
                +P.writing_standard(TOPIC_KEY, 'tutorial')+P.pack_block(pack))
            candidate = revision.generate()
            if candidate is None:
                revision.retain()
                return {'status': 'hold', 'draft': draft, 'keep': True}
            subject, content = candidate
            ok, why = True, '요청별 편집·독립 검증'
        else:
            subject, content, ok, why = _fix(writer, key, no, draft.subject, draft.content, who, notes, pack)
        if not ok:
            rec(writer, 'revise', f'{label} 재작성 실패 — {why}')
            draft.status = ColumnDraft.STATUS_HOLD
            draft.save(update_fields=['status'])
            return {'status': 'hold', 'draft': draft}
        subject = normalize_title(no, subject, key)
        rec(writer, 'revise', f'{label} 반영해 재작성: {subject} ({P.body_length(content)}자)')
        return gate(draft, key, no, subject, content, target=draft.target_question, by=by, out=out, pack=pack,
                    revision=revision)
    except Exception as exc:
        # 보류 원고는 잃지 않는다 — 호출 실패(구독 한도 등)면 보류 상태로 되돌려 다시 시도할 수 있게
        logger.exception('연재 원고 재작성 실패: %s %s편 (draft=%s)', key, no, draft.pk)
        if revision:
            revision.retain('수정 작업을 완료하지 못했어요: '+str(exc))
            revision.stages.record('fail', 'lead', {'reason': str(exc)[:300]}, status='failed')
        draft.status = ColumnDraft.STATUS_HOLD
        draft.save(update_fields=['status'])
        return {'status': 'failed', 'reason': str(exc)[:200], 'draft': draft, 'keep': True}


def _failed(draft, key, no, exc) -> dict:
    logger.exception('연재 회차 제작 실패: %s %s편', key, no)
    from .run_context import RunBudgetExceeded
    from common.services.cli_errors import ProviderUnavailable
    from .review_batch import ReviewIncomplete
    from .research_contract import ContractIncomplete
    held = isinstance(exc, (RunBudgetExceeded, ProviderUnavailable, ReviewIncomplete, ContractIncomplete))
    if draft is not None:
        # 본문 없는 보류는 시각 몫을 막는다 — 실패로 둬야 재시도·구독 복구 재제작(schedule.retry_failed)이 잇는다
        draft.refresh_from_db(fields=['content'])
        held = held and bool(draft.content.strip())
        draft.status = ColumnDraft.STATUS_HOLD if held else ColumnDraft.STATUS_FAILED
        draft.save(update_fields=['status'])
    return {'status': 'hold' if held else 'failed', 'reason': str(exc)[:200], 'draft': draft}


def gate(draft, key: str, no: int, subject: str, content: str, *, target=None, by=None, dry: bool = False,
         out=print, pack: str = '', revision=None) -> dict:
    """연구실 검증과 판정 — 자동 점검 → 팩트체크 → 수치 잠금 → 평론 → 편집 심사(→ 1회 보완·재심) → 발행·갱신·보류.

    pack: 근거 묶음(office.evidence). 연재는 통계 단위가 붙은 수치만 잠근다(stats_only) — 본문에 버전·포트·
    상태 코드가 많고, 코드의 정확성은 검증관이 코드가 바뀔 때마다 다시 본다.
    """
    from . import evidence as E
    from .model_router import profile
    from .review_batch import run as review_batch
    writer = TOPIC_AGENT[TOPIC_KEY]
    rec = _recorder(draft, dry, out)
    stages = revision.stages if revision else StageRecorder(draft=draft, dry=dry)
    # 운영자 수정 요청을 반영한 원고면, 아래 자동 보완들이 그 요구를 지키고(keep) 검증자는 보완 지적으로
    # 바뀐 부분을 무관한 변경으로 보지 않는다(allow_followup) — 둘 다 없으면 보완본이 늘 버려진다.
    keep = revision.keep_notes() if revision else ()

    def fix(who, issues):
        if revision:
            revision.allow_followup(issues)
        return _fix(writer, key, no, subject, content, who, issues, pack, keep=keep)

    # 1) 자동 점검(코드)
    flaws = precheck(key, content, pack)
    stages.record('precheck', 'editor', {'issues': flaws}, text=content)
    if flaws and profile() != 'b':
        rec('editor', 'precheck', f'초안 자동 점검 {len(flaws)}건: {flaws[0][:90]}')
        subject, content, ok, why = fix('자동 점검에서', flaws)
        subject = normalize_title(no, subject, key)
        rec(writer, 'revise', f'자동 점검 지적 반영해 재작성 ({P.body_length(content)}자)' if ok
            else f'재작성 실패 — {why}')
    elif not flaws:
        rec('editor', 'precheck', '초안 자동 점검 통과')
    else:
        rec('editor', 'precheck', '자동 점검 지적을 첫 통합 심사에 모아요.')

    # 2) 팩트체크 → 지적 반영 → 재검증
    live.mark('check', 'checker', TOPIC_KEY)
    parallel_reviews, reviewed_content = {}, content
    if profile() == 'b':
        parallel_reviews = review_batch({
            'check': ('checker', lambda: check_episode(key, no, subject, content, pack)),
            'critique': ('critic', lambda: P.step_critique(subject, content))}, stages=stages)
        check = parallel_reviews['check']
    else:
        check = check_episode(key, no, subject, content, pack)
    stages.record('check', 'checker', check, kind='report', sender='checker', recipient='editor')
    rec('checker', 'check', f"팩트체크 {check['verdict']}: 확인 필요 {len(check['bad'])}건"
        + (f", 치명 {len(check['critical'])}건" if check['critical'] else ''))
    if check['verdict'] == 'revise' and profile() != 'b':
        notes = [f"{c.get('claim', '')}: {c.get('note', '')}" for c in check['bad']] + check['critical']
        subject, content, ok, why = fix('팩트체크(검증관)에서', notes)
        subject = normalize_title(no, subject, key)
        if ok:
            rec(writer, 'revise', f"팩트체크 {len(notes)}건 반영해 재작성 ({P.body_length(content)}자)")
            live.mark('check', 'checker', TOPIC_KEY)
            again = check_episode(key, no, subject, content, pack)
            check = {**again, 'first': {k: check[k] for k in ('verdict', 'bad', 'critical')}}
            rec('checker', 'check', f"재검증 {again['verdict']}"
                + (f": 치명 {len(again['critical'])}건" if again['critical'] else ''))
        else:
            rec(writer, 'revise', f'재작성 실패 — {why}')

    # 2.5) 수치 잠금 — 검증관이 확인한 근거를 묶음에 더하고, 그래도 근거 없는 통계 수치의 문장은 지운다
    pack = E.merge(pack, E.from_check(check))
    content, dropped = P.lock_numbers(content, pack, stats_only=True) if profile() != 'b' else (content, [])
    if dropped:
        check = _repruned(check, content)
        stages.record('lock', 'checker', {'removed': dropped}, text=content)
        rec('checker', 'check', f'근거 없는 수치 문장 {len(dropped)}개 삭제: {dropped[0][:60]}')
    if (profile() != 'b' and (check.get('verification_hash') != P.verification_hash(content)
                              or check.get('subject') != subject)):
        check = check_episode(key, no, subject, content, pack)
        stages.record('recheck', 'checker', check)

    # 3) 평론 → 4) 편집 심사 → 미달이면 1회 보완·재심
    if profile() == 'b':
        if P.verification_hash(reviewed_content) != P.verification_hash(content):
            parallel_reviews = review_batch({
                'check': ('checker', lambda: check_episode(key, no, subject, content, pack,
                                                          previous=check, previous_content=reviewed_content)),
                'critique': ('critic', lambda: P.step_critique(subject, content))}, stages=stages, attempt=2)
            check = parallel_reviews['check']
        critique = parallel_reviews['critique']
    else:
        critique = P.step_critique(subject, content)
    rec('critic', 'critique', critique_line(critique))
    live.mark('review', 'editor', TOPIC_KEY)
    qa = review_episode(key, no, subject, content, check, critique, pack=pack)
    stages.record('review', 'editor', qa)
    rec('editor', 'qa', qa_line(qa))
    reviews = 1
    if qa['verdict'] != 'accept':
        prev_qa = qa
        notes = drop_length_notes(R.revision_notes(qa)) + [f"평론: 「{i.get('quote', '')[:40]}」 — {i.get('fix', '')}"
                                for i in (critique.get('issues') or [])[:3] if isinstance(i, dict)]
        before_code, prev_content = code_blocks(content), content
        subject, content, ok, why = fix('편집 심사에서', notes)
        subject = normalize_title(no, subject, key)
        if ok:
            rec(writer, 'revise', f'편집 심사 지적 반영해 재작성 ({P.body_length(content)}자)')
            # 코드가 바뀌었으면 검증관이 다시 본다 — 검증받지 않은 코드가 그대로 나가지 않게
            if (check.get('critical') or code_blocks(content) != before_code
                    or check.get('verification_hash') != P.verification_hash(content)
                    or check.get('subject') != subject or profile() == 'b'):
                live.mark('check', 'checker', TOPIC_KEY)
                check = (check_episode(key, no, subject, content, pack, previous=check, previous_content=prev_content)
                         if profile() == 'b' else check_episode(key, no, subject, content, pack))
                rec('checker', 'check', f"재검증 {check['verdict']}")
                pack = E.merge(pack, E.from_check(check))
            # 보완이 기억으로 들여온 새 통계 수치는 지운다(이전 판에 있던 수치는 그대로)
            content, dropped = (P.lock_numbers(content, pack, baseline=prev_content, stats_only=True)
                                if profile() != 'b' else (content, []))
            if dropped:
                check = _repruned(check, content)
                rec('checker', 'check', f'보완이 들여온 근거 없는 수치 문장 {len(dropped)}개 삭제')
            if (profile() != 'b' and (check.get('verification_hash') != P.verification_hash(content)
                                      or check.get('subject') != subject)):
                check = check_episode(key, no, subject, content, pack)
                rec('checker', 'check', f"재검증 {check['verdict']}")
            if profile() == 'b' and check.get('verdict') != 'pass':
                qa = {**prev_qa, 'verdict': 'major', 'fatal': ['unverified_data'],
                      'notes': '부분 수정 1회 뒤에도 독립 검증이 완료되지 않아 보류해요.'}
            else:
                if profile() == 'b':
                    tasks = {'critique': ('critic', lambda: P.step_critique(subject, content))}
                    if check.get('verification_hash') != P.verification_hash(content):
                        tasks['check'] = ('checker', lambda: check_episode(key, no, subject, content, pack))
                    results = review_batch(tasks, stages=stages, attempt=2)
                    critique = results['critique']
                    check = results.get('check', check)
                live.mark('review', 'editor', TOPIC_KEY)
                qa = review_episode(key, no, subject, content, check, critique, previous=prev_qa,
                                    pack=pack, previous_content=prev_content)
            stages.record('review', 'editor', qa, attempt=2)
            rec('editor', 'qa', '재심 ' + qa_line(qa))
            reviews += 1
        else:
            rec(writer, 'revise', f'편집 심사 재작성 실패 — {why}')

    subject = normalize_title(no, subject, key)
    # 최종 검증 결과를 기록한 뒤 심사·최종 증거를 같은 실행에 묶는다.
    if revision and not revision.finish(subject, content, qa, check, retain=False):
        candidate = revision.repair(subject, content, qa, check)
        if candidate is not None:
            return gate(draft, key, no, *candidate, target=target, by=by, dry=dry,
                        out=out, pack=pack, revision=revision)
        revision.retain()
        rec('lead', 'hold', '수정 요청 미반영·품질 하락으로 기존 연재 원고를 유지해요.')
        return {'status': 'hold', 'draft': draft, 'score': revision.qa.get('score'),
                'candidate_score': qa.get('score'), 'keep': True}
    stages.record('check', 'checker', check)
    stages.record('review', 'editor', qa)
    stages.complete(subject, content, check, qa)
    result = {'score': qa['score'], 'verdict': qa['verdict'], 'subject': subject}
    if dry:
        out(f'\n[dry-run] {qa["score"]}점 · {qa["verdict"]}\nTITLE: {subject}\n{content}')
        return {**result, 'status': 'dry', 'content': content}

    with revision.commit() if revision else nullcontext():
        draft.subject, draft.content = subject, content
        draft.check_report, draft.qa_report = check, qa
        draft.revisions = (draft.revisions or 0) + reviews - 1
        if qa['verdict'] == 'accept':
            from . import schedule as S
            if target is None:
                q = S.finish_accepted(draft, publish, by=by)
                if draft.status == ColumnDraft.STATUS_HOLD:
                    return {**result, 'status': 'hold', 'draft': draft}
                if q is None:
                    rec('lead', 'ready', S.ready_line(draft))
                    return {**result, 'status': 'ready', 'draft': draft}
            else:
                q = publish(draft, by=by)
            live.mark('publish', 'lead', TOPIC_KEY)
            rec('lead', 'publish', (f'리메이크 반영(제자리 갱신): {subject} (id={q.pk}, {qa["score"]}점)' if target
                                    else f'발행: {subject} (id={q.pk}, {qa["score"]}점)'))
            return {**result, 'status': 'updated' if target else 'published', 'question': q, 'draft': draft}
        draft.status = ColumnDraft.STATUS_HOLD
        draft.save()
        why = '; '.join(qa['issues'][:2])[:150]
        rec('lead', 'hold', f'보류({qa["verdict"]}, {qa["score"]}점): {subject} — {why}')
        return {**result, 'status': 'hold', 'draft': draft}
