"""개편 구조(v2, 2026-11-30) — 원고 점검기·자동 보완·같은 제공자 재작성·제목 전용 요청."""
from unittest import mock

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase

from office import autopilot as AP
from office import lint
from office.models import ColumnDraft, JobRequest

UA = {'HTTP_USER_AGENT': 'Mozilla/5.0'}
CALC = ('### 계산\n\n- 도입 지원: 30명×50만 원=월 1,500만 원입니다.\n- 신규채용: 2명×80만 원=월 160만 원입니다.\n\n'
        '누적액은 앞서 계산한 월 합계에 개월 수를 곱한 값입니다.\n')


class LintTests(SimpleTestCase):
    def test_calc_reference_needs_a_formula_before_it(self):
        self.assertEqual(lint.blocking_kinds(CALC), set())
        broken = '### 계산\n\n1.\n2.\n3.\n\n누적액은 앞서 계산한 월 합계에 개월 수를 곱한 값입니다.\n'   # #76
        self.assertEqual(lint.blocking_kinds(broken), {'calc_ref', 'empty_item'})

    def test_internal_wording_opening_and_duplicates(self):
        text = ('이 글은 제도를 정리합니다. 본문입니다.\n\n세부 내용은 제공된 근거만으로 확인되지 않습니다.\n\n'
                '같은 문장이 여기 두 번 나오는데 이것은 한국어 문장입니다.\n\n같은 문장이 여기 두 번 나오는데 이것은 한국어 문장입니다.\n')
        self.assertEqual(lint.blocking_kinds(text), {'opening', 'internal', 'duplicate'})
        code_like = 'django.db.utils.OperationalError: no such table: app\n\ndjango.db.utils.OperationalError: no such table: app\n'
        self.assertEqual(lint.blocking_kinds('서두예요.\n\n' + code_like), set())   # 오류 메시지 반복은 정상(#61)

    def test_scope_repeat_is_only_a_warning(self):
        text = '질문으로 시작해요.\n\n이 글은 A를 다룹니다.\n\n이 글은 B를 다룹니다.\n'
        self.assertEqual(lint.blocking(text), [])
        self.assertEqual(len(lint.warnings(text)), 1)


@mock.patch.dict('os.environ', {'OFFICE_PIPELINE_V2': '1', 'OFFICE_AUTOPILOT_ROUNDS': '2', 'OFFICE_MODEL_PROFILE': 'a'})
class AutopilotTests(TestCase):
    def setUp(self):
        self.draft = ColumnDraft.objects.create(
            topic='hrd', subject='제목', content='본문', status='hold',
            qa_report={'score': 72, 'verdict': 'minor', 'must_fix': [{'where': '도입', 'problem': '메타 문장'}],
                       'suggestions': ['제안 하나']},
            check_report={'verdict': 'revise', 'claims': [{'claim': '수치', 'status': 'unverifiable', 'note': '원문 없음'}]})

    def finish(self, job, status, decision=None):
        job.status, job.active_key = status, None
        job.save()
        if decision:
            ColumnDraft.objects.filter(pk=self.draft.pk).update(
                qa_report={**self.draft.qa_report, 'admin_revision': {'status': decision, 'reasons': ['점수 하락']}})
        AP.after_job(job)

    def test_start_queues_must_fix_and_fact_but_not_suggestions(self):
        job = AP.start(self.draft)
        args = job.args
        self.assertEqual((job.requested_via, args[args.index('--feedback') + 1]), ('autopilot', 'E1,F1'))
        self.assertIn(AP.MARK, args[args.index('--note') + 1])

    def test_adopted_round_continues_until_limit_then_stops(self):
        first = AP.start(self.draft)
        self.finish(first, 'completed', 'adopted')
        second = JobRequest.objects.filter(draft=self.draft, status='pending').get()
        self.finish(second, 'completed', 'adopted')
        self.assertFalse(JobRequest.objects.filter(draft=self.draft, status='pending').exists())   # 최대 2회

    def test_retained_round_stops_and_failure_retries_later(self):
        first = AP.start(self.draft)
        self.finish(first, 'failed')
        retry = JobRequest.objects.get(draft=self.draft, status='pending')
        self.assertGreater(retry.run_after, first.created_at)
        self.finish(retry, 'completed', 'retained')
        self.assertFalse(JobRequest.objects.filter(draft=self.draft, status='pending').exists())

    def test_switch_off_or_profile_b_does_nothing(self):
        for env in ({'OFFICE_PIPELINE_V2': '0'}, {'OFFICE_MODEL_PROFILE': 'b'}):
            with self.subTest(env=env), mock.patch.dict('os.environ', env):
                self.assertIsNone(AP.start(self.draft))

    def test_autopilot_rounds_do_not_count_as_operator_requests(self):
        from office.manual_edit import request_count
        from office.models import WorkLog
        WorkLog.objects.create(agent='lead', action='admin_note', text=f'운영자 수정 지시 접수: {AP.MARK} 지적 2건', draft=self.draft)
        self.assertEqual(request_count(self.draft), 0)


