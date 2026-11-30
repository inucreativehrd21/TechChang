import json
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase

from office import pipeline as P
from office.models import ColumnDraft, StageRun
from office.model_router import use_profile
from office import review_protocol as R

REFS = '\n\n## 참고 자료\n- 고용노동부, 2024\n- OECD, 2023\n- Gallup, 2024\n\n*테크창 연구팀*'


def column(pct: int) -> str:
    return ('리드 문단입니다.\n\n## 왜 지금인가\n' + '배경 설명입니다. ' * 80
            + f'\n\n## 숫자로 보는 현황\n응답자의 {pct}%가 동의했습니다. 기업 120곳을 봤습니다. 3배 차이입니다.'
            + '\n\n## 현장의 변화\n' + '사례 설명입니다. ' * 60
            + '\n\n## 시사점\n- 첫째입니다.\n\n## 맺음말\n정리합니다.' + REFS)


def qa(verdict, score):
    return {'verdict': verdict, 'score': score, 'length': 2500, 'fatal': [], 'issues': ['근거 보강'],
            'notes': '', 'scores': {}}


# 제작 안 패치 보완(이전 방식) — 개편 구조를 끄면 이 경로가 그대로 돈다(안전장치, 2026-11-30)
@mock.patch.dict('os.environ', {'OFFICE_PIPELINE_V2': '0'})
class PublishFlowTests(TestCase):
    """제작 명령의 재작성·재검증·단계 기록 (모델 호출은 가짜)."""

    def run_publish(self, *, editor_raw, reviews, checks=None):
        checks = list(checks or [{'verdict': 'pass', 'claims': []}] * 3)
        check_calls = []

        def fake_check(subject, content, recent, verified=""):
            check_calls.append(content)
            return checks.pop(0) if checks else {'verdict': 'pass', 'claims': []}

        patches = [
            mock.patch.object(P, 'step_brief', return_value={'angle': '각도'}),
            mock.patch.object(P, 'step_blueprint', return_value=({}, {})),
            mock.patch.object(P, 'step_draft', return_value=('제목', column(30))),
            mock.patch.object(P, 'precheck_draft', return_value=[]),
            mock.patch.object(P, 'step_check', side_effect=fake_check),
            mock.patch.object(P, 'step_critique', return_value={'verdict': 'recommend', 'issues': [], 'reason': ''}),
            mock.patch.object(P, 'step_review', side_effect=list(reviews)),
            mock.patch('office.management.commands.office_publish.ask_agent', return_value=editor_raw),
            # 패치 수정은 '원고와 불일치'로 실패시켜 전체 재작성 경로를 검증한다
            mock.patch('office.management.commands.office_publish.patch_revise',
                       side_effect=lambda w, sub, c, *a, **k: (sub, c, False, '불일치')),
            mock.patch('office.management.commands.office_publish.call_command'),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        call_command('office_publish', topic='data', no_chart=True, no_publish=True, stdout=StringIO())
        return ColumnDraft.objects.latest('id'), check_calls

    def test_truncated_editor_rewrite_keeps_previous_text(self):
        truncated = 'TITLE: 새 제목\n---\n잘린 원고입니다 그리고 끝맺지 않'
        draft, checks = self.run_publish(editor_raw=truncated, reviews=[qa('minor', 70)])
        self.assertIn('응답자의 30%', draft.content)
        self.assertEqual(draft.revisions, 0)
        failed = StageRun.objects.get(draft=draft, stage='editor_revise')
        self.assertEqual(failed.status, 'failed')
        self.assertEqual(len(checks), 1)      # 재검증하지 않음

    def test_low_budget_defers_optional_revision_with_reviewed_body(self):
        with mock.patch('office.run_context.RunContext.can_start_revision', return_value=False):
            draft, checks = self.run_publish(editor_raw='쓰면 안 되는 수정본', reviews=[qa('minor', 70)])
        self.assertEqual(draft.status, ColumnDraft.STATUS_HOLD)
        self.assertEqual(draft.content, column(30))
        self.assertEqual(draft.qa_report['score'], 70)
        self.assertEqual(draft.revisions, 0)
        self.assertEqual(len(checks), 1)
        self.assertTrue(StageRun.objects.filter(draft=draft, stage='revision_deferred').exists())
        self.assertTrue(StageRun.objects.filter(draft=draft, stage='final').exists())

    def test_budget_failure_after_first_review_keeps_matching_reviewed_version(self):
        from office.run_context import RunBudgetExceeded
        rewritten = 'TITLE: 제목\n---\n' + column(45)
        with self.assertRaises(RunBudgetExceeded):
            self.run_publish(editor_raw=rewritten, reviews=[qa('minor', 70), RunBudgetExceeded('호출 상한')])
        draft = ColumnDraft.objects.latest('id')
        self.assertEqual(draft.status, ColumnDraft.STATUS_HOLD)
        self.assertEqual(draft.content, column(30))
        self.assertEqual(draft.qa_report['score'], 70)
        self.assertEqual(draft.revisions, 0)
        self.assertFalse(StageRun.objects.filter(draft=draft, stage='final').exists())

    def test_budget_failure_before_first_review_still_leaves_body_for_revision(self):
        from office.run_context import RunBudgetExceeded
        with self.assertRaises(RunBudgetExceeded):
            self.run_publish(editor_raw='', reviews=[RunBudgetExceeded('호출 상한')])
        draft = ColumnDraft.objects.latest('id')
        self.assertEqual(draft.content, column(30))
        self.assertEqual(draft.qa_report, {})
        self.assertEqual(draft.status, ColumnDraft.STATUS_HOLD)

    def test_changed_figures_trigger_a_recheck(self):
        rewritten = 'TITLE: 제목\n---\n' + column(45)
        draft, checks = self.run_publish(editor_raw=rewritten, reviews=[qa('minor', 70), qa('accept', 85)])
        self.assertIn('응답자의 45%', draft.content)
        self.assertEqual(len(checks), 2)       # 최초 + 재작성 후 재검증
        stages = list(StageRun.objects.filter(draft=draft).values_list('stage', flat=True))
        for s in ('brief', 'draft', 'precheck', 'check', 'critique', 'review', 'editor_revise', 'reverify', 'final'):
            self.assertIn(s, stages)
        self.assertEqual(draft.status, ColumnDraft.STATUS_HOLD)   # --no-publish

    def test_nonnumeric_edit_is_rechecked(self):
        rewritten = 'TITLE: 제목\n---\n' + column(30).replace('리드 문단입니다.', '고친 리드입니다.')
        draft, checks = self.run_publish(editor_raw=rewritten, reviews=[qa('minor', 70), qa('accept', 85)])
        self.assertEqual(len(checks), 2)
        self.assertTrue(StageRun.objects.filter(draft=draft, stage='reverify').exists())

    def test_numeric_lock_after_reverification_gets_a_fresh_check(self):
        rewritten = 'TITLE: 제목\n---\n' + column(45)
        pruned = column(45).replace('리드 문단입니다.', '수치 잠금 뒤 원고입니다.')
        with mock.patch.object(P, 'lock_numbers', side_effect=[(column(30), []), (pruned, ['삭제된 수치 문장'])]):
            draft, checks = self.run_publish(editor_raw=rewritten, reviews=[qa('minor', 70), qa('accept', 85)])
        self.assertEqual(len(checks), 3)
        self.assertEqual(checks[-1], draft.content)

    def test_last_review_with_must_fix_left_is_not_accepted(self):
        rewritten = 'TITLE: 제목\n---\n' + column(30).replace('리드 문단입니다.', '고친 리드입니다.')
        left ={**qa('minor', 70), 'must_fix': [{'where': '서두', 'problem': '조건 개수 불일치', 'fix': '다섯 개로'}]}
        draft, _ = self.run_publish(editor_raw=rewritten, reviews=[qa('minor', 68), left])
        final = StageRun.objects.get(draft=draft, stage='final').output
        self.assertEqual(final['verdict'], 'minor')                      # 통과로 바꾸지 않는다
        self.assertFalse(draft.qa_report.get('accepted_after_revision'))
        self.assertTrue(draft.logs.filter(action='hold', text__contains='운영자 검수 대기').exists())

    def test_last_review_with_only_suggestions_is_accepted(self):
        rewritten = 'TITLE: 제목\n---\n' + column(30).replace('리드 문단입니다.', '고친 리드입니다.')
        clean ={**qa('minor', 74), 'must_fix': [], 'suggestions': ['사례 하나 더']}
        draft, _ = self.run_publish(editor_raw=rewritten, reviews=[qa('minor', 68), clean])
        self.assertEqual(StageRun.objects.get(draft=draft, stage='final').output['verdict'], 'accept')
        self.assertTrue(draft.qa_report.get('accepted_after_revision'))


class ConcurrentSpoolTests(TestCase):
    def setUp(self):
        self.spool = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.spool, True)

    def test_two_concurrent_requests_get_their_own_replies(self):
        from office import services as S

        stop = threading.Event()

        def answerer():
            answered = set()
            while not stop.is_set():
                for n in os.listdir(self.spool):
                    if n.startswith('req.') and n.endswith('.json'):
                        meta = json.loads(Path(self.spool, n).read_text(encoding='utf-8'))
                        if meta['seq'] in answered:
                            continue
                        answered.add(meta['seq'])
                        Path(self.spool, f"reply.{meta['seq']}.md").write_text(f"{meta['agent']} 답", encoding='utf-8')
                time.sleep(0.02)

        results = {}
        with mock.patch.dict(os.environ, {S.SPOOL_ENV: self.spool}), \
                mock.patch.object(S, 'ask', side_effect=AssertionError('API 호출됨')):
            t = threading.Thread(target=answerer)
            t.start()
            workers = [threading.Thread(target=lambda k=k: results.__setitem__(k, S.ask_agent(k, f'{k} 지시')))
                       for k in ('checker', 'critic')]
            for w in workers:
                w.start()
            for w in workers:
                w.join(timeout=20)
            stop.set()
            t.join()
        self.assertEqual(results, {'checker': 'checker 답', 'critic': 'critic 답'})
        done = sorted(n for n in os.listdir(self.spool) if n.endswith('.prompt.md'))
        self.assertEqual(done, ['done.1.prompt.md', 'done.2.prompt.md'])
        self.assertFalse(os.path.exists(os.path.join(self.spool, 'pending.md')))


