"""자동 보완(개편 구조 v2) — 운영자가 누르던 '체크한 지적을 반영해 재작성' 버튼을 연구실이 직접 누른다.

왜(2026-11-30 운영 데이터, 최근 45일): 발행 25편 중 운영자 재작성 없이 나간 글은 3편(12%), 1편당 재작성 요청 중앙값 5회.
요청 122건 대부분이 새 정보 없는 재시도('체크한 지적 N건을 빠짐없이 반영')였다. 첫 실행 안의 보완은 28회 중 12회가
예산 부족으로 시작도 못 했다. 그래서 첫 심사 뒤 보완은 운영자 재작성과 **같은 경로**(office_revise →
RevisionRequests: 요구별 검증·채택 판정)로, 자기 예산을 가진 별도 작업으로 돌린다.

- 지적 고르기: 필수 수정(E)·팩트체크(F)·회귀(G)·사라진 강점(K). 제안(S)·이미 해결된(잠긴) 지적은 넣지 않는다.
- 다음 회차: 직전 회차가 채택(adopted)됐고 아직 검수 대기이며 고칠 지적이 남았을 때만, 최대 autopilot_rounds 회.
  채택되지 않았으면(같은 원고) 같은 시도를 반복하지 않고 운영자에게 넘긴다.
- 실패(대개 Claude 한도 — 개편 구조는 Codex 로 넘기지 않는다)는 같은 회차를 한도 해제 뒤 다시, 최대 MAX_FAILURES 번.
- 꺼져 있거나(pipeline_v2) B 프로필이면 아무것도 하지 않는다 — B 는 자체 검증 흐름이 있다.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from django.utils import timezone

logger = logging.getLogger(__name__)

VIA = 'autopilot'
MARK = '[자동 보완]'
MAX_FAILURES = 3
RETRY_AFTER = timedelta(minutes=20)
KINDS = ('must_fix', 'fact', 'regressed', 'keep')


def enabled() -> bool:
    from . import switches as SW
    from .model_router import profile
    return bool(SW.get('pipeline_v2')) and SW.get('autopilot_rounds') > 0 and profile() != 'b'


def feedback_ids(draft) -> list[str]:
    from .revision_requests import selection_rows, MAX_SELECTED_FEEDBACK
    return [r['id'] for r in selection_rows(draft) if r['kind'] in KINDS and not r.get('locked')][:MAX_SELECTED_FEEDBACK]


def _jobs(draft):
    from .models import JobRequest
    return JobRequest.objects.filter(draft=draft, requested_via=VIA)


def rounds_used(draft) -> int:
    return _jobs(draft).filter(status='completed').count()


def _args(draft, ids):
    note = f'{MARK} 편집 심사·팩트체크 지적 {len(ids)}건을 빠짐없이 반영해 주세요.'
    # --by 를 주지 않는다: office_revise 는 그 이름의 회원을 결정자로 기록하는데, 'autopilot' 이라는 이름으로 누구나 가입할 수 있다.
    # 자동 보완 표시는 JobRequest.requested_via 와 지시문 표식(MARK)으로 한다.
    return ['office_revise', '--draft', str(draft.pk), '--note', note, '--feedback', ','.join(ids)]


def start(draft, *, run_after=None):
    """다음 회차를 대기열에 넣는다. 넣었으면 JobRequest, 아니면 None."""
    from .jobs import enqueue
    from .audit import append
    if not enabled() or draft is None or draft.status != draft.STATUS_HOLD:
        return None
    if rounds_used(draft) >= _max_rounds():
        return None
    ids = feedback_ids(draft)
    if not ids:
        return None
    job = enqueue(_args(draft, ids), by=VIA, draft=draft, via=VIA)
    if run_after:
        job.run_after = run_after
        job.save(update_fields=['run_after'])
    append('autopilot_queued', draft_id=draft.pk, payload={'job': job.pk, 'round': rounds_used(draft) + 1,
                                                          'feedback': ids})
    return job


def _max_rounds() -> int:
    from . import switches as SW
    return int(SW.get('autopilot_rounds'))


def _retry(job):
    from .jobs import enqueue
    from .resume import claude_resume_at
    # Claude 한도로 실패했으면 기록된 리셋 5분 뒤에(2026-12-02 #78: 20분 간격 재시도 3번이 모두 한도 안에서 실패)
    when = claude_resume_at(job.started_at) or timezone.now() + RETRY_AFTER
    retry = enqueue(list(job.args), by=VIA, draft=job.draft, via=VIA)
    retry.run_after = when
    retry.save(update_fields=['run_after'])
    return retry


def _stop(draft, reason):
    from .services import log
    log('lead', 'hold', f'자동 보완을 멈추고 운영자 검수로 넘겨요: {reason}'[:300], draft=draft)
    if draft.publish_at:          # 예약 공개 원고면 공개 전에 손볼 수 있게 알린다
        from common.management.commands.auto_write_columns import TOPICS
        from .schedule import alert_not_ready
        alert_not_ready(draft, TOPICS.get(draft.topic, {}).get('label', draft.topic), reason)


def after_job(job) -> None:
    """실행기가 작업을 끝낸 직후 부른다 — 자동 보완 작업이면 다음 회차·재시도·멈춤을 정한다."""
    if job.requested_via != VIA or not job.draft_id or not enabled():
        return
    from .models import ColumnDraft
    draft = ColumnDraft.objects.get(pk=job.draft_id)
    if draft.status != ColumnDraft.STATUS_HOLD:
        return                     # 통과(공개 대기·발행) 또는 운영자 처리
    if job.status == 'failed':
        if _jobs(draft).filter(status='failed').count() < MAX_FAILURES:
            _retry(job)
        else:
            _stop(draft, f'자동 보완 작업이 {MAX_FAILURES}번 실패했어요(대개 구독 한도).')
        return
    if job.status != 'completed':
        return
    decision = ((draft.qa_report or {}).get('admin_revision') or {})
    if decision.get('status') != 'adopted':
        reasons = ' / '.join(decision.get('reasons') or [])[:200]
        _stop(draft, f'{rounds_used(draft)}회차 보완이 채택되지 않았어요 — {reasons or "사유 없음"}')
        return
    if not start(draft):
        left = len(feedback_ids(draft))
        _stop(draft, f'자동 보완 {rounds_used(draft)}회를 마쳤어요' + (f'(남은 지적 {left}건).' if left else
                                                                     '(남은 필수 지적 없음 — 점수·제안만 남았어요).'))
