from datetime import date, datetime, time
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from . import samguk, samguk_arena as arena, samguk_campaign as campaign
from .models import SamgukArena, SamgukArenaMatch, SamgukCampaign, SamgukFort
from .test_samguk import verified
from .test_samguk_world import plan


class RuleTests(TestCase):
    def test_upsets_pay_more_and_sum_to_zero(self):
        self.assertEqual(arena.delta(1000, 1000, True), 16)
        self.assertEqual(arena.delta(1000, 1000, False), -16)
        self.assertGreater(arena.delta(1000, 1200, True), arena.delta(1000, 800, True))
        self.assertLess(arena.delta(1200, 1000, False), arena.delta(1000, 1200, False))
        self.assertEqual(arena.delta(2000, 800, True), 1)

    def test_monthly_seasons_start_on_new_year(self):
        self.assertEqual(arena.season(date(2026, 12, 31)), 'pre')
        self.assertEqual(arena.season(date(2027, 1, 1)), '2027-01')
        self.assertEqual(arena.season_days(date(2027, 12, 15)), (date(2027, 12, 1), date(2028, 1, 1)))
        self.assertEqual(arena.season_days(date(2026, 12, 30))[1], date(2027, 1, 1))

    def test_breakthrough_raises_war_and_health(self):
        g, hp, level = arena.fighter('liaohua', dict(ranks={'liaohua': 2}))
        self.assertEqual((g['war'] - campaign.OFFICERS['liaohua']['war'], hp, level), (6, 116, 2))
        # 개전 사격이 터진 판은 대장전에서 상대 장수 체력을 먼저 깎아요.
        seed = next(n for n in range(200) if arena.duels.mounted({}, [[900]*3]*2, ('유성전', None), n)['shots'])
        args = ({}, [[900]*3]*2, ('유성전', None), seed)
        field, bout = arena.duels.mounted(*args), arena.duels.mounted(*args, bout=True)
        self.assertLess(bout['exchanges'][0]['health'][1], field['exchanges'][0]['health'][1])
        tough = arena.duels.mounted(*args, bout=True, health=(100, 140))
        self.assertGreater(tough['exchanges'][0]['health'][1], bout['exchanges'][0]['health'][1])


def at(day):
    return timezone.make_aware(datetime.combine(day, time(12)))


@override_settings(SAMGUK_WORLD_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=True,
                   SAMGUK_ENABLED=True, GAME_CONTROLS_USE_DB=False)
