from django import template

from common import legal
from common.feedback import GAME_PAGES, SESSION_KEY

register = template.Library()

# 약관·처리방침 화면은 그 자체가 안내라 창을 띄우지 않아요.
QUIET_PAGES = {'privacy', 'privacy_version', 'terms', 'terms_version'}


@register.simple_tag(takes_context=True)
def site_popups(context):
    """이번 화면에 띄울 수 있는 안내 창 — 로그인·관리(common) 화면과 계정 연결 안내가 뜬 화면은 비워요."""
    request = context.get('request')
    match = getattr(request, 'resolver_match', None)
    if match is None or getattr(request, 'tc_prompt_shown', False):
        return {}
    if match.namespace == 'common' or match.url_name in QUIET_PAGES:
        return {}
    popups = {'privacy_notice': legal.privacy_notice(), 'feedback': _feedback(request, match)}
    return {name: value for name, value in popups.items() if value}


def _feedback(request, match):
    """회원의 로그인 직후 첫 일반 화면이나 게임 첫 화면이면 의견 창 — 얼마나 자주 띄울지는 브라우저 쪽(site-popups.js)이 정해요."""
    session = getattr(request, 'session', None)
    after_login = bool(session is not None and session.pop(SESSION_KEY, None))
    # 비회원에게는 띄우지 않아요 — 검색으로 게임에 처음 온 사람의 화면을 창이 막아요.
    if match.namespace == 'community' and match.url_name in GAME_PAGES and request.user.is_authenticated:
        return {'source': 'game', 'page': match.url_name}
    return {'source': 'login', 'page': ''} if after_login else None
