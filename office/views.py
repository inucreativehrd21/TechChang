"""
연구실 뷰.
  공개:   /lab/            픽셀 연구실 + 최근 회의·결정·작업 로그
          /lab/state.json  캔버스가 폴링하는 상태
  관리자: /lab/admin/      회의 안건 선택 · 보류 칼럼 검수 · 작업 로그 · 수동 소집
"""
import os
import json
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .security import operator_required as admin_required
from common.views import admin_otp_required, _admin_otp_session_ok
from . import github
from .agents import AGENTS, MEETING_ORDER, public_roster, public_roster_groups
from .models import ColumnDraft, Decision, Meeting, Task, WorkLog
from .publiclog import post_id, public_line, public_logs

TOPIC_LABEL = {'hrd': 'HRD', 'data': '데이터분석', 'coding': '프로그래밍'}


def _public_meeting(meeting):
    if meeting is None:
        return None
    from .agenda import public_item
    decisions = []
    for decision in meeting.decisions.all():
        if decision.kind not in (Decision.KIND_COLUMN, Decision.KIND_SERIES) or not decision.chosen_key:
            continue
        item = public_item(decision)
        if item:
            decisions.append(item)
    return {
        'id': meeting.id, 'week_start': meeting.week_start.isoformat(), 'held_at': meeting.held_at.isoformat(),
        'summary': meeting.public_summary,
        'transcript': ([{'agent': 'lead', 'name': AGENTS['lead']['name'], 'round': 1,
                         'text': meeting.public_summary}] if meeting.public_summary else []),
        'decisions': decisions,
    }


def decorate_logs(qs):
    out = []
    for l in qs:
        a = AGENTS.get(l.agent)
        if not a:
            continue
        l.agent_name, l.agent_color = a['name'], a['sprite']['shirt']
        out.append(l)
    return out


def _public_log_rows(limit: int = 20) -> list:
    """공개 연구실에 내보낼 활동 로그. 원문 대신 publiclog 가 다듬은 문장을 쓴다."""
    rows = []
    qs = WorkLog.objects.select_related('draft').order_by('-created_at')[:120]
    for log, label, line in public_logs(qs, limit=limit):
        a = AGENTS.get(log.agent)
        if not a:
            continue
        pid = post_id(log)
        rows.append({'agent': log.agent, 'agent_name': a['name'], 'agent_color': a['sprite']['shirt'],
                     'action': log.action, 'label': label, 'text': line, 'created_at': log.created_at,
                     'url': reverse('community:detail', args=[pid]) if pid else ''})
    return rows


