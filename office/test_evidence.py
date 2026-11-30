"""근거 묶음과 수치 잠금 — 원문 문장으로 확인한 수치만 본문에 남는다(office.evidence)."""
from django.test import SimpleTestCase

from office import evidence as E
from office import pipeline as P
from office import review_protocol as R

PACK = ('- 코칭 실무자 122,974명(2023년 대비 15% 증가) — 원문: "A record 122,974 coach practitioners worldwide '
        '(up 15% from 2023)." (https://coachingfederation.org/x)\n'
        '- 산업 수익 53.4억 달러 — 원문: "Industry revenue soared to $5.34 billion USD" (https://coachingfederation.org/x)\n'
        '- 수익 45.64억 달러 — 원문: "grew to $4.564 billion (USD)" (https://coachingfederation.org/y)\n'
        '- 실무자 10만 명 이상 — 원문: "surpasses the milestone of 100,000 practitioners" (https://coachingfederation.org/y)')


class NumberKeyTests(SimpleTestCase):
    def test_decimal_and_zero_place_values_are_not_collapsed(self):
        self.assertNotEqual(E.key('45.64'), E.key('4.564'))
        self.assertNotEqual(E.key('53.4'), E.key('5.34'))
        self.assertEqual(E.key('122,974'), '122974')
        self.assertNotEqual(E.key('10'), E.key('100,000'))

    def test_quote_must_contain_the_claimed_number(self):
        self.assertTrue(E.quote_supports('산업 수익 53.4억 달러', 'Industry revenue soared to $5.34 billion'))
        self.assertFalse(E.quote_supports('응답 10,035건', 'insights from more than 10,000 coaches'))
        self.assertFalse(E.quote_supports('매출 45.64달러', 'Revenue $4.564'))
        self.assertFalse(E.quote_supports('매출 4,564원', 'Revenue $4,564'))
        self.assertTrue(E.quote_supports('실무자 10만 명', '100,000 practitioners'))


class UnmatchedTests(SimpleTestCase):
    def test_memory_numbers_are_caught_and_sourced_ones_pass(self):
        body = ('ICF 2025년 판은 실무자를 122,974명으로 집계했고 수익은 53.4억 달러였습니다. '
                '조사는 14,591명이 응답했습니다.\n')
        self.assertEqual([n for n, _ in E.unmatched(body, PACK)], ['14,591'])

    def test_years_dates_figures_small_counts_and_derived_values_are_not_checked(self):
        body = ('2025년 9월 15일 공개된 표 1을 보면 2007, 2012, 2016년 조사에 이어 다섯 번째입니다. '
                '3개월 뒤 5점 척도로 잽니다. 불신이 신뢰보다 13%p 많고 약 2배입니다. '
                '필자 제안으로 30분을 리뷰에 씁니다.\n```python\nx = 9999\n```\n## 참고 자료\n- 2026, 1-18쪽 777\n')
        self.assertEqual(E.unmatched(body, PACK), [])

    def test_no_pack_means_no_check(self):
        self.assertEqual(E.unmatched('14,591명이 응답했습니다.', ''), [])

    def test_drop_sentences_removes_only_that_sentence_and_keeps_tables(self):
        body = ('앞 문장입니다. 조사는 14,591명이 응답했습니다. 뒤 문장입니다.\n\n'
                '| 지표 | 값 |\n|---|---|\n| 응답 | 14,591명 |\n')
        new, removed = E.drop_sentences(body, ['14,591'])
        self.assertEqual(removed, ['조사는 14,591명이 응답했습니다.'])
        self.assertIn('앞 문장입니다. 뒤 문장입니다.', new)
        self.assertIn('| 응답 | 14,591명 |', new)                  # 표는 사람이 보게 남긴다(자동 점검이 지적)


