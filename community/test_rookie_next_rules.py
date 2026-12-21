"""4시즌 개편(rookie_clock.next_rules) — 학년 3일·체류 7일·사흘 넘게 쉬면 동결·휴식 보너스."""
import random
from datetime import date, timedelta

from django.test import TestCase, override_settings

from community import rookie as R
from community import rookie_career as C
from community.test_rookie_career import Lucky, kid, played_until, set_stats

ON = dict(ROOKIE_NEXT_RULES='true', ROOKIE_NEXT_FROM_SEASON='1')


@override_settings(**ON)
class NextRulesTests(TestCase):
    def test_grade_every_three_days(self):
        p = kid()
        self.assertEqual((C.grade_days('ms'), C.grade_days('univ')), (3, 7))
        played_until(p.grade_since + timedelta(days=3))
        C.progress(p, p.grade_since + timedelta(days=3), rng=Lucky())
        p.refresh_from_db()
        self.assertEqual((p.league, p.grade, p.age), ('ms', 1, 13))

    def test_absence_freezes_time_and_banks_rest(self):
        p = kid()
        set_stats(p, 40)
        start = p.last_active
        played_until(start + timedelta(days=20))
        R.settle(p, start + timedelta(days=20))
        p.refresh_from_db()
        self.assertEqual((p.league, p.grade), ('ms', 1))            # 살아 있던 사흘 몫의 학년만
        self.assertEqual(p.career['rested'], C.REST_MAX)
        self.assertAlmostEqual(p.ovr, 25 + 15 * (1 - R.BASE_DECAY) ** 4, places=1)   # 입단일+사흘만 감쇠, 멈춘 날은 없음
        cond = R.condition(p, start + timedelta(days=20))
        self.assertEqual((cond['state'], cond['rate']), ('rest', 0.0))
        # 다시 와도 이미 멈춘 날을 두 번 세지 않는다
        before = p.grade_since
        R.settle(p, start + timedelta(days=20))
        p.refresh_from_db()
        self.assertEqual(p.grade_since, before)

    def test_rest_bonus_is_spent_by_training(self):
        p = kid()
        p.tp, p.career = 100, dict(p.career, rested=2)
        p.save()
        R.train(p.user, p.focus or R.stat_keys(p.role)[0], times=3, rng=random.Random(3))
        p.refresh_from_db()
        self.assertEqual(p.career['rested'], 0)
        self.assertTrue(p.logs.filter(kind='train', text__contains='휴식 보너스 2회').exists())

    def test_short_promotion_stay(self):
        p = kid('승격')
        p.league, p.grade, p.grade_since, p.age = 'kbo2', 0, None, 20
        p.league_since = date.today() - timedelta(days=3)
        p.save()
        self.assertEqual(C.promotion_gate(p)['stay_need'], C.NEXT_MIN_STAY)
        p.career = dict(p.career, draft_univ={'round': 3})
        self.assertEqual(C.promotion_gate(p)['stay_need'], C.NEXT_MIN_STAY_COLLEGE)

    def test_students_train_faster_to_keep_the_age_curve(self):
        p = kid()
        on = C.age_mult(p)
        with self.settings(ROOKIE_NEXT_RULES='false'):
            self.assertLess(C.age_mult(p), on)


class SwitchBoundaryTests(TestCase):
    def test_off_or_before_start_keeps_old_rules(self):
        self.assertEqual(C.grade_days('ms'), C.GRADE_DAYS)
        with self.settings(ROOKIE_NEXT_RULES='true', ROOKIE_NEXT_FROM_SEASON='99'):
            self.assertEqual(C.grade_days('ms'), C.GRADE_DAYS)

    @override_settings(ROOKIE_NEXT_RULES='true', ROOKIE_NEXT_FROM_SEASON='4')
    def test_grade_started_before_switch_turns_no_earlier_than_opening(self):
        p = kid()
        p.grade_since = date(2027, 1, 12)
        self.assertEqual(C._turn_day(p, date(2027, 1, 18)), date(2027, 1, 17))
        self.assertEqual(C._turn_day(p, date(2027, 1, 16)), date(2027, 1, 19))   # 개편 전날까지는 7일