class AcceptAfterRevisionTests(TestCase):
    """마지막 자동 재심의 '수정 요청'은 남은 것이 제안뿐일 때만 통과 — 필수 수정이 남은 70점 글이 발행됐던 일(#115)."""

    def test_only_suggestions_left_is_accepted(self):
        from office import review_protocol as R
        self.assertTrue(R.accept_after_revision({'verdict': 'minor', 'fatal': [], 'must_fix': [],
                                                 'suggestions': ['사례 하나 더']}))

    def test_remaining_must_fix_or_fatal_goes_to_operator(self):
        from office import review_protocol as R
        left = [{'where': '서두', 'problem': '조건 개수 불일치', 'fix': '다섯 개로', 'done_when': ''}]
        self.assertFalse(R.accept_after_revision({'verdict': 'minor', 'fatal': [], 'must_fix': left}))
        self.assertFalse(R.accept_after_revision({'verdict': 'minor', 'fatal': ['unverified_data'], 'must_fix': []}))
        self.assertFalse(R.accept_after_revision({'verdict': 'major', 'fatal': [], 'must_fix': []}))

    def test_a_profile_needs_current_factual_pass_even_with_high_editor_score(self):
        body = column(30)
        base = {'verdict': 'accept', 'score': 100, 'fatal': [], 'must_fix': []}
        check = {'verdict': 'revise', 'verification_hash': P.verification_hash(body), 'subject': '제목'}
        with use_profile('a'):
            from copy import deepcopy
            qa_bad = deepcopy(base)
            R.require_check(qa_bad, check, body, '제목')
            self.assertFalse(R.publishable(R.finalize(qa_bad)))
            qa_stale = deepcopy(base)
            R.require_check(qa_stale, {**check, 'verdict': 'pass'}, body, '바뀐 제목')
            self.assertFalse(R.publishable(R.finalize(qa_stale)))
            qa_good = deepcopy(base)
            R.require_check(qa_good, {**check, 'verdict': 'pass'}, body, '제목')
            self.assertTrue(R.publishable(R.finalize(qa_good)))
            self.assertEqual(qa_good['review_contract_version'], 1)
