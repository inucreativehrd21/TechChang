"""관리자 재작성이 Claude 사용 한도로 멈추면, 기록된 리셋 시각 5분 뒤에 같은 요청을 이어서 돌린다(2026-12-03 운영자 요청).

리셋 시각은 이미 기록되고 있다: 한도 오류 메시지('resets 3pm (Asia/Seoul)', 'try again in N minutes', ISO 시각)를
cli_errors.retry_at 이 읽어 AiProviderState(provider='claude').retry_at 에 남긴다(불명확하면 30분 뒤).
개편 구조의 재작성은 Codex 로 넘기지 않으므로(codex_blocked) 한도에 걸리면 작업이 실패로 끝나는데, 지금까지는 아무도
이어 주지 않았다. 실행기가 작업을 끝낸 직후(worker_runtime) 여기서 판단한다 — 실행 중인 명령은 자기 작업이 중복 방지 키를
쥐고 있어 스스로 다음 작업을 넣을 수 없다.

판단: 실패한 작업이 운영자 요청(관리 화면·메일)의 재작성이고, 그 작업이 시작된 뒤에도 Claude 한도가 걸려 있었으면
(리셋 시각 > 작업 시작 시각) — 같은 인자·같은 요청자로 '리셋 + 5분'에 다시 넣는다. 원고마다 최대 MAX_RESUMES 번.
"""
from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

RESUME_AFTER = timedelta(minutes=5)
MAX_RESUMES = 3
MARK = '[한도 리셋 뒤 이어서]'
VIAS = ('admin', 'mail')
COMMANDS = ('office_revise', 'auto_write_series')


def claude_resume_at(since):
    """since 뒤에도 걸려 있던 Claude 한도의 리셋 시각 + 5분. 한도 기록이 없거나 그 전에 풀렸으면 None."""
    from .models import AiProviderState
    state = AiProviderState.objects.filter(provider='claude', failure_kind='limit').first()
    if state and state.retry_at and since and state.retry_at > since:
        return state.retry_at + RESUME_AFTER
    return None


def after_job(job) -> None:
    from .jobs import enqueue
    from .audit import append
    from .models import JobRequest
    from .services import log
    if (job.status != 'failed' or job.requested_via not in VIAS or not job.args
            or job.args[0] not in COMMANDS or not job.draft_id):
        return
    when = claude_resume_at(job.started_at)
    draft = job.draft
    if when is None or draft is None or draft.status not in (draft.STATUS_HOLD, draft.STATUS_REVISING):
        return
    if JobRequest.objects.filter(draft=draft, note__startswith=MARK).count() >= MAX_RESUMES:
        log('lead', 'hold', f'Claude 사용 한도로 재작성이 {MAX_RESUMES}번 멈췄어요. 자동으로 더 잇지 않아요 — '
                            '한도가 풀린 뒤 다시 요청해 주세요.', draft=draft)
        return
    reset = when - RESUME_AFTER
    when = max(when, timezone.now() + timedelta(minutes=1))
    resumed = enqueue(list(job.args), by='한도 리셋 뒤 이어서', draft=draft, via=job.requested_via,
                      actor=job.requested_by)
    resumed.run_after, resumed.note = when, f'{MARK} 작업 #{job.pk}'
    resumed.save(update_fields=['run_after', 'note'])
    append('resume_scheduled', draft_id=draft.pk, payload={
        'job': resumed.pk, 'from_job': job.pk, 'reset_at': timezone.localtime(reset).isoformat(),
        'run_after': timezone.localtime(when).isoformat()})
    log('lead', 'hold', f'Claude 사용 한도로 재작성을 멈췄어요. 한도가 풀리는 {timezone.localtime(reset):%m-%d %H:%M} '
                        f'5분 뒤 {timezone.localtime(when):%H:%M}에 같은 요청을 이어서 진행해요.', draft=draft)