class GatherTests(SimpleTestCase):
    def test_claims_are_split_into_batches_and_unsupported_verified_is_downgraded(self):
        calls = []

        def ask_json(key, prompt, **kw):
            calls.append(prompt)
            claims = [ln.split('. ', 1)[1] for ln in prompt.split('[확인할 주장]\n')[1].split('\n\n')[0].splitlines()]
            out = []
            for c in claims:
                if '53.4' in c:
                    out.append({'claim': c, 'status': 'verified', 'value': '53.4억 달러',
                                'quote': 'Industry revenue soared to $5.34 billion', 'url': 'https://x.org/a'})
                else:      # 모델은 verified 라고 했지만 원문 문장에 값이 없다
                    out.append({'claim': c, 'status': 'verified', 'quote': 'more than 10,000 coaches',
                                'url': 'https://x.org/b'})
            return {'claims': out}

        claims = [{'claim': '산업 수익 53.4억 달러'}] + [{'claim': f'응답 {10_035 + i}건'} for i in range(5)]
        res = E.gather(claims, ask_json=ask_json)
        self.assertEqual(len(calls), 2)                              # 6개 → 4 + 2
        self.assertEqual([r['status'] for r in res], ['verified'] + ['unverifiable'] * 5)
        self.assertIn('53.4억 달러', E.pack_text(res))
        self.assertNotIn('10,035', E.pack_text(res))
        self.assertIn('https://x.org/a', res[0]['note'])            # 검증 원장은 note 의 URL 로 기록

    def test_failed_batch_becomes_unverifiable(self):
        def boom(*a, **k):
            raise RuntimeError('limit')
        res = E.gather([{'claim': 'a 1,234명'}], ask_json=boom)
        self.assertEqual(res[0]['status'], 'unverifiable')


class LockAndReviewTests(SimpleTestCase):
    def test_lock_only_removes_numbers_new_since_baseline(self):
        before = '예전부터 있던 14,591명 문장입니다.\n'
        after = before + '재작성이 들여온 10,035건 문장입니다.\n'
        new, removed = P.lock_numbers(after, PACK, baseline=before)
        self.assertEqual(removed, ['재작성이 들여온 10,035건 문장입니다.'])
        self.assertIn('14,591', new)

    def test_precheck_reports_loose_numbers_when_a_pack_exists(self):
        issues = P.precheck_draft('조사는 14,591명이 응답했습니다.', PACK)
        self.assertTrue(any('근거 묶음' in i and '14,591' in i for i in issues))

    def test_fix_instruction_with_unsourced_number_is_flagged(self):
        qa = R.normalize({'must_fix': [{'where': '표 1', 'problem': '응답 수 오류',
                                        'fix': '10,035건(89%)으로 바꾸세요', 'done_when': ''}]})
        self.assertEqual(R.flag_numbers(qa, PACK), 1)
        self.assertIn('원문 확인된 근거에 없습니다', qa['must_fix'][0]['fix'])

    def test_new_must_fix_on_unchanged_text_is_demoted_to_suggestion(self):
        prev = '표를 위에서 아래로 읽으면 간극이 보입니다. 다른 문장입니다.'
        cur = prev + ' 새 문장입니다.'
        previous = {'must_fix': [{'where': '도입부', 'problem': '장면이 없음', 'fix': '', 'done_when': ''}]}
        qa = R.normalize({'fatal': [], 'must_fix': [
            {'where': "현황 마지막 문단 '표를 위에서 아래로 읽으면 간극이 보입니다'", 'problem': '인과 비약', 'fix': 'x'},
            {'where': "'새 문장입니다'", 'problem': '근거 없음', 'fix': 'y'}]})
        demoted = R.demote_stale(qa, previous, prev, cur)
        self.assertEqual(len(demoted), 1)
        self.assertEqual([m['problem'] for m in qa['must_fix']], ['근거 없음'])   # 이번에 바뀐 곳은 남는다
        self.assertTrue(any('바뀌지 않은 곳' in s for s in qa['suggestions']))

    def test_fatal_review_keeps_all_must_fix(self):
        qa = R.normalize({'fatal': ['unverified_data'], 'must_fix': [
            {'where': "'표를 위에서 아래로 읽으면 간극이 보입니다'", 'problem': 'p', 'fix': 'f'}]})
        prev = '표를 위에서 아래로 읽으면 간극이 보입니다.'
        self.assertEqual(R.demote_stale(qa, {'must_fix': []}, prev, prev), [])

    def test_unresolved_previous_items_block_demotion(self):
        # #116: 직전 필수 수정 2건 미해결 — 다른 문구로 다시 지적된 것을 '새 지적'으로 내리면 안 된다
        prev = '전후 비교가 취약한 이유는 크게 세 가지입니다. 비교 집단의 힘은 무엇인가.'
        qa = R.normalize({'fatal': [], 'resolved': [False, True], 'must_fix': [
            {'where': "'전후 비교가 취약한 이유는 크게 세 가지입니다'", 'problem': '예고 뒤 논지가 끊김', 'fix': 'x'}]})
        self.assertEqual(R.demote_stale(qa, {'must_fix': [{'where': '현황', 'problem': '곁가지 통계'}]}, prev, prev), [])
        self.assertEqual(len(qa['must_fix']), 1)
        self.assertFalse(R.accept_after_revision({'verdict': 'minor', 'fatal': [], 'must_fix': [], 'resolved': [False, True]}))
        self.assertTrue(R.accept_after_revision({'verdict': 'minor', 'fatal': [], 'must_fix': [], 'resolved': [True, True]}))


