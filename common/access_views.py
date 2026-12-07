from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from .audit import record
from .models import AccessRecord
from .views import admin_required


class AccessRecordFilterForm(forms.Form):
    start = forms.DateField(
        label='시작일', required=False,
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'}),
    )
    end = forms.DateField(
        label='종료일', required=False,
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'}),
    )
    actor = forms.CharField(
        label='행위자 사용자명', required=False, max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'autocomplete': 'off', 'spellcheck': 'false'}),
    )
    action = forms.ChoiceField(
        label='종류', required=False,
        choices=[('', '일반 회원 로그인 제외'), *AccessRecord.Action.choices],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    def clean(self):
        data = super().clean()
        start, end = data.get('start'), data.get('end')
        if start and end and end < start:
            self.add_error('end', '종료일은 시작일과 같거나 이후여야 해요.')
        return data


@admin_required
@require_safe
@never_cache
def access_records(request):
    filters = AccessRecordFilterForm(request.GET)
    records = AccessRecord.objects.none()
    if filters.is_valid():
        data = filters.cleaned_data
        records = AccessRecord.objects.all()
        if data['start']:
            records = records.filter(at__date__gte=data['start'])
        if data['end']:
            records = records.filter(at__date__lte=data['end'])
        if data['actor']:
            records = records.filter(actor_name__icontains=data['actor'])
        if data['action']:
            records = records.filter(action=data['action'])
        else:
            records = records.exclude(action=AccessRecord.Action.MEMBER_LOGIN)

    last_review = AccessRecord.objects.filter(action=AccessRecord.Action.RECORDS_REVIEWED).first()
    return render(request, 'common/admin_access_records.html', {
        'filters': filters,
        'page_obj': Paginator(records, 50).get_page(request.GET.get('page')),
        'last_review': last_review,
    })


@admin_required
@require_POST
def mark_records_reviewed(request):
    if record(request, AccessRecord.Action.RECORDS_REVIEWED):
        messages.success(request, '이번 달 접근 기록 점검을 기록했어요.')
    else:
        messages.error(request, '점검 완료를 기록하지 못했어요. 다시 시도해 주세요.')
    return redirect('common:admin_access_records')