class TitleScopeViewTests(TestCase):
    def setUp(self):
        otp = mock.patch('common.views._admin_otp_session_ok', return_value=True)
        otp.start()
        self.addCleanup(otp.stop)
        self.client.force_login(User.objects.create_superuser('admin', '', 'x'))
        self.draft = ColumnDraft.objects.create(topic='hrd', subject='제목', content='본문', status='hold',
                                                qa_report={'score': 79, 'verdict': 'minor',
                                                           'must_fix': [{'where': '계산', 'problem': '소계 없음'}]},
                                                check_report={'verdict': 'pass'})

    def test_title_scope_drops_checked_feedback(self):
        self.client.post(f'/lab/admin/draft/{self.draft.pk}/revise/',
                         {'scope': 'title', 'note': '제목을 「새 제목」으로 바꿔 주세요.', 'feedback': ['E1']}, **UA)
        args = JobRequest.objects.get(draft=self.draft).args
        self.assertEqual(args[args.index('--feedback') + 1], '')


class CodexBlockedTests(SimpleTestCase):
    def test_block_turns_off_subscription_fallback(self):
        from common.services import claude
        with mock.patch.object(claude.subscriptions, 'enabled', return_value=True), \
                mock.patch.object(claude.subscriptions, 'ask', return_value='ok') as ask:
            with claude.codex_blocked():
                claude.ask('질문')
            claude.ask('질문')
        self.assertEqual([c.kwargs['allow_fallback'] for c in ask.call_args_list], [False, True])


class PublicLabPageTests(TestCase):
    """공개 연구실 — 개편 구조면 새 화면, 스위치를 끄면 이전 화면 그대로(2026-11-30)."""
    def test_switch_picks_page(self):
        with mock.patch.dict('os.environ', {'OFFICE_PIPELINE_V2': '1'}),                 mock.patch('django.contrib.staticfiles.finders.find', return_value=None):
            html = self.client.get('/lab/', **UA).content.decode()
        self.assertIn('id="lab-flow"', html)
        self.assertIn('data-step="refine"', html)
        self.assertIn('data-engine="plate"', html)        # 마법사 장면 자산이 없으면 기존 입체 연구실
        with mock.patch.dict('os.environ', {'OFFICE_PIPELINE_V2': '0'}):
            old = self.client.get('/lab/', **UA).content.decode()
        self.assertIn('연구가 글이 되는 공간', old)
        self.assertNotIn('data-step="refine"', old)
        self.assertNotIn('lab-v2.css', old)

    def test_wizard_scene_turns_on_when_its_layout_exists(self):
        with mock.patch.dict('os.environ', {'OFFICE_PIPELINE_V2': '1'}),                 mock.patch('django.contrib.staticfiles.finders.find', return_value='/static/img/lab/wizard/layout.json'):
            html = self.client.get('/lab/', **UA).content.decode()
        self.assertIn('data-engine="wizard"', html)
        self.assertIn('img/lab/wizard/poster.png', html)

    def test_refine_step_folds_into_draft_when_switch_off(self):
        import tempfile, pathlib
        from django.test import override_settings
        from office import live
        with tempfile.TemporaryDirectory() as tmp, override_settings(OFFICE_LIVE_PATH=str(pathlib.Path(tmp) / 'live.json')):
            for flag, step in (('1', 'refine'), ('0', 'draft')):
                with self.subTest(flag=flag), mock.patch.dict('os.environ', {'OFFICE_PIPELINE_V2': flag}):
                    live.mark('refine', 'hrd', 'hrd')
                    self.assertEqual(live._read()['step'], step)

    def test_state_exposes_ready_columns_without_titles(self):
        from datetime import timedelta
        from django.utils import timezone
        at = timezone.now() + timedelta(hours=9)
        ColumnDraft.objects.create(topic='hrd', subject='공개 전 제목', content='본문', status='ready', publish_at=at)
        ColumnDraft.objects.create(topic='data', subject='보류 원고', content='본문', status='hold')
        body = self.client.get('/lab/state.json', **UA)
        ready = body.json()['ready']
        self.assertEqual((ready['count'], [i['topic'] for i in ready['items']]), (1, ['HRD']))
        self.assertEqual(ready['next_at'], timezone.localtime(at).isoformat())
        self.assertNotIn('공개 전 제목', body.content.decode())     # 공개 전 제목은 내보내지 않는다


class ObservatoryBoardTests(TestCase):
    """연구실 실시간 현황 '에이전트 팀' — 개편 구조면 검증 고리 배치, 스위치를 끄면 이전 4단 트리(2026-12-01)."""
    def setUp(self):
        otp = mock.patch('common.views._admin_otp_session_ok', return_value=True)
        otp.start()
        self.addCleanup(otp.stop)
        self.client.force_login(User.objects.create_superuser('admin', '', 'x'))

    def test_switch_picks_board(self):
        from django.urls import reverse
        with mock.patch.dict('os.environ', {'OFFICE_PIPELINE_V2': '1'}):
            html = self.client.get(reverse('office:observatory'), **UA).content.decode()
        self.assertIn('data-layout="v2"', html)
        for key in ('lint', 'autopilot', 'release'):
            self.assertIn(f'data-agent="{key}"', html)
        self.assertIn('lo-wiring-return', html)
        with mock.patch.dict('os.environ', {'OFFICE_PIPELINE_V2': '0'}):
            old = self.client.get(reverse('office:observatory'), **UA).content.decode()
        self.assertIn('data-layout="v1"', old)
        self.assertNotIn('data-agent="autopilot"', old)
        self.assertIn('전문 검토', old)                     # 이전 4단 트리의 단 이름 그대로
