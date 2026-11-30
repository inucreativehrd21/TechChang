"""개편 구조 성과 지표 — 운영자 개입이 얼마나 줄었나(연구실 관리 화면 표시용 데이터).

기준선(2026-11-30, 최근 45일): 발행·공개 대기 25편 중 운영자 개입 없이 나간 글 3편(12%), 1편당 운영자 재작성 요청 중앙값 5회.
운영자 개입 = 운영자 재작성 요청(자동 보완 회차 제외) 또는 직접 수정 발행.
"""
from __future__ import annotations

import statistics
from datetime import timedelta

from django.utils import timezone

BASELINE = {'since': '2026-10-16', 'until': '2026-11-30', 'published': 25, 'no_intervention': 3, 'median_requests': 5}


def intervention_stats(days: int = 45, now=None) -> dict:
    from .autopilot import MARK, VIA
    from .models import ColumnDraft, JobRequest, WorkLog
    now = now or timezone.now()
    drafts = ColumnDraft.objects.filter(created_at__gte=now - timedelta(days=days), series_key='')
    done = list(drafts.filter(status__in=[ColumnDraft.STATUS_PUBLISHED, ColumnDraft.STATUS_READY])
                .values_list('pk', flat=True))
    notes = WorkLog.objects.filter(draft_id__in=done, action='admin_note').exclude(text__contains=MARK)
    requests = {pk: 0 for pk in done}
    for pk in notes.values_list('draft_id', flat=True):
        requests[pk] += 1
    manual = set(WorkLog.objects.filter(draft_id__in=done, action='admin_edit').values_list('draft_id', flat=True))
    clean = [pk for pk in done if not requests[pk] and pk not in manual]
    auto = JobRequest.objects.filter(draft__in=drafts, requested_via=VIA)
    return {
        'days': days,
        'drafts': drafts.count(),
        'published': len(done),
        'no_intervention': len(clean),
        'no_intervention_rate': round(len(clean) / len(done), 3) if done else None,
        'median_requests': statistics.median(requests.values()) if done else None,
        'manual_edits': len(manual),
        'autopilot_jobs': auto.count(),
        'autopilot_completed': auto.filter(status='completed').count(),
        'autopilot_failed': auto.filter(status='failed').count(),
        'baseline': BASELINE,
    }