@override_settings(**ON)
class CheerTests(TestCase):
    def setUp(self):
        from community import rookie_cheer as Cheer
        self.Cheer = Cheer
        self.a, self.b = kid('응원단'), kid('주인공')

    def test_send_rewards_both_but_only_sender_is_active(self):
        tp_a, tp_b = self.a.tp, self.b.tp
        r = self.Cheer.send(self.a.user, self.b.pk, 3)
        self.a.refresh_from_db(); self.b.refresh_from_db()
        self.assertEqual((r['tp'], r['left'], self.a.tp - tp_a, self.b.tp - tp_b), (5, 2, 5, 2))
        self.assertTrue(self.a.logs.filter(kind='earn', source='cheer').exists())
        self.assertFalse(self.b.logs.filter(kind='earn', source='cheer').exists())     # 받은 쪽은 활동이 아니다
        self.assertIn('같이 1군에서 만나요', self.b.logs.get(kind='cheer').text)
        self.assertEqual(R.dashboard(self.b)['cheers']['items'][0]['name'], '응원단')

    def test_limits(self):
        with self.assertRaises(R.GameError):
            self.Cheer.send(self.a.user, self.a.pk, 0)                 # 내 선수
        with self.assertRaises(R.GameError):
            self.Cheer.send(self.a.user, self.b.pk, 9)                 # 없는 문구
        self.Cheer.send(self.a.user, self.b.pk, 0)
        with self.assertRaises(R.GameError):
            self.Cheer.send(self.a.user, self.b.pk, 1)                 # 같은 선수 하루 한 번
        for name in ('둘', '셋'):
            self.Cheer.send(self.a.user, kid(name).pk, 0)
        with self.assertRaises(R.GameError):
            self.Cheer.send(self.a.user, kid('넷').pk, 0)              # 하루 세 명
        with self.settings(ROOKIE_NEXT_RULES='false'), self.assertRaises(R.GameError):
            self.Cheer.send(self.b.user, self.a.pk, 0)

    def test_page_and_withdrawal(self):
        from common.services.account import withdraw
        from community.models import RookieCheer
        self.client.force_login(self.a.user)
        page = self.client.get(f'/rookie/p/{self.b.pk}/')
        self.assertContains(page, '응원 보내기')
        self.assertNotContains(self.client.get(f'/rookie/p/{self.a.pk}/'), 'rk-cheer-form')
        self.client.post(f'/rookie/p/{self.b.pk}/cheer/', {'phrase': '1'})
        self.assertEqual(RookieCheer.objects.count(), 1)
        withdraw(self.a.user)
        self.assertEqual(RookieCheer.objects.count(), 0)


class ScheduledSwitchTests(TestCase):
    """운영은 스위치를 미리 켜 두고 4시즌 개막일 0시에 저절로 바뀐다(2026-12-21 사용자 요청)."""
    @override_settings(ROOKIE_NEXT_RULES='true', ROOKIE_NEXT_FROM_SEASON='4')
    def test_switch_flips_at_season_four_opening(self):
        from community import rookie_clock as Clock
        from community import rookie_league as L
        self.assertEqual((Clock.next_from(), L.season_no(date(2027, 1, 17)), L.season_no(date(2027, 1, 16))),
                         (date(2027, 1, 17), 4, 3))
        self.assertFalse(Clock.next_rules(date(2027, 1, 16)))
        self.assertTrue(Clock.next_rules(date(2027, 1, 17)))
        self.assertEqual((C.grade_days('ms', date(2027, 1, 16)), C.grade_days('ms', date(2027, 1, 17))), (7, 3))
        p = kid()
        p.last_active, p.settled_through = date(2027, 1, 10), date(2027, 1, 9)
        p.grade_since = date(2027, 1, 10)
        set_stats(p, 40)
        R._decay(p, date(2027, 1, 17))            # 1/10~1/16 은 옛 규칙 — 멈추지 않고 쉰 날 감쇠
        self.assertNotIn('rested', p.career)
        self.assertEqual(p.grade_since, date(2027, 1, 10))
        R._decay(p, date(2027, 1, 20))            # 1/17 부터 동결
        self.assertEqual(p.career['rested'], 9)
        self.assertEqual(p.grade_since, date(2027, 1, 13))
