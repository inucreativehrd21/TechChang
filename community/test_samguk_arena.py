"""결투장: 레이팅, 컴퓨터 수비대, 시즌 보상."""
from datetime import date, datetime, time
import json
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from . import samguk, samguk_arena as arena, samguk_campaign as campaign
from .models import SamgukArena, SamgukArenaMatch, SamgukCampaign, SamgukFort
from .test_samguk import verified

START = campaign.START


def squad(mode, team=None, **extra):
    """삼영전은 전술 하나와 대표, 대장전은 장수마다의 전술이에요. 전장은 수비할 때만 골라요."""
    return dict(dict(team=team or START, **(dict(t=[0, 1, 2]) if mode else dict(t=0, captain=None))), **extra)


def plain(x):
    """저장했다 꺼낸 기록과 견주기 위해 JSON 을 한 번 거쳐요."""
    return json.loads(json.dumps(x))


def decided(win):
    real = arena.fight
    return patch.object(arena, 'fight', side_effect=lambda *a: dict(real(*a), win=win))


class RuleTests(SimpleTestCase):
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


def at(day):
    return timezone.make_aware(datetime.combine(day, time(12)))


@override_settings(SAMGUK_WORLD_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=True, SAMGUK_ENABLED=True, GAME_CONTROLS_USE_DB=False)
class ArenaTests(TestCase):
    def setUp(self):
        self.a, self.b = verified('arenaA'), verified('arenaB')
        self.clock = patch('django.utils.timezone.now', return_value=at(date(2026, 12, 22))).start()
        self.addCleanup(patch.stopall)
        for user in (self.a, self.b):
            campaign.execute(user, {'op': 'sync'})
            self.edit(user, level=3, limits={'liaohua': 1})
            for mode in (0, 1):
                self.cmd(user, 'arenaStation', mode=mode, version=0, plan=squad(mode, map='hulao'))

    def edit(self, user, **changes):
        row = SamgukCampaign.objects.get(user=user)
        row.state.update(changes)
        row.save()

    def cmd(self, user, action, **kw):
        return campaign.execute(user, dict(op='world', value=dict(action=action, **kw)))['result']

    def refuse(self, action, message='', **kw):
        with self.assertRaisesRegex(samguk.GameError, message):
            self.cmd(self.a, action, **kw)

    def order(self, mode, nonce='arena-attack-0001', **kw):
        return dict(dict(mode=mode, target=SamgukFort.objects.get(campaign__user=self.b).pk, version=1, nonce=nonce,
                         plan=squad(mode, START[::-1])), **kw)

    def attack(self, mode, *a, **kw):
        return self.cmd(self.a, 'arenaAttack', **self.order(mode, *a, **kw))

    def ladder(self, user, mode):
        return SamgukArena.objects.get(fort__campaign__user=user, mode=mode)

    def test_duel_ladder_moves_ratings_both_ways(self):
        for mode in (0, 1):
            with self.subTest(mode=mode):
                view = self.cmd(self.a, 'arena')
                self.assertEqual(view['season']['key'], 'pre')
                rivals = view['modes'][mode]['rivals']
                self.assertEqual((len(rivals), sum(r['id'] > 0 for r in rivals)), (5, 1))
                self.assertEqual((rivals[0]['gain'], rivals[0]['risk']), (16, -16))
                # 도전하기 전에는 장수와 성급, 전장만 보여요. 전술과 돌파는 싸워 봐야 알아요.
                self.assertEqual(set(rivals[0]), {'id', 'version', 'name', 'rating', 'wins', 'losses', 'team', 'stars', 'map', 'done', 'gain', 'risk'})
                result = self.attack(mode)
                battle = result['battle']
                self.assertEqual((battle['kind'], battle['rec']['map'], len(battle['left'])), (('melee', 'relay')[mode], 'hulao', 6))
                change = 16 if battle['win'] else -16
                self.assertEqual((self.ladder(self.a, mode).rating, self.ladder(self.b, mode).rating), (1000+change, 1000-change))
                self.assertEqual(result['modes'][mode]['left'], arena.DAILY-1)
                # 같은 요청을 다시 보내면 기록을 그대로 돌려주고 두 번 반영하지 않아요.
                again = self.attack(mode)
                self.assertEqual(plain(again['battle']), plain(battle))
                self.assertEqual(again['modes'][mode]['left'], arena.DAILY-1)
                self.refuse('arenaAttack', '하루 한 번', **self.order(mode, 'arena-attack-0002'))
                watched = self.cmd(self.b, 'arenaWatch', id=result['modes'][mode]['log'][0]['id'])['battle']
                self.assertEqual((watched['defending'], watched['delta']), (True, -change))
        self.assertEqual(SamgukArenaMatch.objects.count(), 2)
        stranger = verified('arenaC')
        campaign.execute(stranger, {'op': 'sync'})
        with self.assertRaises(samguk.GameError):
            self.cmd(stranger, 'arenaWatch', id=SamgukArenaMatch.objects.first().pk)

    def cpu(self, mode, bot, nonce='computer-attack-01'):
        return dict(mode=mode, target=bot['id'], version=bot['version'], nonce=nonce, plan=squad(mode))

    def test_cpu_pool_and_history_in_both_modes(self):
        SamgukArena.objects.filter(fort__campaign__user=self.b).update(defense=None)
        for mode in (0, 1):
            board = self.cmd(self.a, 'arena')['modes'][mode]
            self.assertEqual(len(board['top']), 1)
            self.assertEqual(len({r['id'] for r in board['rivals']}), 5)
            self.assertTrue(all(r['name'].startswith('[컴퓨터]') for r in board['rivals']))
            bot = board['rivals'][0]
            result = self.cmd(self.a, 'arenaAttack', **self.cpu(mode, bot))
            updated = result['modes'][mode]
            self.assertEqual((updated['left'], updated['log'][0]['name'], updated['log'][0]['kept']), (4, bot['name'], True))
            self.assertEqual([r['id'] for r in updated['rivals'] if r['done']], [bot['id']])
            self.assertEqual(plain(self.cmd(self.a, 'arenaAttack', **self.cpu(mode, bot))['battle']), plain(result['battle']))
            self.assertEqual(self.cmd(self.a, 'arenaWatch', id=updated['log'][0]['id'])['battle']['cpuName'], bot['name'])
            self.refuse('arenaAttack', '하루 한 번', **self.cpu(mode, bot, 'computer-attack-02'))
            for i, other in enumerate(board['rivals'][1:]):
                result = self.cmd(self.a, 'arenaAttack', **self.cpu(mode, other, f'computer-next-{i}'))
            self.assertEqual(result['modes'][mode]['left'], 0)
        for old in SamgukArenaMatch.objects.all():                  # 오래된 전투는 다시 볼 수 없고, 화면도 단추를 숨겨요
            old.battle.pop('replay')
            old.save()
        row = self.cmd(self.a, 'arena')['modes'][0]['log'][0]
        self.assertFalse(row['kept'])
        self.refuse('arenaWatch', '다시 볼 수 없어요', id=row['id'])
        self.assertEqual(SamgukArena.objects.count(), 4)
        self.assertEqual(SamgukArenaMatch.objects.filter(defender=None).count(), 10)
        self.assertEqual(SamgukCampaign.objects.get(user=self.a).state['daily']['arena'], 10)
        self.clock.return_value = at(date(2026, 12, 23))
        self.refuse('arenaAttack', '도전 상대가 바뀌었어요', **self.cpu(1, bot, 'computer-stale-day'))
        self.assertEqual(self.cmd(self.a, 'arena')['modes'][1]['left'], 5)

    def test_cpu_cap_and_invalid_targets(self):
        SamgukArena.objects.filter(fort__campaign__user=self.a).update(rating=1099)
        bot = next(r for r in self.cmd(self.a, 'arena')['modes'][1]['rivals'] if r['id'] < 0)
        self.assertEqual(bot['gain'], 1)
        self.refuse('arenaAttack', **self.cpu(1, dict(bot, id=-999)))
        with decided(True):
            board = self.cmd(self.a, 'arenaAttack', **self.cpu(1, bot))['modes'][1]
        self.assertEqual(board['rating'], 1100)
        self.assertEqual([r['id'] > 0 for r in board['rivals']], [True])
        self.refuse('arenaAttack', **self.cpu(1, bot, 'computer-over-cap'))

    def test_guards(self):
        self.attack(0)
        self.assertEqual(self.ladder(self.a, 1).rating, 1000)   # 두 방식의 점수는 따로예요
        self.refuse('arenaAttack', '수비대가 바뀌었어요', **self.order(1, 'arena-attack-0003', version=0))
        for mode, bad in ((1, dict(team=['liaohua', 'liaohua', 'zhoucang'])), (1, dict(team=['guanyu', 'zhangfei', 'zhaoyun'])), (1, dict(t=0)),
                          (1, dict(captain=None)), (0, dict(t=[0, 1, 2])), (0, dict(captain='guanyu')), (0, dict(map='mars')), (0, dict(types=[0]*3)),
                          (0, dict(grow=[[5, 10, 10, None]]*3))):
            with self.subTest(mode=mode, **bad):
                self.refuse('arenaStation', mode=mode, version=1, plan=squad(mode, **dict(dict(map='hulao'), **bad)))
        self.refuse('arenaStation', mode=2, version=0, plan=squad(0, map='hulao'))
        SamgukArena.objects.filter(fort__campaign__user=self.a, mode=1).update(defense=None)
        self.refuse('arenaAttack', '수비대를 먼저', **self.order(1, 'arena-attack-0004'))

    def test_defence_follows_growth(self):
        self.edit(self.b, stars={'liaohua': 5}, limits={'liaohua': 10})
        campaign.execute(self.b, {'op': 'sync'})
        for mode in (0, 1):
            self.assertEqual(self.ladder(self.b, mode).defense['grow'][0], [5, 10, 10, None])

    def fill(self, day, count):
        me, rival = (self.ladder(user, 1) for user in (self.a, self.b))
        SamgukArenaMatch.objects.bulk_create(
            SamgukArenaMatch(attacker=me, defender=rival, day=day, created=at(day), nonce=f'old-{day:%m%d}-{n:04d}',
                             win=True, delta=1, battle={}) for n in range(count))

    def test_new_season_resets_ratings_and_pays_once_at_fifty(self):
        SamgukArena.objects.update(rating=1200, wins=7)
        self.fill(date(2026, 12, 20), 60)                       # 프리시즌 판수는 보상에 세지 않아요
        self.clock.return_value = at(date(2027, 1, 10))
        view = self.cmd(self.a, 'arena')
        self.assertEqual((view['season']['key'], view['season']['games']), ('2027-01', 0))
        self.assertEqual((view['modes'][1]['rating'], view['modes'][1]['rivals'][0]['rating']), (1000, 1000))
        self.assertTrue(view['modes'][1]['defense'])            # 수비대는 새 시즌에도 그대로예요
        self.fill(date(2027, 1, 2), 48)
        before = SamgukCampaign.objects.get(user=self.a).state
        bot = next(r for r in view['modes'][0]['rivals'] if r['id'] < 0)
        self.assertNotIn('prize', self.cmd(self.a, 'arenaAttack', **self.cpu(0, bot))['battle'])
        result = self.attack(1)                                 # 두 방식을 더해 쉰 판째
        self.assertEqual(result['battle']['prize'], dict(heroes=1, scrolls=10, season='2027-01'))
        self.assertEqual((result['season']['games'], result['season']['paid']), (50, True))
        after = SamgukCampaign.objects.get(user=self.a)
        self.assertEqual((after.state['heroes'], after.state['scrolls']), (before['heroes']+1, before['scrolls']+10))
        self.assertEqual(after.entries.latest('revision').result['prize']['season'], '2027-01')
        self.assertNotIn('prize', self.attack(1)['battle'])
        self.assertNotIn('prize', self.attack(0, 'arena-attack-0005')['battle'])
        self.assertEqual(SamgukCampaign.objects.get(user=self.a).state['heroes'], after.state['heroes'])
