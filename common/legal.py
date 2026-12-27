"""이용약관·개인정보 처리방침 버전 관리.

문서 본문은 templates/common/legal/<kind>_<YYYYMMDD>.html 한 곳에만 둔다(가입 화면·동의 화면·공개 페이지가
같은 파일을 include). 개정할 때는 새 날짜 파일을 만들고 아래 VERSIONS 맨 앞에 추가하고, 가입 화면의
동의 표(_privacy_consent.html)에 적힌 항목과 기간도 맞춘다 — 지난 버전은
「개인정보 보호법」 작성지침에 따라 계속 열람할 수 있게 남겨 둔다.

시행일이 미래인 버전은 공고 중(아직 적용 전)으로 보고, 공개 페이지에 "○○부터 적용, 그 전까지는 직전 버전"을 함께 안내한다.
"""
from __future__ import annotations

from datetime import date, timedelta

from django.utils import timezone

# (버전 키 = 시행일 YYYYMMDD, 공고일, 시행일) — 최신이 앞
VERSIONS = {
    'terms': [
        ('20261016', date(2026, 10, 9), date(2026, 10, 16)),
        ('20260607', date(2026, 6, 7), date(2026, 6, 7)),
    ],
    'privacy': [
        ('20270108', date(2026, 12, 27), date(2027, 1, 8)),   # 게임 통합 채팅·성 방명록
        ('20270107', date(2026, 12, 10), date(2027, 1, 7)),   # 12-08 최초 공고, 12-10 보완 재공고
        ('20261029', date(2026, 10, 22), date(2026, 10, 29)),
        ('20261009', date(2026, 10, 9), date(2026, 10, 9)),
        ('20260607', date(2026, 6, 7), date(2026, 6, 7)),
    ],
}
TITLES = {'terms': '이용약관', 'privacy': '개인정보 처리방침'}

# 처리방침 변경 안내 창 — 요약을 적은 버전만, 공고일부터 시행 14일 뒤까지 사이트 화면에 한 번 띄워요.
# 바로 앞 버전의 안내 기간과 겹치면 그 요약도 함께 적어요(가장 최근 버전의 요약만 보여요).
NOTICE_SUMMARY = {
    '20270108': (
        '삼국지 게임에 통합 채팅을 열어요. 글은 7일 뒤, 신고된 글은 90일 뒤 자동으로 지워요.',
        '채팅과 성 방명록에는 닉네임 대신 게임에서 정한 성 이름만 보여요.',
        '1월 7일부터는 백업 암호화 보관, 서버 접속 기록 1년 보관, 2단계 인증, 이용 의견 1년 보관도 적용해요.',
    ),
    '20270107': (
        '백업은 암호화해 싱가포르 클라우드와 운영자 PC(4주)에만 보관하고, 이메일 백업은 중단해요.',
        '서버 접속 기록은 1년, 관리자 접근 기록은 400일, 권한 변경 기록은 1,125일 보관해요.',
        '회원이 선택할 수 있는 2단계 인증(인증 앱·복구 코드)을 추가했어요.',
        '로그인·게임 화면에서 남기는 사이트 이용 의견을 1년 동안 보관해요.',
    ),
}
NOTICE_AFTER_EFFECTIVE = timedelta(days=14)


def codex_log_analysis_allowed(today: date | None = None) -> bool:
    """OpenAI 로그 분석은 해당 위탁 안내의 시행일 이후에만 허용한다."""
    return in_force('privacy', today=today) >= '20261029'


def latest(kind: str) -> str:
    """가장 최근에 공고한 버전 — 지금 가입·동의하는 사람이 동의하는 문서."""
    return VERSIONS[kind][0][0]


def in_force(kind: str, today: date | None = None) -> str:
    """오늘 시행 중인 버전."""
    today = today or timezone.localdate()
    for key, _announced, effective in VERSIONS[kind]:
        if effective <= today:
            return key
    return VERSIONS[kind][-1][0]


def info(kind: str, key: str) -> dict | None:
    for k, announced, effective in VERSIONS[kind]:
        if k == key:
            return {'key': k, 'announced': announced, 'effective': effective,
                    'template': f'common/legal/{kind}_{k}.html'}
    return None


def privacy_notice(today: date | None = None) -> dict | None:
    """지금 띄울 처리방침 변경 안내 — 최신 공고본에 요약이 있고 안내 기간 안일 때만."""
    today = today or timezone.localdate()
    key = latest('privacy')
    summary = NOTICE_SUMMARY.get(key)
    data = info('privacy', key)
    if not summary or not data['announced'] <= today <= data['effective'] + NOTICE_AFTER_EFFECTIVE:
        return None
    return {**data, 'summary': summary}


def consent_version() -> str:
    """Profile.terms_version 에 남기는 값 — 동의한 약관·처리방침 버전."""
    return f"terms:{latest('terms')}/privacy:{latest('privacy')}"