class SeriesStatsOnlyTests(SimpleTestCase):
    def test_series_lock_ignores_versions_ports_and_status_codes(self):
        body = ('Django 5.2 와 Python 3.12 로 8000번 포트에서 띄우면 404 가 납니다. '
                '설문에서 개발자 84%가 AI 를 씁니다. 응답자는 49,009명이었습니다.\n')
        loose = [n for n, _ in E.unmatched(body, PACK, stats_only=True)]
        self.assertEqual(loose, ['84', '49,009'])                   # 통계 단위가 붙은 수치만
        self.assertNotIn('5.2', [n for n, _ in E.unmatched(body, PACK)])  # 명시적 제품 버전은 검증관이 의미를 확인한다

    def test_detached_versions_are_not_statistics(self):
        # 2026-10-31 B 파일럿: 검증관 supported 판정이 '5.2'를 못 찾아 확인 불가로 내려갔어요.
        claim = '2026년 10월 기준 최신 정식 Django는 6.1.2이며, 이 글은 5.2 문서를 기준으로 설명합니다.'
        self.assertEqual(E.significant(claim), [])
        self.assertTrue(E.quote_supports(claim, 'The latest official version is 6.1.2.'))
        for s in ('이 글은 지원 중인 LTS인 5.2 문서를 기준으로 해요.', '5.2 LTS 대상이에요.', '버전 4.2에서 바뀌었어요.',
                  '| ManyToManyField | 미지원 | 지원 | QuerySet API reference 5.2, `prefetch_related()` |',
                  'pip install "Django>=5.2,<5.3" 후 실행해요.'):
            self.assertEqual(E.significant(s), [], s)

    def test_version_context_keeps_real_statistics(self):
        self.assertEqual(E.significant('응답자의 5.2%가 버전을 올렸어요.'), ['5.2'])
        self.assertEqual(E.significant('평균 응답 시간은 45.64초예요.'), ['45.64'])
        self.assertEqual(E.significant('매출 1.2.3 같은 표기는 없지만 3.5억 달러였어요.'), ['3.5'])

    def test_fix_instruction_with_version_is_not_flagged(self):
        qa = {'must_fix': [{'where': '리드', 'problem': '버전 구분',
                            'fix': "'최신 정식 버전은 6.1.2이며, 이 글은 지원 중인 LTS인 5.2 문서를 기준으로 한다'를 넣으세요."}]}
        self.assertEqual(R.flag_numbers(qa, PACK), 0)


class DerivedArithmeticTests(SimpleTestCase):
    """2026-11-30 #76: 편집장이 요구한 계산 줄을 수치 잠금이 지워 '1.\n2.\n3.' 빈 목록이 남았다."""
    BASE = '- 기존 대상자 30명과 신규채용 2명이라면 도입 지원 월 50만 원, 신규채용 월 80만 원입니다.\n'
    PACK = '[운영자 확인] 도입 지원 월 50만 원, 20~49인 신규채용 월 80만 원. 월 합계 1,660만 원'

    def test_checked_calculation_lines_survive_lock(self):
        cand = ('1. 도입 지원: 30명×월 50만 원=월 1,500만 원\n2. 신규채용 지원: 2명×월 80만 원=월 160만 원\n'
                '3. 월 합계: 1,500만 원+160만 원=월 1,660만 원\n')
        new, dropped = P.lock_numbers(cand, self.PACK, baseline=self.BASE)
        self.assertEqual((new, dropped), (cand, []))

    def test_wrong_arithmetic_and_unverified_operand_are_still_locked(self):
        wrong = '1. 도입 지원: 30명×월 50만 원=월 1,800만 원\n'
        self.assertIn('1,800', [n for n, _ in E.unmatched(wrong, self.PACK)])
        made_up = '1. 도입 지원: 30명×월 70만 원=월 2,100만 원\n'
        self.assertIn('70', [n for n, _ in E.unmatched(made_up, self.PACK)])

    def test_dropped_numbered_item_leaves_no_bare_marker(self):
        text, removed = E.drop_sentences('1. 도입 지원은 월 999만 원입니다.\n2. 다음 항목이에요.\n', ['999'])
        self.assertEqual(text.strip(), '2. 다음 항목이에요.')
        self.assertEqual(len(removed), 1)
