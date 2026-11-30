"""원고 결정적 점검(린터) — LLM 심사 전에 코드로 판별되는 글쓰기 결함을 잡는다(개편 구조 v2).

왜(2026-11-30 운영 데이터): 운영자 재작성 요청 122건 대부분이 '체크한 지적을 반영해 달라'는 재시도였고, 그 지적 상당수가
코드로 판별되는 것이었다 — 범위 안내 중복(#75), 근거 없이 '앞서 계산한 월 합계'를 가리킴(#76), 계산 줄이 지워져 남은
빈 번호 목록(#76), '제공된 근거' 같은 내부 표현(#76). 이걸 평론가가 호출 18회 뒤에야 꺼냈다.
집필 직후(precheck)·편집 심사(필수 수정)·재작성 채택 판정(새로 생긴 결함)에서 같은 목록을 쓴다.
규칙은 오탐을 줄이려고 좁게 잡는다 — 발행된 칼럼에 돌려 오탐이 거의 없는 것만 둔다(test_lint 참고).
"""
from __future__ import annotations

import re

_CODE = re.compile(r'```.*?```', re.S)
_REFS = re.compile(r'\n##\s*참고 자료.*', re.S)
_SCOPE = re.compile(r'^(?:이|본|이번)\s*(?:글|칼럼)(?:은|에서는)\s')
_CALC_REF = re.compile(r'앞서\s*계산한|위(?:의)?\s*계산|앞의\s*계산|위에서\s*계산한')
_FORMULA = re.compile(r'\d[\d,.]*\s*(?:[만억천]\s*)?[^\n\d=]{0,6}[×x*+−\-÷/]\s*[^\n\d=]{0,6}\d[\d,.]*[^\n=]{0,12}=\s*[^\n\d]{0,6}\d')
_EMPTY_ITEM = re.compile(r'^\s*(?:\d+[.)]|[-*])\s*$', re.M)
_INTERNAL = re.compile(r'제공된\s*(?:근거|자료)|이번\s*근거|주어진\s*(?:근거|자료)|근거\s*묶음|확인된\s*근거만으로')


def enabled() -> bool:
    from . import switches as SW
    return bool(SW.get('pipeline_v2'))


def _body(content: str) -> str:
    return _REFS.sub('', _CODE.sub('', content or ''))


def _sentences(body: str) -> list[str]:
    out = []
    for line in body.splitlines():
        s = line.strip()
        if not s or s.startswith(('#', '|', '![', '[//]')):
            continue
        s = re.sub(r'^(?:>\s*|[-*]\s+|\d+[.)]\s+)', '', s)
        out += [p.strip() for p in re.split(r'(?<=[.?!])\s+', s) if p.strip()]
    return out


def findings(content: str) -> list[str]:
    """집필 직후 작성자에게 줄 전체 목록 = 차단 + 경고."""
    return blocking(content) + warnings(content)


def warnings(content: str) -> list[str]:
    """고치면 좋지만 발행을 막지 않는 것 — 발행된 칼럼 50편 중 8편(16%)에 있어 차단 기준으로는 넓다(2026-11-30 측정)."""
    scope = [s for s in _sentences(_body(content)) if _SCOPE.match(s)]
    if len(scope) >= 2:
        return [f'범위 안내("이 글은 …") 문장이 {len(scope)}번 나와요: 「{scope[1][:40]}」 — 한 곳으로 모으고 나머지는 지우세요.']
    return []


def blocking(content: str) -> list[str]:
    """필수 수정으로 올리는 것 — 발행된 칼럼 50편에서 오탐 0건(2026-11-30 측정). 문장마다 고칠 방법까지 적는다."""
    return [msg for _kind, msg in _blocking(content)]


def blocking_kinds(content: str) -> set[str]:
    """규칙 이름만 — 재작성 전후 비교용(인용 조각이 달라져도 같은 결함은 같은 것으로 본다)."""
    return {kind for kind, _msg in _blocking(content)}


def _blocking(content: str) -> list[tuple[str, str]]:
    body = _body(content)
    sents = _sentences(body)
    out = []
    if sents and _SCOPE.match(sents[0]):
        out.append(('opening', f'첫 문장이 글 소개로 시작해요: 「{sents[0][:40]}」 — 독자의 질문·장면·결론으로 시작하세요.'))
    ref = _CALC_REF.search(body)
    if ref and not _FORMULA.search(body[:ref.start()]):
        out.append(('calc_ref', f'「{ref.group(0)}」 값을 가리키지만 그 앞에 계산식이 없어요 — 항목별 계산(예: 인원×단가=소계)을 먼저 보이세요.'))
    empty = len(_EMPTY_ITEM.findall(body))
    if empty:
        out.append(('empty_item', f'내용 없는 목록 항목이 {empty}개 있어요 — 항목을 채우거나 목록 표시를 지우세요.'))
    internal = sorted({m.group(0) for m in _INTERNAL.finditer(body)})
    if internal:
        out.append(('internal', f'작성 과정의 내부 표현이 본문에 있어요: {", ".join(internal)} — 독자 기준 문장(예: "공식 안내에서 확인되지 않았어요")으로 바꾸세요.'))
    seen, dup = set(), []
    for s in sents:
        key = re.sub(r'\s+', '', s)
        prose = re.search(r'[가-힣]', s) and '`' not in s     # 오류 메시지·코드 줄은 반복이 정상(#61)
        if prose and len(key) >= 25 and key in seen and s not in dup:
            dup.append(s)
        seen.add(key)
    if dup:
        out.append(('duplicate', f'같은 문장이 두 번 나와요: 「{dup[0][:40]}」 — 한 번만 두세요.'))
    return out
