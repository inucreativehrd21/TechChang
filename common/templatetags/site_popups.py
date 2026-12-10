from django import template

from common import legal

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
    popups = {'privacy_notice': legal.privacy_notice()}
    return {name: value for name, value in popups.items() if value}
