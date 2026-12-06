"""편집회의 칼럼 후보의 원문 사전 확인(office.topic_check) — 지금 쓸 수 있는 주제만 고를 수 있다."""
from django.contrib.auth.models import User
from django.http import QueryDict
from django.test import TestCase
from django.utils import timezone

from office import topic_check as T
from office.decision_review import ReviewError, decorate, save_review
from office.models import Decision, Meeting
from office.pipeline import decision_choice

SRC = [{'title': '고용노동부 보도자료', 'url': 'https://www.moel.go.kr/news/1'}]


def agenda():
    return {'kind': 'column', 'topic': 'hrd', 'column_track': 'research', 'options': [
        {'key': 'a', 'title': 'AICC 도입 뒤 상담사 직무 변화', 'detail': 'NBER w31161 과 산안법 제41조로 정리합니다.'},
        {'key': 'b', 'title': '상담사 업무 강도 실태', 'detail': '화요일까지 실태조사 원문을 확보한 경우에만 택하는 안입니다.'},
        {'key': 'c', 'title': '원문 없는 주제', 'detail': '근거를 찾아봅니다.'}]}


class TopicCheckTests(TestCase):
    def test_conditional_phrases_from_the_12_06_meeting_are_caught(self):
        for text in ('61% 실태조사는 화요일까지 원문을 찾지 못하면 쓰지 않습니다.',
                     '해당 논문 번호를 화요일까지 특정한 경우에만 택합니다.',
                     'arXiv 논문 번호를 특정하지 못했을 때의 안입니다.'):
            self.assertTrue(T.CONDITIONAL_RE.search(text), text)
        for text in ("'42개 센터'는 고용노동부 보도자료 원문과 대조한 값만 씁니다.",
                     '모든 날짜에 추정을 붙이고, 공고가 나오면 갱신할 날짜를 표에 적습니다.'):
            self.assertFalse(T.CONDITIONAL_RE.search(text), text)

    def test_only_options_backed_by_opened_sources_stay_selectable(self):
        d = agenda()
        prompts = []

        def ask(prompt):
            prompts.append(prompt)
            return {'options': [
                {'key': 'a', 'feasible': True, 'reason': '원문 확인', 'sources': SRC + [{'title': 'x', 'url': 'javascript:alert(1)'}]},
                {'key': 'b', 'feasible': True, 'reason': '될 것 같음', 'sources': SRC},          # 조건부 문구는 통과해도 잠근다
                {'key': 'c', 'feasible': False, 'reason': '원문 없음', 'replacement': {
                    'title': 'AI 상담 도입 고객응대근로자 보호 의무', 'detail': '산안법 제41조 원문으로 씁니다.',
                    'keywords': ['감정노동'], 'reason': '법령 원문', 'sources': SRC}}]}

        r = T.check_agenda(d, ask, recent=['지난 칼럼'], now=timezone.make_aware(timezone.datetime(2026, 12, 6, 20)))
        self.assertIn('12/07(월) 13:00 집필 시작', prompts[0])          # 화요일 공개분은 월요일 13시가 마감
        self.assertEqual((r['checked'], r['replaced']), (2, 1))
        a, rep, b = d['options']
        self.assertEqual([o['key'] for o in d['options']], ['a', 'b', 'c'])
        self.assertTrue(a['checked'] and rep['checked'])
        self.assertEqual(a['sources'], SRC)                               # javascript: 주소는 버린다
        self.assertEqual((rep['proposed_by'], b['checked']), ('하경', False))
        self.assertIn('조건부', b['check_note'])

    def test_check_failure_keeps_the_agenda_but_nothing_is_selectable(self):
        d = agenda()
        T.check_agenda(d, lambda p: 1 / 0)
        self.assertEqual({o['checked'] for o in d['options']}, {False})

    def test_admin_cannot_choose_a_blocked_option_and_writer_gets_sources(self):
        owner = User.objects.create_superuser('owner', '', 'x')
        meeting = Meeting.objects.create(week_start=timezone.localdate())
        decision = Decision.objects.create(meeting=meeting, kind='column', topic='hrd', column_track='research',
                                           question='심화', options=[
            {'key': 'a', 'title': '쓸 수 있음', 'detail': '근거', 'checked': True, 'sources': SRC},
            {'key': 'b', 'title': '잠김', 'detail': '근거', 'checked': False, 'check_note': '원문 없음'}])

        def post(key):
            decorate(decision)
            q = QueryDict(mutable=True)
            q.appendlist('decision_ids', str(decision.pk))
            q[f'version_{decision.pk}'], q[f'choice_{decision.pk}'], q[f'note_{decision.pk}'] = decision.review_token, key, ''
            return save_review(meeting.pk, q, owner)

        with self.assertRaises(ReviewError) as ctx:
            post('b')
        self.assertIn('원문 확인', str(ctx.exception.errors[decision.pk]))
        post('a')
        decision.refresh_from_db()
        self.assertEqual(decision.chosen_key, 'a')
        self.assertIn('https://www.moel.go.kr/news/1', decision_choice(decision)['detail'])