def _agent_status():
    """에이전트별 최근 '공개 가능한' 활동 1건 → 상태 말풍선.

    말풍선도 로그 원문을 그대로 쓰면 운영자 지시문·정비 내역이 캔버스에 뜬다.
    publiclog 를 통과한 문장만 쓴다.
    """
    latest = {}
    for wl in WorkLog.objects.select_related('draft').order_by('-created_at')[:300]:
        if wl.agent in AGENTS and wl.agent not in latest:
            line = public_line(wl)
            if line:
                latest[wl.agent] = (wl, line)
        if len(latest) == len(AGENTS):
            break
    now = timezone.now()
    result = []
    for a in public_roster():
        found = latest.get(a['key'])
        status = {'action': 'idle', 'text': '', 'age_min': None}
        if found:
            wl, line = found
            status = {'action': wl.action, 'text': line,
                      'age_min': int((now - wl.created_at).total_seconds() // 60)}
        result.append({**a, 'status': status})
    return result


def _lab_assets_url():
    """media/lab/manifest.json 이 있으면 그 URL — 캔버스가 타일 모드로 전환된다. 없으면 ''."""
    path = os.path.join(settings.MEDIA_ROOT, 'lab', 'manifest.json')
    if not os.path.exists(path):
        return ''
    ver = int(os.path.getmtime(path))
    return f"{settings.MEDIA_URL.rstrip('/')}/lab/manifest.json?v={ver}"


@never_cache
def making(request, question_id):
    """발행 칼럼의 제작·심사 기록 — 운영진에게만 공개."""
    from .security import is_operator
    if not is_operator(request.user):
        from django.http import Http404
        raise Http404
    from .making import build_making
    draft = get_object_or_404(ColumnDraft.objects.select_related('question', 'decision__meeting'),
                              question_id=question_id, question__is_deleted=False,
                              status=ColumnDraft.STATUS_PUBLISHED)
    data = build_making(draft)
    if data is None:
        from django.http import Http404
        raise Http404
    response = render(request, 'office/making.html', {'mk': data, 'question': draft.question})
    response['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
    return response


def office_home(request):
    meeting = Meeting.objects.prefetch_related('decisions').first()
    recent_drafts = list(ColumnDraft.objects.filter(status=ColumnDraft.STATUS_PUBLISHED, question__isnull=False)
                         .select_related('question')[:6])
    # 공개 페이지에는 '무엇을 쓰기로 했는지'만 보여 준다. 사이트 개선·운영 안건은
    # 독자의 관심사가 아니고, 탈락 선택지와 그 사유는 내부 판단이라 내보내지 않는다.
    decisions = []
    if meeting:
        from .agenda import public_item
        for d in meeting.decisions.all():
            if d.kind not in (Decision.KIND_COLUMN, Decision.KIND_SERIES) or not d.chosen_key:
                continue
            # 선택지 제목은 '기존 칼럼 /123/ 보강: …' 같은 내부 기획 문장이라 독자가 읽을 형태로 바꾼다(office.agenda)
            item = public_item(d)
            if item:
                item['topic_name'] = '연재' if d.kind == Decision.KIND_SERIES else TOPIC_LABEL.get(d.topic, '')
                decisions.append(item)
    for d in recent_drafts:
        d.topic_name = TOPIC_LABEL.get(d.topic, '')
    from . import switches as SW
    from django.contrib.staticfiles import finders
    v2 = bool(SW.get('pipeline_v2'))
    # 개편 구조면 새 공개 화면. 마법사 장면(Codex 제작 자산)이 아직 없으면 같은 틀에 기존 입체 연구실을 띄운다.
    wizard = v2 and bool(finders.find('img/lab/wizard/layout.json'))
    return render(request, 'office/office_v2.html' if v2 else 'office/office.html', {
        'lab_scene': 'wizard' if wizard else 'plate',
        'autopilot_rounds': SW.get('autopilot_rounds'),
        'roster_groups': public_roster_groups(),
        'roster': public_roster(),
        'agent_count': len(AGENTS),
        'meeting': meeting,
        'public_decisions': decisions,
        'recent_drafts': recent_drafts,
        'logs': _public_log_rows(limit=20),
        'assets_url': _lab_assets_url(),
        'media_url': settings.MEDIA_URL.rstrip('/') + '/lab/',
    })


def office_live(request):
    """'칼럼이 만들어지는 과정' 라이브 표시용 — 파일 하나와 회의 한 건만 읽는 가벼운 응답 (office.live)."""
    from . import live
    res = JsonResponse(live.snapshot())
    res['Cache-Control'] = 'no-store'
    return res


def _ready_columns() -> dict:
    """공개 대기(심사·승인을 마친) 칼럼 — 연구실 장면이 탁자 위에 떠 있는 주문서로 보여 줘요.
    공개 전이라 제목·본문은 내보내지 않고 편수·분야·공개 예정 시각만."""
    rows = list(ColumnDraft.objects.filter(status=ColumnDraft.STATUS_READY)
                .order_by(F('publish_at').asc(nulls_last=True)).values('topic', 'series_key', 'publish_at')[:5])
    items = [{'topic': '연재' if r['series_key'] else TOPIC_LABEL.get(r['topic'], ''),
              'publish_at': timezone.localtime(r['publish_at']).isoformat() if r['publish_at'] else None}
             for r in rows]
    return {'count': ColumnDraft.objects.filter(status=ColumnDraft.STATUS_READY).count(),
            'next_at': next((i['publish_at'] for i in items if i['publish_at']), None), 'items': items}


def office_state(request):
    meeting = Meeting.objects.prefetch_related('decisions').first()
    return JsonResponse({
        'now': timezone.localtime().isoformat(),
        'ready': _ready_columns(),
        'agents': _agent_status(),
        'meeting': _public_meeting(meeting),
        'recent_logs': [{'agent': r['agent'], 'name': r['agent_name'], 'action': r['action'],
                         'label': r['label'], 'text': r['text'],
                         'at': timezone.localtime(r['created_at']).strftime('%m-%d %H:%M')}
                        for r in _public_log_rows(limit=20)],
    })


# ───────────────────────────── 관리자
@admin_required
def observatory(request):
    from . import switches as SW
    v2 = bool(SW.get('pipeline_v2'))
    return render(request, 'office/observatory.html', {
        'team_roster': [{'key': key, 'name': AGENTS[key]['name'], 'title': AGENTS[key]['title']}
                        for key in ('lead', 'hrd', 'data', 'coding', 'checker', 'critic', 'charter', 'editor')],
        # 개편 구조면 검증 고리 배치 + 사람이 아닌 공정 칸, 스위치를 끄면 이전 4단 트리 그대로
        'board': 'v2' if v2 else 'v1',
        'stations': [{'key': 'lint', 'name': '원고 점검기', 'title': '코드 자동 점검'},
                     {'key': 'autopilot', 'name': '자동 보완', 'title': '심사 지적 재작성'},
                     {'key': 'release', 'name': '공개', 'title': '운영자 승인'}] if v2 else [],
    })


@admin_required
def observatory_state(request):
    from .observatory import snapshot
    return JsonResponse(snapshot())


@admin_required
def observatory_detail(request):
    from .observatory import detail
    return JsonResponse(detail(request.GET.get('run', ''), request.GET.get('item', '')))


JOB_LABEL = {'office_revise': '재작성', 'auto_write_series': '연재 재작성', 'office_publish': '칼럼 제작',
             'hold_meeting': '편집회의', 'make_newsletter': '연구실 위클리', 'polish_meeting': '회의록 다듬기',
             'update_column_map': '칼럼 지도 갱신', 'remake_column': '칼럼 리메이크'}


@admin_required
def office_admin(request, *, decision_payload=None, decision_errors=None, decision_meeting_id=None, response_status=200):
    from common.models import LogAnalysisReport, LogFinding

    meetings = list(Meeting.objects.prefetch_related('decisions').order_by('-held_at')[:8])
    if decision_meeting_id and (not meetings or meetings[0].pk != decision_meeting_id):
        selected = get_object_or_404(Meeting.objects.prefetch_related('decisions'), pk=decision_meeting_id)
        meetings = [selected] + [m for m in meetings if m.pk != selected.pk]
    held = list(ColumnDraft.objects.filter(
        status__in=[ColumnDraft.STATUS_HOLD, ColumnDraft.STATUS_REVISING]).select_related('decision'))
    ready = list(ColumnDraft.objects.filter(status=ColumnDraft.STATUS_READY).order_by('publish_at'))
    from .models import JobRequest
    from .draft_state import active_jobs, state_of
    from .revision_requests import selection_rows
    from .autopilot import MARK
    from .metrics import intervention_stats
    from . import revision_ledger as RL
    busy = active_jobs([d.pk for d in held + ready])       # 재작성이 대기열·실행 중인 원고는 입력·승인·반려를 숨긴다
    for d in held + ready:
        d.busy_job = busy.get(d.pk)
        d.busy_state = state_of(d, d.busy_job)
        d.feedback_refs = selection_rows(d)           # 지적 장부 상태(새·반복·회귀·해결 잠금)와 기본 선택 포함
        for ref in d.feedback_refs:
            ref['code_check'] = ref['kind'] == 'must_fix' and ref['text'].startswith('[원고 점검기] ')
        report = d.qa_report or {}
        d.revision_items = (report.get('admin_revision') or {}).get('items') or []
        d.automatic_note = d.admin_note.startswith(MARK)
        d.busy_feedback = _picked_counts(d.busy_job, d.feedback_refs)
        ledger = RL.ledger_for(d)
        d.ledger_rounds = ledger.get('rounds') or []
        d.ledger_resolved = RL.resolved_items(ledger)
        d.ledger_keeps = ledger.get('keeps') or []
        review = report.get('title_review') or {}
        d.title_review = review if review.get('subject') == d.subject else {}   # 제목이 바뀐 뒤의 옛 후보는 숨겨요
    jobs = list(JobRequest.objects.select_related('draft').order_by('-created_at')[:30])
    _decorate_autopilot(held + ready, jobs)
    for j in jobs:       # 작업 목록에는 명령어(office_revise --draft 9) 대신 사람이 읽는 이름과 원고 제목을 보인다
        j.action_label = JOB_LABEL.get((j.args or [''])[0], j.label or '작업')
    jobs_active = [j for j in jobs if j.status in ('pending', 'started', 'quarantined')]
    jobs_past = [j for j in jobs if j.status not in ('pending', 'started', 'quarantined')]
    recent_drafts = ColumnDraft.objects.exclude(
        status__in=[ColumnDraft.STATUS_HOLD, ColumnDraft.STATUS_REVISING, ColumnDraft.STATUS_READY]
    ).select_related('question')[:12]
    logs = decorate_logs(WorkLog.objects.select_related('draft', 'meeting')[:80])
    from .audit import snapshot, fingerprint
    for d in held + list(recent_drafts) + ready:
        d.topic_name = TOPIC_LABEL.get(d.topic, '')
        if d.status in (ColumnDraft.STATUS_HOLD, ColumnDraft.STATUS_READY) and not getattr(d, 'busy_state', None):
            d.approval_version = fingerprint(snapshot(d))
            if d.status == ColumnDraft.STATUS_HOLD:
                from .approval import policy
                try:
                    policy(d)
                    d.approval_blocker = ''
                except ValueError as exc:
                    d.approval_blocker = str(exc)
                    from .manual_edit import blocker
                    d.manual_hint = blocker(d)
                    d.manual_open = not d.manual_hint
                    d.manual_saved = request.session.get(f'manual_edit_{d.pk}') if d.manual_open else None
                    d.manual_otp = d.manual_open and _admin_otp_session_ok(request)
    for m in meetings:
        for d in m.decisions.all():
            d.topic_name = TOPIC_LABEL.get(d.topic, '')
            if m == meetings[0]:
                from .decision_review import decorate
                decorate(d, decision_payload if m.pk == decision_meeting_id else None,
                         (decision_errors or {}).get(d.pk, ''))
        # 회의록 탭용: 발언에 이름·색 부여
        m.turns = [
            {'name': AGENTS[t['agent']]['name'], 'title': AGENTS[t['agent']]['title'],
             'color': AGENTS[t['agent']]['sprite']['shirt'], 'round': t.get('round', 1), 'text': t['text']}
            for t in m.transcript if t.get('agent') in AGENTS
        ]
    tasks = list(Task.objects.exclude(status__in=[Task.ST_DONE, Task.ST_REJECTED])
                 .select_related('decision', 'finding')[:30])
    pending_findings = list(LogFinding.objects.filter(status=LogFinding.STATUS_PENDING))
    recent_findings = list(LogFinding.objects.exclude(status=LogFinding.STATUS_PENDING)
                           .prefetch_related('tasks')[:10])
    crew_pending = sum(1 for t in tasks if t.status == Task.ST_BACKLOG) + len(pending_findings)
    done_tasks = list(Task.objects.filter(status__in=[Task.ST_DONE, Task.ST_REJECTED, Task.ST_PR])
                      .select_related('decision')[:10])
    job_log = _job_log_tail() if _admin_otp_session_ok(request) else '원본 작업 로그는 관리자 재인증 후 확인할 수 있어요.'
    from . import switches as SW
    open_meeting = next((m for m in meetings if m.status == Meeting.STATUS_OPEN), None)
    from .draft_state import ATTENTION
    working = [d for d in held if d.busy_state and d.busy_state != ATTENTION]       # 재작성 대기·진행 중
    attention = [d for d in held if d.busy_state == ATTENTION]                      # 종료 확인이 필요한 작업
    note = ' · '.join(x for x in (f'재작성 중 {len(working)}' if working else '',
                                  f'종료 확인 {len(attention)}' if attention else '') if x)
    status = [   # 위쪽 상태 줄 — 누르면 해당 탭으로
        {'tab': 'decisions', 'label': '결정 대기 안건', 'n': open_meeting.pending_count if open_meeting else 0},
        {'tab': 'drafts', 'label': '검수 대기 원고', 'n': len(held) - len(working) - len(attention), 'note': note},
        {'tab': 'drafts', 'label': '공개 대기', 'n': len(ready),
         'note': f'다음 {timezone.localtime(ready[0].publish_at):%m/%d %H:%M}' if ready and ready[0].publish_at else ''},
        {'tab': 'crew', 'label': '정비·지적사항', 'n': crew_pending},
    ]
    return render(request, 'office/admin.html', {
        'status': status, 'switch_groups': SW.panel(), 'switch_summary': SW.summary(),
        'intervention': _intervention_display(intervention_stats()),
        'meetings': meetings, 'held': held, 'ready': ready, 'jobs': jobs, 'jobs_active': jobs_active, 'jobs_past': jobs_past,
        'recent_drafts': recent_drafts, 'logs': logs,
        'tasks': tasks, 'done_tasks': done_tasks, 'github_ok': github.available(),
        'pending_findings': pending_findings, 'recent_findings': recent_findings,
        'analysis_reports': list(LogAnalysisReport.objects.filter(pk__in=(6, 24, 72, 168)).order_by('-hours')),
        'crew_pending': crew_pending,
        'agents': AGENTS, 'topic_label': TOPIC_LABEL, 'job_log': job_log,
        'manual_jobs_available': (os.environ.get('CLAUDE_BACKEND', 'api').lower() == 'cli'
                                  or (bool(getattr(settings, 'ANTHROPIC_API_KEY', ''))
                                      and os.environ.get('AI_ALLOW_PAID_API', 'false').lower() == 'true')),
    }, status=response_status)


def _decorate_autopilot(drafts, jobs):
    from .autopilot import VIA
    from .models import JobRequest
    from .switches import get

    draft_ids = {d.pk for d in drafts} | {j.draft_id for j in jobs if j.requested_via == VIA}
    latest, completed, labels = {}, {}, {}
    maximum = get('autopilot_rounds')
    for job_id, draft_id, status, created_at in (
        JobRequest.objects.filter(draft_id__in=draft_ids, requested_via=VIA)
        .order_by('created_at', 'pk').values_list('pk', 'draft_id', 'status', 'created_at')
    ):
        round_no = completed.get(draft_id, 0) + 1
        # 설정의 최대 횟수가 줄어도 이미 예약한 회차는 실행될 수 있어요.
        labels[job_id] = f'자동 보완 {round_no}/{maximum}회차' if maximum >= round_no else f'자동 보완 {round_no}회차'
        latest[draft_id] = created_at
        if status == 'completed':
            completed[draft_id] = round_no
    stopped = {}
    for draft_id, created_at, reason in (
        WorkLog.objects.filter(draft_id__in=[d.pk for d in drafts if not d.busy_state], action='hold',
                               agent='lead', text__startswith='자동 보완을 멈추고')
        .order_by('-created_at', '-pk').values_list('draft_id', 'created_at', 'text')
    ):
        if draft_id not in latest or created_at >= latest[draft_id]:
            stopped.setdefault(draft_id, reason.partition(': ')[2] or reason)
    for draft in drafts:
        if draft.busy_job and draft.busy_job.requested_via == VIA:
            draft.autopilot_label = labels.get(draft.busy_job.pk, '자동 보완')
        if draft.status == ColumnDraft.STATUS_HOLD and not draft.busy_state:
            draft.autopilot_stop = stopped.get(draft.pk, '')
    for job in jobs:
        if job.requested_via == VIA:
            job.autopilot_label = labels.get(job.pk, '자동 보완')


def _intervention_display(stats):
    baseline = stats['baseline']
    baseline_rate = baseline['no_intervention'] / baseline['published']
    stats['baseline_percent'] = baseline_rate * 100
    if stats['published']:
        stats['no_intervention_percent'] = stats['no_intervention_rate'] * 100
        stats['rate_delta'] = round(stats['no_intervention_percent'] - stats['baseline_percent'], 1)
        stats['request_delta'] = stats['median_requests'] - baseline['median_requests']
    return stats


@admin_required
@require_POST
def switch_set(request, key):
    """설정 탭 — 기능 스위치 하나를 바꾸거나 기본값으로 되돌린다(office.switches)."""
    from django.http import Http404

    from . import switches as SW
    spec = SW.BY_KEY.get(key)
    if spec is None:
        raise Http404
    try:
        if request.POST.get('reset'):
            SW.reset(key)
            messages.success(request, f'{spec.label}: 기본값({SW.value_label(spec, spec.default)})으로 되돌렸어요.')
        else:
            raw = request.POST.get('value', '')
            if spec.kind == 'bool' and raw not in ('on', 'off'):
                raw = 'on' if request.POST.get('enabled') else 'off'
            value = SW.set_value(key, raw, request.user)
            messages.success(request, f'{spec.label}: {SW.value_label(spec, value)}(으)로 바꿨어요. 다음 제작부터 적용돼요.')
    except ValueError as exc:
        messages.error(request, f'{spec.label}: {exc}')
    return redirect(reverse('office:admin') + '#settings')


@admin_required
@require_POST
def decision_choose(request, decision_id):
    """이전 개별 저장 주소도 같은 검증·잠금 규칙을 사용해요."""
    d = get_object_or_404(Decision, pk=decision_id)
    from django.http import QueryDict
    from .decision_review import decorate
    payload = QueryDict(mutable=True)
    for item in d.meeting.decisions.all():
        decorate(item)
        payload.appendlist('decision_ids', str(item.pk))
        payload[f'version_{item.pk}'] = item.review_token
    payload[f'choice_{d.pk}'] = request.POST.get('key', '')
    payload[f'note_{d.pk}'] = request.POST.get('note', d.note)
    return _save_meeting_decisions(request, d.meeting_id, payload)


@admin_required
@require_POST
def meeting_decisions_save(request, meeting_id):
    get_object_or_404(Meeting, pk=meeting_id)
    return _save_meeting_decisions(request, meeting_id, request.POST)


def _save_meeting_decisions(request, meeting_id, payload):
    from .decision_review import save_review, ReviewError
    try:
        result = save_review(meeting_id, payload, request.user)
    except ReviewError as exc:
        messages.error(request, str(exc))
        return office_admin(request, decision_payload=payload, decision_errors=exc.errors,
                            decision_meeting_id=meeting_id, response_status=409)
    if result['polish']:
        # 전체 저장 트랜잭션이 끝난 뒤에 한 번만 후속 요약을 예약해요.
        _spawn(request, ['polish_meeting', '--meeting', str(meeting_id)])
    messages.success(request, f"선택·의견 {result['changed']}개 안건을 저장했어요. 미결정 {result['pending']}개예요.")
    return redirect(reverse('office:admin') + '#decisions')


@admin_required
@require_POST
def draft_publish(request, draft_id):
    from .approval import approve_for_release
    get_object_or_404(ColumnDraft, pk=draft_id)
    mode = request.POST.get('mode', 'normal')
    if mode not in ('normal', 'exception'):     # 직접 수정 발행(manual)은 draft_manual_publish 로만
        messages.error(request, f'원고 #{draft_id}: 올바른 승인 방식을 선택해 주세요.')
        return redirect(reverse('office:admin') + '#drafts')
    if mode == 'exception' and not _admin_otp_session_ok(request):
        request.session['admin_otp_next'] = reverse('office:admin') + '#drafts'
        return redirect('common:admin_otp')
    try:
        draft = approve_for_release(draft_id, request.user, expected_snapshot=request.POST.get('version'),
                                    reason=request.POST.get('reason', ''), mode=mode,
                                    now=bool(request.POST.get('now')))
        if request.POST.get('now'):
            messages.success(request, f'원고 #{draft.pk}: 공개했어요.')
        elif draft.publish_at:
            messages.success(request, f'원고 #{draft.pk}: 승인을 마치고 공개 대기로 옮겼어요. 예정 시각에 공개돼요.')
        else:
            messages.success(request, f'원고 #{draft.pk}: 승인을 마치고 공개 대기로 옮겼어요. 지금 공개를 누르면 공개돼요.')
    except ValueError as exc:
        messages.error(request, f'원고 #{draft_id}: {exc}')
    return redirect(reverse('office:admin') + '#drafts')


@admin_required
@require_POST
def draft_manual_publish(request, draft_id):
    """재작성 두 번 뒤에도 심사를 통과하지 못한 원고 — 운영자가 직접 고친 판을 바로 공개하거나 공개 대기로 올린다(office.manual_edit)."""
    from .manual_edit import publish
    get_object_or_404(ColumnDraft, pk=draft_id)
    key = f'manual_edit_{draft_id}'
    typed = {k: request.POST.get(k, '') for k in ('subject', 'content', 'reason')}
    if not _admin_otp_session_ok(request):    # 심사를 건너뛰는 공개라 예외 승인처럼 재인증을 요구한다
        if typed['content'].strip():          # 재인증 다녀오는 동안 고쳐 쓴 판이 사라지지 않게 보관
            request.session[key] = typed
        request.session['admin_otp_next'] = reverse('office:admin') + '#drafts'
        return redirect('common:admin_otp')
    try:
        draft = publish(draft_id, request.user, expected_snapshot=request.POST.get('version'),
                        now=bool(request.POST.get('now')), **typed)
        request.session.pop(key, None)
        if draft.status == ColumnDraft.STATUS_PUBLISHED:
            messages.success(request, f'원고 #{draft.pk}: 직접 수정한 판을 공개했어요.')
        elif draft.publish_at:
            messages.success(request, f'원고 #{draft.pk}: 직접 수정한 판을 공개 대기로 올렸어요. '
                                      f'{timezone.localtime(draft.publish_at):%m/%d %H:%M}에 공개돼요.')
        else:
            messages.success(request, f'원고 #{draft.pk}: 직접 수정한 판을 공개 대기로 올렸어요. 예정 시각이 지나 '
                                      f'자동 공개 일정이 없어요 — 공개 대기 목록에서 지금 공개를 눌러 주세요.')
    except ValueError as exc:
        request.session[key] = typed
        messages.error(request, f'원고 #{draft_id}: {exc}')
    return redirect(reverse('office:admin') + '#drafts')


@admin_required
@require_POST
def draft_reject(request, draft_id):
    from .approval import revoke
    from .audit import append
    from .draft_state import guard

    with transaction.atomic():
        draft = get_object_or_404(ColumnDraft.objects.select_for_update(), pk=draft_id)
        if draft.status != ColumnDraft.STATUS_HOLD:
            messages.info(request, '원고의 검수 상태가 바뀌었어요. 현재 상태를 확인해 주세요.')
            return redirect(reverse('office:admin') + '#drafts')
        busy = guard(draft, '반려')
        if busy:
            messages.error(request, busy)
            return redirect(reverse('office:admin') + '#drafts')

        revoke(draft, request.user, '반려')
        draft.status, draft.decided_by, draft.decided_at = ColumnDraft.STATUS_REJECTED, request.user, timezone.now()
        draft.save(update_fields=['status', 'decided_by', 'decided_at'])
        notice = _publish_rejection_notice(draft)
        append('rejected', actor_id=request.user.pk, draft_id=draft.pk,
               payload={'subject': draft.subject, 'notice_question_id': notice.pk})
        WorkLog.objects.create(agent='lead', action='reject', draft=draft, text=f'관리자 반려: {draft.subject}')

    notice_url = reverse('community:detail', kwargs={'question_id': notice.pk})
    messages.success(request, format_html('원고를 반려하고 <a href="{}">반려 공지</a>를 발행했어요.', notice_url))
    return redirect(reverse('office:admin') + '#drafts')


def _publish_rejection_notice(draft):
    from community.models import Category, Question

    title = ' '.join(draft.subject.split())
    subject = f'[안내] 칼럼 반려 — {title}' if title else '[안내] 칼럼 반려'
    limit = Question._meta.get_field('subject').max_length
    if len(subject) > limit:
        subject = subject[:limit - 1] + '…'

    # 칼럼 제목에 담긴 마크다운과 HTML 문자를 본문에서 그대로 보여 줘요.
    plain_title = title.translate(str.maketrans({ch: f'&#{ord(ch)};' for ch in r'\`*_[]<>&~'}))
    manuscript = f'「{plain_title}」 원고' if title else '이번 칼럼 원고'
    planned = f'{timezone.localtime(draft.publish_at):%m월 %d일 %H:%M}에 발행할 예정이었던 ' if draft.publish_at else ''
    content = (
        '안녕하세요. 테크창 운영팀이에요.\n\n'
        f'검수 결과, {planned}{manuscript}는 발행 기준을 충족하지 못해 반려했어요. '
        '칼럼을 기다려 주신 독자 여러분께 감사드려요.\n\n'
        '테크창은 사실 확인과 편집 심사를 거친 칼럼을 소개하고 있어요. '
        '앞으로도 믿고 읽을 수 있는 칼럼을 전해 드리기 위해 발행 전에 꼼꼼히 검수할게요.'
    )
    category, _ = Category.objects.get_or_create(name='공지사항', defaults={'description': '공지사항'})
    return Question.objects.create(category=category, author=draft.decided_by, subject=subject,
                                   content=content, create_date=draft.decided_at)


def _picked_counts(job, refs):
    """대기·진행 중 재작성 작업이 반영하기로 한 지적 수 — 상태 패널에 '필수 2 · 제안 5'처럼 보인다."""
    args = list(getattr(job, 'args', None) or [])
    if '--feedback' not in args or args.index('--feedback') + 1 >= len(args):
        return []
    ids = set(filter(None, args[args.index('--feedback') + 1].split(',')))
    kinds = {}
    for r in refs:
        if r['id'] in ids:
            kinds[r['label']] = kinds.get(r['label'], 0) + 1
    return list(kinds.items())


def _spawn(request, args: list):
    """웹 서비스의 자식 프로세스로 만들지 않고 cron 작업 대기열에 넣는다."""
    from .jobs import enqueue
    enqueue(args, by=request.user.username, actor=request.user)


def _job_log_tail(lines: int = 60) -> str:
    p = os.path.join(settings.BASE_DIR, 'logs', 'office_jobs.log')
    if not os.path.exists(p):
        return ''
    with open(p, encoding='utf-8', errors='replace') as f:
        return ''.join(f.readlines()[-lines:])


@admin_required
@admin_otp_required
def admin_activity(request):
    """관리 화면이 폴링하는 실시간 활동 — 작업 로그 · 진행 중 작업 · 프로세스 출력."""
    since_id = request.GET.get('since')
    qs = WorkLog.objects.select_related('draft')[:60]
    logs = []
    for l in qs:
        a = AGENTS.get(l.agent)
        if not a:
            continue
        logs.append({
            'id': l.id, 'agent': l.agent, 'name': a['name'], 'color': a['sprite']['shirt'],
            'action': l.action, 'text': l.text, 'draft_id': l.draft_id,
            'at': timezone.localtime(l.created_at).strftime('%m/%d %H:%M:%S'),
        })
    from django.db.models import Q
    from .draft_state import active_jobs, state_of
    # 재작성이 아직 대기열에 있어 원고 상태가 검수 대기 그대로여도 '진행 중'이다 — 화면이 이 목록으로 자동 갱신을 판단한다
    drafts = list(ColumnDraft.objects.filter(
        Q(status=ColumnDraft.STATUS_REVISING)
        | Q(status__in=(ColumnDraft.STATUS_HOLD, ColumnDraft.STATUS_READY),
            job_requests__status__in=('pending', 'started'))).distinct())
    jobs = active_jobs(d.pk for d in drafts)
    running = [
        {'id': d.id, 'subject': d.subject or d.brief, 'topic': TOPIC_LABEL.get(d.topic, ''),
         'since': timezone.localtime(d.decided_at or d.created_at).strftime('%H:%M'),
         'job': jobs[d.pk].pk if d.pk in jobs else None, 'state': state_of(d, jobs.get(d.pk))}
        for d in drafts
    ]
    running += [
        {'id': f'T{t.id}', 'subject': t.title, 'topic': '정비',
         'since': timezone.localtime(t.decided_at or t.created_at).strftime('%H:%M')}
        for t in Task.objects.filter(status=Task.ST_WORKING)
    ]
    return JsonResponse({
        'now': timezone.localtime().strftime('%H:%M:%S'),
        'logs': logs,
        'latest_id': logs[0]['id'] if logs else 0,
        'has_new': bool(logs and since_id and str(logs[0]['id']) != str(since_id)),
        'running': running,
        'job_log': _job_log_tail(),
    })


@admin_required
@require_POST
def draft_revise(request, draft_id):
    """운영자 코멘트를 반영해 다시 쓰도록 연구팀에 되돌린다 (작업 대기열 → cron 실행기가 실행).

    같은 원고에 요청이 두 번 들어가지 않게 원고 행을 잠근 채 '진행 중 작업'을 확인하고 저장한다 — 더블클릭·새로고침 재전송·
    두 탭에서 동시에 눌러도 수정 지시·감사 기록·작업이 한 번만 만들어진다."""
    get_object_or_404(ColumnDraft, pk=draft_id)
    from .draft_state import guard
    from .revision_requests import selection_rows, MAX_SELECTED_FEEDBACK
    note = request.POST.get('note', '').strip()
    picked = set(request.POST.getlist('feedback'))
    reopened = set(request.POST.getlist('reopen'))
    picked |= reopened            # '다시 열기'는 그 해결 지적을 이번 재작성에 넣겠다는 뜻이에요
    title_pick = request.POST.get('title_pick', '').strip()
    if request.POST.get('scope') == 'title':
        # 제목만 바꾸는 요청 — 기본 체크된 지적이 함께 가면 작성자는 본문을 고치고 검증자는 '무관한 변경'으로
        # 막았다(2026-11-30 #76: 85·84점 후보 폐기). 지적은 넘기지 않는다.
        picked, reopened = set(), set()
    with transaction.atomic():
        draft = ColumnDraft.objects.select_for_update().get(pk=draft_id)
        busy = guard(draft, '재요청')
        if busy:
            messages.info(request, '이미 재작성을 요청했어요. ' + busy)
            return redirect('office:admin')
        # 체크 목록에서 고른 지적(필수 수정·팩트체크·제안) — 화면과 같은 목록에서 id 로 고른다
        rows = selection_rows(draft)
        locked = [r for r in rows if r['id'] in picked and r.get('locked') and r['id'] not in reopened]
        if locked:
            # 근거가 확인된 '해결' 지적은 다시 보내지 않아요 — 운영자가 '다시 열기'로 명시해야 해요(2026-11-23)
            messages.error(request, '이미 해결된 지적은 다시 열기를 눌러야 재작성에 넣을 수 있어요: '
                           + ', '.join(r['id'] for r in locked))
            return redirect('office:admin')
        refs = [{k: r[k] for k in ('id', 'kind', 'label', 'text')} for r in rows if r['id'] in picked]
        title_options = [c.get('title') for c in ((draft.qa_report or {}).get('title_review') or {}).get('candidates') or []
                         if isinstance(c, dict)]
        if title_pick and title_pick not in title_options:
            messages.error(request, '제목 후보가 바뀌었어요. 화면을 새로 고친 뒤 다시 골라 주세요.')
            return redirect('office:admin')
        if title_pick:
            note = (f'제목을 「{title_pick}」로 바꿔 주세요.' + ('\n' + note if note else '')).strip()
        if not note and not refs:
            messages.error(request, '반영할 지적을 고르거나 수정 지시를 입력하세요.')
            return redirect('office:admin')
        if len(refs) > MAX_SELECTED_FEEDBACK:
            messages.error(request, f'한 번에 반영할 지적은 {MAX_SELECTED_FEEDBACK}건까지예요. 나눠서 요청해 주세요.')
            return redirect('office:admin')
        if not note:
            note = f'체크한 지적 {len(refs)}건을 빠짐없이 반영해 주세요.'
        if draft.status not in (ColumnDraft.STATUS_HOLD, ColumnDraft.STATUS_REJECTED):
            messages.error(request, '검수 대기 중인 칼럼만 재작성할 수 있습니다.')
            return redirect('office:admin')

        from .approval import revoke
        revoke(draft, request.user, '수정 지시')
        draft.admin_note = note
        from .audit import append, snapshot
        append('revision_requested', actor_id=request.user.pk, draft_id=draft.pk,
               payload={'note': note, 'feedback': refs, 'reopened': sorted(reopened & {r['id'] for r in refs}),
                        'before': snapshot(draft)})
        draft.status = ColumnDraft.STATUS_HOLD
        draft.decided_by, draft.decided_at = request.user, timezone.now()
        draft.save(update_fields=['admin_note', 'status', 'decided_by', 'decided_at'])
        chosen = ['--feedback', ','.join(r['id'] for r in refs)]
        if draft.series_key:      # 연재 원고는 연재 기준(골격·기준표)으로 다시 검증한다
            _spawn(request, ['auto_write_series', '--revise-draft', str(draft.id), '--note', note,
                             '--by', request.user.username] + chosen)
        else:
            _spawn(request, ['office_revise', '--draft', str(draft.id), '--note', note, '--by', request.user.username]
                   + chosen)
    messages.success(request, '재작성을 요청했어요. 연구팀이 이어서 작성하고, 끝나면 이 화면이 저절로 갱신돼요.')
    return redirect('office:admin')


@admin_required
@require_POST
def task_action(request, task_id):
    """정비 작업 카드 조작: 이슈 생성 / 승인·착수 / 반려 / 재시도"""
    t = get_object_or_404(Task, pk=task_id)
    act = request.POST.get('act', '')

    if act == 'issue':
        from office.maintenance import issue_body, step_triage
        if not t.triage:
            try:
                step_triage(t)
            except Exception as ex:  # noqa: BLE001
                messages.warning(request, f'분류 실패(이슈는 그대로 생성): {ex}')
        issue, err = github.create_issue(
            t.title, issue_body(t),
            labels=['maintenance', t.kind, t.priority])
        if issue:
            t.issue_number = issue.get('number')
            t.issue_url = issue.get('html_url', '')
            t.save(update_fields=['issue_number', 'issue_url'])
            WorkLog.objects.create(agent='coding', action='issue', text=f'GitHub 이슈 #{t.issue_number} 생성: {t.title}')
            messages.success(request, f'이슈 #{t.issue_number} 생성')
        else:
            messages.error(request, f'이슈 생성 실패: {err}')

    elif act == 'start':
        messages.error(request, '서버에서는 정비반을 실행하지 않아요. 로컬에서 처리해 주세요.')
        return redirect('office:admin')

    elif act == 'reject':
        t.status = Task.ST_REJECTED
        t.decided_by, t.decided_at = request.user, timezone.now()
        t.note = request.POST.get('note', '')[:300]
        t.save(update_fields=['status', 'decided_by', 'decided_at', 'note'])
        if t.issue_number:
            github.close_issue(t.issue_number, 'not_planned')
        messages.info(request, '반려했습니다.')

    elif act == 'done':
        t.status = Task.ST_DONE
        t.save(update_fields=['status'])
        if t.issue_number:
            github.close_issue(t.issue_number)
        messages.success(request, '완료 처리했습니다.')

    return redirect('office:admin')


@admin_required
@require_POST
def task_create(request):
    t = Task.objects.create(
        source=Task.SRC_MANUAL,
        title=request.POST.get('title', '').strip()[:300],
        body=request.POST.get('body', '').strip(),
        kind=request.POST.get('kind', Task.KIND_DEV),
    )
    if not t.title:
        t.delete()
        messages.error(request, '제목을 입력하세요.')
    else:
        messages.success(request, f'작업 #{t.id} 등록')
    return redirect('office:admin')


@admin_required
@require_POST
def run_job(request):
    """회의 소집 / 칼럼 제작을 백그라운드 프로세스로 실행 (API 호출이 수 분 걸려 요청 안에서 못 돈다)."""
    job = request.POST.get('job', '')
    if job == 'meeting':
        cmd = ['hold_meeting', '--force']
        admin_email = os.environ.get('DJANGO_ADMIN_EMAIL', '')
        if admin_email:
            cmd += ['--email', admin_email]
    elif job == 'publish' and request.POST.get('topic') in TOPIC_LABEL:
        track = request.POST.get('track', 'both')
        if track not in ('research', 'practical', 'both'):
            messages.error(request, '올바른 칼럼 유형을 골라 주세요.')
            return redirect('office:admin')
        cmd = ['office_publish', '--topic', request.POST['topic'], '--track', track]
    elif job == 'column_map':
        from .jobs import enqueue
        enqueue(['update_column_map'], by=request.user.username, dedupe=True, actor=request.user)
        messages.success(request, '칼럼 지도 갱신을 예약했습니다. 요약이 없거나 바뀐 칼럼만 다시 만들고, 몇 분 뒤 새로고침하면 반영됩니다.')
        return redirect('community:column_map')
    else:
        messages.error(request, '알 수 없는 작업입니다.')
        return redirect('office:admin')

    _spawn(request, cmd)
    messages.success(request, '작업을 예약했습니다. 다음 실행 때 작업 로그 탭에서 진행 상황을 확인할 수 있습니다.')
    return redirect('office:admin')


# ───────────────────────────── 칼럼 지도
@admin_required
def column_map(request):
    """예전 관리자 전용 주소 — 칼럼 지도는 공개 페이지(community:column_map)로 옮겼다. 요약 갱신·연구실 관리
    버튼은 그 페이지에서 관리자에게만 보인다."""
    return redirect('community:column_map')


# ───────────────────────────── 연구실 위클리(공개)
def newsletter_list(request):
    from .models import Newsletter
    issues = Newsletter.objects.filter(status=Newsletter.STATUS_PUBLISHED)
    return render(request, 'newsletter/list.html', {'issues': issues})


def newsletter_detail(request, slug):
    from .models import Newsletter
    issue = get_object_or_404(Newsletter, slug=slug, status=Newsletter.STATUS_PUBLISHED)
    newer = Newsletter.objects.filter(status=Newsletter.STATUS_PUBLISHED, issue_no__gt=issue.issue_no).order_by('issue_no').first()
    older = Newsletter.objects.filter(status=Newsletter.STATUS_PUBLISHED, issue_no__lt=issue.issue_no).order_by('-issue_no').first()
    data = issue.data or {}
    facts, copy = data.get('facts', {}), data.get('copy', {})
    cp = copy.get('picks') or {}
    picks = [{**p, **(cp.get(str(p.get('id'))) or {}), 'author': AGENTS.get(p.get('author_key'), {}).get('name', '')}
             for p in facts.get('picks') or []]
    chat = [{'name': AGENTS.get(c.get('agent'), {}).get('name', ''), 'line': c.get('line', '')}
            for c in copy.get('chat') or [] if isinstance(c, dict) and c.get('agent') in AGENTS]
    pick_ids = {p.get('id') for p in picks}
    others = [p for p in facts.get('published', []) if p.get('id') not in pick_ids]
    alts = data.get('alts') or []
    return render(request, 'newsletter/detail.html', {
        'issue': issue, 'facts': facts, 'newer': newer, 'older': older, 'picks': picks, 'chat': chat,
        'meeting_date': (facts.get('meeting') or {}).get('date', ''), 'others': others,
        'remade': sum(1 for p in others if p.get('remake')), 'other_new': sum(1 for p in others if not p.get('remake')),
        'cards': [(u, alts[i] if i < len(alts) else f'{i + 1}번째 카드') for i, u in enumerate(issue.cards)],
        'og_abs': request.build_absolute_uri(issue.og_image) if issue.og_image else '',
    })


# ───────────────────────────── 운영자 메일 버튼(재실행·재심 요청)
@admin_required
def job_request(request, token):
    """메일의 서명 링크 — GET 은 무엇을 언제 할지 보여 주고, POST 해야 예약한다(링크를 미리 여는 메일 검사기 대비)."""
    from django.core import signing

    from . import jobmail
    try:
        data = jobmail.read_token(token)
    except signing.SignatureExpired:
        return render(request, 'office/job_request.html', {'error': '링크 기한(3일)이 지났습니다. 관리 화면에서 직접 실행해 주세요.'},
                      status=410)
    except signing.BadSignature:
        return render(request, 'office/job_request.html', {'error': '올바르지 않은 링크입니다.'}, status=400)
    job, created = None, False
    if request.method == 'POST':
        job, created = jobmail.enqueue(data, actor=request.user)
    from datetime import datetime
    wanted = datetime.fromisoformat(data['r']) if data.get('r') else None
    planned = max(wanted, jobmail.earliest_run()) if wanted else jobmail.earliest_run()
    return render(request, 'office/job_request.html', {
        'data': data, 'command': ' '.join(data['a']), 'planned': planned, 'limited': jobmail.limited_until(),
        'job': job, 'created': created,
    })


@admin_required
@require_POST
def job_cancel(request, job_id):
    from .models import JobRequest
    get_object_or_404(JobRequest, pk=job_id)
    from .job_control import cancel
    cancel(job_id, request.user.pk)
    messages.info(request, '예약을 취소했습니다.')
    return redirect('office:admin')


@admin_required
@require_POST
def job_restart(request, job_id):
    from .job_control import restart
    from .models import JobRequest
    get_object_or_404(JobRequest, pk=job_id)
    try:
        new = restart(job_id, request.user.pk)
        messages.success(request, f'작업 #{new.pk}로 다시 예약했어요.')
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect('office:admin')


@admin_required
@admin_otp_required
def audit_view(request, draft_id):
    """원고 하나의 감사 기록을 타임라인으로 보여 준다(원본 JSON 은 audit_export)."""
    from .audit_timeline import build
    from .draft_state import busy_job, state_of
    draft = ColumnDraft.objects.filter(pk=draft_id).first()
    timeline = build(draft_id)
    if draft is None and not timeline['total']:
        from django.http import Http404
        raise Http404
    state = state_of(draft, busy_job(draft)) if draft else None
    return render(request, 'office/audit.html', dict(
        timeline, draft=draft, draft_id=draft_id, busy_state=state,
        topic_name=TOPIC_LABEL.get(draft.topic, '') if draft else ''))


@admin_required
@admin_otp_required
def audit_export(request, draft_id):
    from .models import AuditEvent
    from django.http import HttpResponse
    rows = list(AuditEvent.objects.filter(draft_id=draft_id).values())
    response = HttpResponse(json.dumps({'events': rows}, ensure_ascii=False, default=str), content_type='application/json')
    response['Cache-Control'] = 'no-store'
    return response