class ArenaTests(TestCase):
    def setUp(self):
        self.a, self.b = verified('arenaA'), verified('arenaB')
        self.clock = patch('community.samguk_campaign.timezone.now', return_value=at(date(2026, 12, 22))).start()
        self.addCleanup(patch.stopall)
        for user in (self.a, self.b):
            campaign.execute(user, {'op': 'sync'})
            row = SamgukCampaign.objects.get(user=user)
            row.state['level'] = 3
            row.state['ranks'] = {'liaohua': 1}
            row.save()
            for mode, value in ((0, plan()), (1, campaign.START.copy())):
                self.cmd(user, 'arenaStation', mode=mode, version=0, plan=value)

    def cmd(self, user, action, **kw):
        return campaign.execute(user, dict(op='world', value=dict(action=action, **kw)))['result']

    def attack(self, mode, nonce='arena-attack-0001', version=1):
        target = SamgukFort.objects.get(campaign__user=self.b)
        value = plan() if mode == 0 else list(reversed(campaign.START))
        return self.cmd(self.a, 'arenaAttack', mode=mode, target=target.pk, version=version, nonce=nonce,
                        plan=value)

    def test_duel_ladder_moves_ratings_both_ways(self):
        view = self.cmd(self.a, 'arena')
        self.assertEqual(view['season']['key'], 'pre')
        rivals = view['modes'][1]['rivals']
        self.assertEqual(len(rivals), 1)
        self.assertEqual((rivals[0]['gain'], rivals[0]['risk'], rivals[0]['ranks']['liaohua']), (16, -16, 1))
        result = self.attack(1)
        battle = result['battle']
        self.assertLessEqual(len(battle['bouts']), 3)
        self.assertIn(108, [m for b in battle['bouts'] for m in b['max']])
        rows = {r.fort.campaign.user_id: r for r in SamgukArena.objects.filter(mode=1)}
        change = 16 if battle['win'] else -16
        self.assertEqual(rows[self.a.pk].rating, 1000 + change)
        self.assertEqual(rows[self.b.pk].rating, 1000 - change)
        self.assertEqual(result['modes'][1]['left'], arena.DAILY - 1)
        # 같은 요청을 다시 보내면 기록을 그대로 돌려주고 두 번 반영하지 않아요.
        self.assertEqual(self.attack(1)['battle']['bouts'], battle['bouts'])
        self.assertEqual(SamgukArenaMatch.objects.count(), 1)
        with self.assertRaises(samguk.GameError):
            self.attack(1, nonce='arena-attack-0002')
        watched = self.cmd(self.b, 'arenaWatch', id=SamgukArenaMatch.objects.get().pk)['battle']
        self.assertTrue(watched['defending'])
        self.assertEqual(watched['delta'], -change)

    def test_battle_mode_and_guards(self):
        battle = self.attack(0)['battle']
        self.assertTrue(battle['siege'])
        self.assertEqual(battle['arena'], 0)
        self.assertEqual(SamgukArena.objects.get(mode=1, fort__campaign__user=self.a).rating, 1000)
        with self.assertRaises(samguk.GameError):
            self.attack(1, nonce='arena-attack-0003', version=0)
        with self.assertRaises(samguk.GameError):
            self.cmd(self.a, 'arenaStation', mode=1, version=1, plan=['liaohua', 'liaohua', 'zhoucang'])
        with self.assertRaises(samguk.GameError):
            self.cmd(self.a, 'arenaStation', mode=1, version=1, plan=['guanyu', 'zhangfei', 'zhaoyun'])
        SamgukArena.objects.filter(fort__campaign__user=self.a, mode=1).update(defense=None)
        with self.assertRaises(samguk.GameError):
            self.attack(1, nonce='arena-attack-0004')

    def fill(self, day, count):
        me, rival = (SamgukArena.objects.get(mode=1, fort__campaign__user=u) for u in (self.a, self.b))
        SamgukArenaMatch.objects.bulk_create(
            SamgukArenaMatch(attacker=me, defender=rival, day=day, created=at(day), nonce=f'old-{day:%m%d}-{n:04d}',
                             win=True, delta=1, battle={}) for n in range(count))

    def test_new_season_resets_ratings_and_pays_once_at_fifty(self):
        SamgukArena.objects.update(rating=1200, wins=7)
        self.fill(date(2026, 12, 20), 60)  # 프리시즌 판수는 보상에 세지 않아요.
        self.clock.return_value = at(date(2027, 1, 10))
        view = self.cmd(self.a, 'arena')
        self.assertEqual((view['season']['key'], view['season']['games']), ('2027-01', 0))
        self.assertEqual(view['modes'][1]['rating'], 1000)
        self.assertEqual(view['modes'][1]['rivals'][0]['rating'], 1000)
        self.fill(date(2027, 1, 2), 49)
        before = SamgukCampaign.objects.get(user=self.a).state
        result = self.attack(1)
        self.assertEqual(result['battle']['prize'], dict(heroes=1, scrolls=10, season='2027-01'))
        after = SamgukCampaign.objects.get(user=self.a)
        self.assertEqual(after.state['heroes'], before.get('heroes', 0) + 1)
        self.assertEqual(after.state['scrolls'], before.get('scrolls', 0) + 10)
        self.assertTrue(after.entries.filter(action='arenaPrize').exists())
        self.assertTrue(result['season']['paid'])
        self.assertNotIn('prize', self.attack(1)['battle'])
        self.assertNotIn('prize', self.attack(0, nonce='arena-attack-0005')['battle'])
        self.assertEqual(SamgukCampaign.objects.get(user=self.a).state['heroes'], after.state['heroes'])
