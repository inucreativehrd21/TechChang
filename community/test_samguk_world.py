"""천하도: 공성과 복수, 보호 규칙, 차단과 사생활. 전투의 승패는 정해 두고 뒤처리를 확인해요."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from unittest.mock import patch

from django.db import connection, connections
from django.test import TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from . import samguk, samguk_campaign as campaign, samguk_estate as estate, samguk_world as world
from .models import SamgukCampaign, SamgukFort, SamgukSiege
from .test_samguk import verified

NOON = timezone.make_aware(datetime(2026, 12, 28, 12))          # 게임일은 오전 6시에 바뀌니 한낮에서 시작해요


def plan(t=0, **extra):
    return dict(dict(team=campaign.START.copy(), types=[0, 1, 2], men=[1500]*3, t=t, captain=None), **extra)


def guard(t=0, **extra):
    """수비 편성에는 싸울 전장이 더 있어요."""
    return plan(t, **dict(dict(map='wuzhang'), **extra))


def decided(win):
    """싸움은 그대로 하고 승패만 정해 둬요."""
    real = world.fort_battle
    return patch.object(world, 'fort_battle', side_effect=lambda *a, **k: dict(real(*a, **k), win=win))


@override_settings(SAMGUK_WORLD_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=True, SAMGUK_ENABLED=True, GAME_CONTROLS_USE_DB=False)
class WorldTests(TestCase):
    def setUp(self):
        self.a, self.b, self.c = [verified('world'+i) for i in 'ABC']
        self.now = NOON
        self.time = patch('django.utils.timezone.now', return_value=self.now).start()
        patch.object(world, 'ZONE', 10**6).start()              # MySQL은 성 번호를 되돌리지 않아, 셋이 다른 구역으로 갈릴 수 있어요
        self.addCleanup(patch.stopall)
        for user in (self.a, self.b, self.c):
            self.settle(user, army=1)
            self.cmd(user, 'station', version=0, plan=guard(1))

    def settle(self, user, **changes):
        """교전할 수 있는 성을 만들어요."""
        campaign.execute(user, {'op': 'sync'})
        self.edit(user, level=3, **changes)

    def edit(self, user, **changes):
        row = SamgukCampaign.objects.get(user=user)
        row.state['estate'].update(changes.pop('estate', {}))
        row.state.update(changes)
        row.save()

    def state(self, user):
        return SamgukCampaign.objects.get(user=user).state

    def cmd(self, user, action, **kw):
        revision = SamgukCampaign.objects.get(user=user).revision
        return campaign.execute(user, dict(op='world', revision=revision, value=dict(action=action, **kw)))['result']

    def refuse(self, user, action, message='', **kw):
        with self.assertRaisesRegex(samguk.GameError, message):
            self.cmd(user, action, **kw)

    def fort(self, user):
        return SamgukFort.objects.get(campaign__user=user)

    def order(self, **kw):
        return dict(dict(target=self.fort(self.b).pk, version=1, nonce='first-attack-001', letter=1, plan=plan()), **kw)

    def hit(self):
        args = self.order()
        with decided(True):
            self.assertTrue(self.cmd(self.a, 'attack', **args)['battle']['win'])
        return args

    def test_station_and_ceasefire(self):
        self.assertEqual(len(self.cmd(self.a, 'map')['cities']), 3)
        self.assertEqual(self.fort(self.a).pk, campaign.execute(self.a, dict(op='sync'))['result']['fort']['id'])
        before = self.state(self.a)['estate']['army']['n']
        self.cmd(self.a, 'station', version=1, plan=guard(2, captain='jianyong'))
        defense = self.fort(self.a).defense
        self.assertEqual((defense['map'], defense['captain'], len(defense['grow']), defense['camps']), ('wuzhang', 'jianyong', 3, [0]*3))
        self.assertEqual(self.state(self.a)['estate']['army']['n'], before)     # 수비대에 병사를 묶지 않아요
        self.cmd(self.a, 'retire', version=2)
        self.refuse(self.a, 'station', '휴전', version=3, plan=guard())
        self.time.return_value += timedelta(days=1)
        self.cmd(self.a, 'station', version=3, plan=guard())

    def test_guard_follows_the_owner(self):
        """등록한 수비대는 성주의 성장을 따라가고, 병사는 본채 단계만큼 지켜요."""
        self.edit(self.a, stars={'liaohua': 4}, limits={'liaohua': 3},
                  estate=dict(b=[dict(i=1, k='hall', x=8, y=7, l=3)], walls=[2]*estate.WALLS))
        campaign.execute(self.a, dict(op='sync'))
        fort = self.fort(self.a)
        self.assertEqual((fort.level, fort.defense['grow'][0][:3], fort.defense['wall']), (3, [4, 0, 3], 2))
        self.assertEqual(sum(world.guard_side(fort)['men']), estate.SEND[0]+3*estate.SEND[1])

    def test_custom_name_and_moderation(self):
        f = self.fort(self.a)
        old = world.identity(f)
        for value in (None, 22, '', '성', '가나다라마바사아자', '시 발', '씨1발', '병신성', '시이발', '개새끼', '씨팔성', '븅신', '짱깨',
                      '운영자', '시\u200b발', '<b>진</b>'):
            with self.subTest(value=value):
                self.refuse(self.a, 'name', name=value, version=f.version)
        self.assertEqual(world.identity(self.fort(self.a)), old)
        expected = '푸른달성 · ' + str(f.pk)
        self.assertEqual(self.cmd(self.a, 'name', name='푸른달성', version=f.version)['fort']['name'], expected)
        self.assertIn(expected, [c['name'] for c in self.cmd(self.b, 'map')['cities']])
        with self.assertRaises(campaign.Conflict):
            self.cmd(self.a, 'name', name='다른성', version=f.version)

    def test_siege_and_revenge(self):
        self.edit(self.b, estate=dict(grain=4000))
        args = self.hit()
        siege = SamgukSiege.objects.get()
        robbed = siege.battle['robbed']
        self.assertEqual(robbed, 200)                           # 창고의 5%
        self.assertEqual(self.state(self.b)['estate']['grain'], 4000-robbed)
        self.assertEqual(siege.battle['report']['grain'], 2700)  # 농장 세 시간분
        self.assertEqual(self.state(self.a)['estate']['grain'], estate.GRAIN_START+2700)
        self.assertEqual(set(self.state(self.a)['exp'].values()), {400})
        self.assertTrue(self.cmd(self.a, 'attack', **args)['battle']['win'])    # 같은 주문을 다시 보내면 저장한 결과만 와요
        self.assertEqual((SamgukSiege.objects.count(), self.state(self.a)['estate']['grain']), (1, estate.GRAIN_START+2700))
        self.refuse(self.c, 'attack', '보호 중', **args)
        self.refuse(self.a, 'attack', **dict(args, target=self.fort(self.c).pk))    # 같은 번호로 다른 성을 칠 수 없어요
        item = self.cmd(self.b, 'map')['inbox'][0]
        self.assertEqual((item['pending'], item['letter'], item['robbed'], item['kept']), (True, world.LETTERS[1], robbed, True))
        ref = dict(id=item['id'], target=self.fort(self.a).pk)
        self.refuse(self.c, 'watch', **ref)
        self.assertTrue(self.cmd(self.b, 'watch', **ref)['battle']['defending'])
        self.assertEqual(self.cmd(self.b, 'recall', id=item['id'])['plan']['t'], 1)
        self.time.return_value += timedelta(hours=12)
        first = self.cmd(self.b, 'read', **ref)
        self.assertTrue(first['firstOpen'])
        self.assertFalse(first['inbox'][0]['pending'])
        self.assertFalse(self.cmd(self.b, 'read', **ref)['firstOpen'])
        self.cmd(self.b, 'reply', **ref, reply=0)
        self.assertTrue(self.cmd(self.a, 'map')['inbox'][0]['reply'])
        self.cmd(self.a, 'station', version=1, plan=guard(2))
        grain = self.state(self.b)['estate']['grain']
        with decided(False):                                    # 쳐들어온 쪽이 지면 막아 낸 거예요
            replay = self.cmd(self.b, 'revenge', **ref, plan=guard(2))['battle']
        self.assertEqual((replay['tactic'], replay['back']), (0, robbed))
        self.assertAlmostEqual(self.state(self.b)['estate']['grain'], grain+robbed, delta=1)
        self.assertEqual(self.fort(self.b).shield, self.now+timedelta(days=1))
        self.assertEqual(SamgukSiege.objects.count(), 1)
        self.refuse(self.b, 'revenge', '이미 복수한', **ref, plan=guard())
        self.refuse(self.b, 'attack', '내 성 보호 중', **dict(args, target=self.fort(self.c).pk))
        self.time.return_value += timedelta(hours=12)
        self.refuse(self.b, 'attack', '재대결 대기', **dict(args, target=self.fort(self.a).pk, version=2))
        self.cmd(self.c, 'attack', **args)

    def test_plunder_is_small_and_once_a_day(self):
        self.edit(self.b, estate=dict(grain=380_000))
        row, day = SamgukCampaign.objects.get(user=self.b), samguk.game_day(self.now)
        self.assertEqual(world.plunder(row, self.now, day), estate.HARVEST[0]*world.LOSS_HOURS)
        self.assertEqual(world.plunder(row, self.now, day), 0)
        self.time.return_value += timedelta(days=1)
        farm = dict(i=2, k='farm', x=0, y=0, l=1, s=1000, at=int(self.time.return_value.timestamp()*1000))
        self.edit(self.b, estate=dict(grain=0, b=[dict(i=1, k='hall', x=8, y=7, l=1), farm]))
        row = SamgukCampaign.objects.get(user=self.b)
        self.assertEqual(world.plunder(row, self.time.return_value, samguk.game_day(self.time.return_value)), 500)
        self.assertEqual((row.state['estate']['b'][1]['s'], row.state['estate']['grain']), (500, 0))

    def test_much_smaller_castles_are_safe(self):
        self.edit(self.a, estate=dict(b=[dict(i=1, k='hall', x=8, y=7, l=1+world.GAP)]))
        status = lambda: next(c['status'] for c in self.cmd(self.a, 'map')['cities'] if c['id'] == self.fort(self.b).pk)
        self.assertEqual(status(), '')
        self.edit(self.a, estate=dict(b=[dict(i=1, k='hall', x=8, y=7, l=2+world.GAP)]))
        campaign.execute(self.a, dict(op='sync'))
        self.assertEqual(status(), '초심자 보호')
        self.refuse(self.a, 'attack', '초심자 보호', **self.order())

    def test_unread_expiry_and_block(self):
        args = self.hit()
        self.time.return_value += timedelta(days=8)
        self.refuse(self.c, 'attack', '보호 중', **args)         # 결과를 읽기 전까지는 다시 치지 못해요
        ref = dict(id=SamgukSiege.objects.get().pk, target=self.fort(self.a).pk)
        self.cmd(self.b, 'read', **ref)
        self.refuse(self.b, 'revenge', '기한', **ref, plan=guard())
        self.cmd(self.b, 'report', **ref)
        self.assertTrue(SamgukSiege.objects.get().reported)
        result = self.cmd(self.b, 'block', target=ref['target'])
        self.assertEqual(len(result['cities']), 2)
        self.assertFalse(result['inbox'][0]['letter'])
        self.refuse(self.a, 'attack', '교류할 수 없는', **dict(args, nonce='another-order-123'))
        self.assertTrue(self.cmd(self.b, 'retry', **ref, plan=guard())['battle']['defending'])

    def test_only_losses_spend_tickets(self):
        self.edit(self.a, estate=dict(army=dict(n=99_000, at=int(self.now.timestamp()*1000))))
        self.hit()
        self.assertEqual(self.cmd(self.a, 'map')['fort']['tickets'], 3)
        for i in range(4):                                      # 같은 상대와는 사흘 동안 다시 겨루지 못하니 새 성을 세워요
            user = verified('losspeer'+str(i))
            self.settle(user)
            self.cmd(user, 'station', version=0, plan=guard())
            order = self.order(target=self.fort(user).pk, nonce='lost-order-00'+str(i))
            if i == 3:
                self.refuse(self.a, 'attack', '출정권', **order)
                break
            with decided(False):
                for _ in range(2):
                    self.cmd(self.a, 'attack', **order)
                    self.assertEqual(self.cmd(self.a, 'map')['fort']['tickets'], 2-i)
        self.assertEqual(SamgukSiege.objects.count(), 4)
        self.assertTrue(self.cmd(self.a, 'map')['fort']['used'])
        self.time.return_value += timedelta(days=1)
        self.assertEqual(self.cmd(self.a, 'map')['fort']['tickets'], 3)

    def test_invalid_plan_and_stale_target(self):
        for bad in (dict(t=True), dict(team=['guanyu']*3), dict(types=[0, 1, 5]), dict(men=[1500, 1500, 150]), dict(map='mars'), dict(pos=[0, 2, 4])):
            with self.subTest(**bad):
                self.refuse(self.a, 'station', version=1, plan=guard(**bad))
        for bad in (dict(version=0), dict(nonce='short'), dict(nonce=None), dict(plan=None), dict(plan=dict(team=campaign.START)), dict(letter=9),
                    dict(target=10**6), dict(target=self.fort(self.a).pk), dict(target='x')):
            with self.subTest(**bad):
                self.refuse(self.a, 'attack', **self.order(**bad))
        self.edit(self.a, estate=dict(army=dict(n=100, at=int(self.now.timestamp()*1000))))
        self.refuse(self.a, 'attack', '병사가 모자라요', **self.order())
        self.refuse(self.a, 'launch')
        self.assertIsNone(self.fort(self.a).last_attack)
        self.assertFalse(SamgukSiege.objects.exists())

    def test_old_format_guard_is_neutral(self):
        """개편 전 형식의 수비대는 성주가 다시 들어올 때까지 없는 셈이에요."""
        SamgukFort.objects.filter(campaign__user=self.b).update(defense=dict(team=campaign.START, pos=[0, 2, 4], t=1))
        city = next(c for c in self.cmd(self.a, 'map')['cities'] if c['id'] == self.fort(self.b).pk)
        self.assertEqual(city['status'], '중립')
        self.refuse(self.a, 'attack', **self.order())

    def test_drill_friend_and_gate(self):
        self.assertTrue(self.cmd(self.a, 'drill', plan=plan())['battle']['defending'])
        self.refuse(self.a, 'spar', '친구', target=self.fort(self.b).pk, version=1, plan=plan())
        self.cmd(self.a, 'friend', target=self.fort(self.b).pk)
        self.cmd(self.b, 'friend', target=self.fort(self.a).pk)
        self.cmd(self.a, 'spar', target=self.fort(self.b).pk, version=1, plan=plan())
        self.assertGreater(self.cmd(self.a, 'gate', plan=plan())['scores'][1], 0)
        self.refuse(self.a, 'gate', '이미', plan=plan())
        self.assertFalse(SamgukSiege.objects.exists())
        self.assertIsNone(self.fort(self.a).last_attack)
        self.time.return_value += timedelta(days=7)
        view = self.cmd(self.a, 'map')
        self.assertEqual((view['owner'], view['scores']), (1, [0, 0, 0]))

    def test_http_privacy(self):
        self.client.force_login(self.a)
        response = self.client.post(reverse('community:samguk_campaign_command'), dict(op='world', value=dict(action='map')),
                                    content_type='application/json', HTTP_USER_AGENT='Mozilla/5.0 (iPhone) Mobile')
        self.assertEqual(response.status_code, 200)
        city = next(c for c in response.json()['result']['cities'] if c['id'] == self.fort(self.b).pk)
        # 정찰로 보이는 것은 여기까지예요. 전술, 돌파, 병영, 성벽, 회원 정보는 나가지 않아요.
        self.assertEqual(set(city), {'id', 'name', 'level', 'flag', 'relation', 'far', 'status', 'protected', 'version', 'captain', 'power',
                                     'team', 'types', 'men', 'map', 'stars'})
        self.assertNotContains(response, self.b.username)

    def test_withdrawal(self):
        self.hit()
        SamgukCampaign.objects.get(user=self.a).delete()
        result = self.cmd(self.b, 'map')['inbox'][0]
        self.assertFalse(result['letter'])
        self.cmd(self.b, 'read', target=0, id=result['id'])
        self.assertFalse(self.fort(self.b).pending)

    def test_switch(self):
        with self.settings(SAMGUK_WORLD_ENABLED=False):
            self.refuse(self.a, 'map')


@override_settings(SAMGUK_WORLD_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=True, SAMGUK_ENABLED=True, GAME_CONTROLS_USE_DB=False)
class SiegeLockTests(TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_twelve_simultaneous_orders(self):
        players = [verified('castle_'+str(i)) for i in range(13)]

        def send(user, action, **values):
            return campaign.execute(user, dict(op='world', revision=0, value=dict(action=action, **values)))

        for user in players:
            state = campaign.execute(user, dict(op='sync'))['state']
            state['level'] = 3
            SamgukCampaign.objects.filter(user=user).update(state=state)
            send(user, 'station', plan=guard(1), version=0)
        defender = players[0]
        target = SamgukFort.objects.get(campaign__user=defender)

        def race(fn):
            gate = Barrier(12, timeout=20)

            def run(i):
                try:
                    connection.ensure_connection()
                    gate.wait()
                    fn(i)
                    return True
                except samguk.GameError:
                    return False
                finally:
                    connections.close_all()
            with ThreadPoolExecutor(max_workers=12) as pool:
                self.assertEqual(sum(pool.map(run, range(1, 13))), 1)

        with decided(True):
            race(lambda i: send(players[i], 'attack', target=target.pk, plan=plan(), version=1, nonce='unique-order-'+str(i)))
        battle = SamgukSiege.objects.get()
        self.assertTrue(battle.victory)
        self.assertEqual(SamgukFort.objects.exclude(last_attack=None).count(), 1)
        ref = dict(target=battle.attacker_id, id=battle.pk)
        send(defender, 'read', **ref)
        race(lambda i: send(defender, 'revenge', plan=guard(2), **ref))
        target.refresh_from_db()
        self.assertEqual(target.shield, battle.created+timedelta(days=1))
        self.assertEqual(SamgukSiege.objects.count(), 1)
