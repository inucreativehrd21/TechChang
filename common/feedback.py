"""사이트 이용 의견 — 로그인 직후·게임 첫 화면의 의견 창(_site_popups)과 관리 화면.

처리방침(2027-01-07 시행): 의견 내용·화면·일시·회원 식별자를 1년 보관, 탈퇴 시 즉시 삭제. IP 는 저장하지 않아요.
"""
from django import forms
from django.contrib import messages
from django.core.cache import caches
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from .audit import record
from .login_throttle import client_ip
from .models import AccessRecord, SiteFeedback
from .navigation import safe_destination
from .views import admin_required

SESSION_KEY = 'feedback_prompt'   # 로그인 신호가 남기고, 다음 일반 화면의 의견 창이 가져가요
# 의견 창을 띄우는 게임 첫 화면(community URL 이름) → 관리 화면 표시 이름. 플레이 중 화면에서는 띄우지 않아요.
GAME_PAGES = {
    'rookie_home': '야구선수 키우기',
    'lite_home': '야구선수 키우기 라이트',
    'extreme_home': '야구선수 키우기 익스트림',
    'baseball_start': '숫자야구',
    'game2048_start': '2048',
    'minesweeper_start': '지뢰찾기',
    'samguk_home': '테크창 삼국지',
}
MAX_LENGTH = 1000
HOURLY_LIMIT = 5          # 같은 IP 에서 한 시간에 받는 의견 수
RETENTION_DAYS = 365


class FeedbackForm(forms.Form):
    source = forms.ChoiceField(choices=SiteFeedback.Source.choices)
    page = forms.CharField(required=False, max_length=40)
    text = forms.CharField(min_length=2, max_length=MAX_LENGTH)

    def clean(self):
        data = super().clean()
        if data.get('source') == SiteFeedback.Source.GAME and data.get('page') not in GAME_PAGES:
            raise forms.ValidationError('알 수 없는 화면이에요.')
        if data.get('source') == SiteFeedback.Source.LOGIN:
            data['page'] = ''
        return data


def _over_limit(request):
    cache, key = caches['throttle'], f'feedback:{client_ip(request)}'
    cache.add(key, 0, 3600)
    try:
        return cache.incr(key) > HOURLY_LIMIT
    except ValueError:   # add 와 incr 사이에 만료됐으면 새로 세요
        cache.set(key, 1, 3600)
        return False


@require_POST
def submit(request):
    """의견 저장 — 창의 fetch 는 JSON, 스크립트 없이 보낸 폼은 원래 화면으로 돌려보내요."""
    wants_json = 'application/json' in request.headers.get('Accept', '')
    form = FeedbackForm(request.POST)
    status, error = 200, ''
    if not form.is_valid():
        status = 400
        error = (f'의견을 2자 이상 {MAX_LENGTH:,}자 이하로 적어 주세요.' if 'text' in form.errors
                 else '의견을 보내지 못했어요. 새로고침한 뒤 다시 시도해 주세요.')
    elif _over_limit(request):
        status, error = 429, '잠시 뒤에 다시 보내 주세요. 한 시간에 보낼 수 있는 의견 수를 넘었어요.'
    else:
        data = form.cleaned_data
        SiteFeedback.objects.create(
            user=request.user if request.user.is_authenticated else None,
            source=data['source'], page=data['page'], text=data['text'],
        )

    if wants_json:
        return JsonResponse({'ok': not error, 'error': error}, status=status)
    if error:
        messages.error(request, error)
    else:
        messages.success(request, '의견을 보내 주셔서 고마워요.')
    return redirect(safe_destination(request, request.POST.get('next'), '/'))


class FeedbackFilterForm(forms.Form):
    status = forms.ChoiceField(
        label='상태', required=False, choices=[('', '안 읽은 의견'), ('all', '전체')],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    source = forms.ChoiceField(
        label='화면', required=False, choices=[('', '모든 화면'), *SiteFeedback.Source.choices],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )


@admin_required
@require_safe
@never_cache
def admin_feedback(request):
    filters = FeedbackFilterForm(request.GET)
    items = SiteFeedback.objects.select_related('user')
    if filters.is_valid():
        if filters.cleaned_data['status'] != 'all':
            items = items.filter(is_read=False)
        if filters.cleaned_data['source']:
            items = items.filter(source=filters.cleaned_data['source'])
    page_obj = Paginator(items, 50).get_page(request.GET.get('page'))
    for item in page_obj:
        item.page_label = GAME_PAGES.get(item.page, '')
    record(request, AccessRecord.Action.FEEDBACK_VIEW, page=page_obj.number)   # 회원 아이디가 보이는 화면
    return render(request, 'common/admin_feedback.html', {
        'filters': filters,
        'page_obj': page_obj,
        'unread_count': SiteFeedback.objects.filter(is_read=False).count(),
    })


@admin_required
@require_POST
def admin_feedback_read(request):
    """한 건(id) 또는 안 읽은 의견 전체(all=1)를 읽음으로 표시해요."""
    items = SiteFeedback.objects.filter(is_read=False)
    if request.POST.get('all') != '1':
        item_id = request.POST.get('id', '')
        items = items.filter(pk=int(item_id)) if item_id.isdigit() else items.none()
    count = items.update(is_read=True)
    messages.success(request, f'의견 {count}건을 읽음으로 표시했어요.')
    return redirect(safe_destination(request, request.POST.get('next'), reverse('common:admin_feedback')))
