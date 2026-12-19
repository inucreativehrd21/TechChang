from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from django.db import connection, connections
from django.test import TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.utils import timezone

from . import samguk, samguk_campaign as campaign, samguk_world as world
from .models import SamgukCampaign, SamgukFort, SamgukSiege
from .test_samguk import verified


def plan(t=0):
    return dict(team=campaign.START.copy(),t=t,pos=[0,2,4],aim=[-1]*3,captain=None)


@override_settings(SAMGUK_WORLD_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=True,
                   SAMGUK_ENABLED=True, GAME_CONTROLS_USE_DB=False)
class WorldTests(TestCase):
    def setUp(self):
        self.a, self.b, self.c = [verified('world'+i) for i in 'ABC']
        self.now = timezone.now()
        self.time = patch('community.samguk_campaign.timezone.now', return_value=self.now).start()
        self.addCleanup(patch.stopall)
        for user in (self.a,self.b,self.c):
            state = campaign.execute(user,{'op':'sync'})['state']
            row = SamgukCampaign.objects.get(user=user)
            row.state = state
            row.state['level'] = 3
            row.state['army'] = 1
            row.save()
            self.cmd(user,'station',version=0,plan=plan(1))

    def cmd(self,user,action, **kw):
        return campaign.execute(user,dict(op='world',revision=SamgukCampaign.objects.get(user=user).revision,
                                         value=dict(action=action,**kw)))['result']

    def fort(self,user):
        return SamgukFort.objects.get(campaign__user=user)

    def hit(self):
        args=dict(target=self.fort(self.b).pk,version=1,nonce='first-attack-001',letter=1,plan=plan())
        self.assertTrue(self.cmd(self.a,'attack',**args)['battle']['win'])
        return args

    def test_equal_armies_keep_priority_when_sides_swap(self):
        a, b = self.fort(self.a), self.fort(self.b)
        for style in range(4):
            left = world.fort_battle(plan(), plan(), style, a, b)
            right = world.fort_battle(plan(), plan(), style, b, a)
            self.assertNotEqual(left['win'], right['win'])
            self.assertEqual(left['version'], 7)
            for f, g in zip(left['frames'], right['frames']):
                self.assertEqual(f['hp'], g['hp'][3:] + g['hp'][:3])
                self.assertEqual([(h['src'], h['dst']) for h in f['hits']],
                                 [((h['src']+3)%6, (h['dst']+3)%6) for h in g['hits']])
                self.assertFalse(any('initiative' in hit for hit in f['hits']))

    def test_first_visit_and_inventory(self):
        self.assertEqual(len(self.cmd(self.a,'map')['cities']),3)
        self.assertEqual(self.fort(self.a).pk,campaign.execute(self.a,dict(op='sync'))['result']['fort']['id'])
        self.cmd(self.a,'station',version=1,plan=plan(2))
        self.cmd(self.a,'retire',version=2)
        self.assertEqual(SamgukCampaign.objects.get(user=self.a).state['estate']['stock'][:3],[36]*3)
        with self.assertRaises(samguk.GameError):
            self.cmd(self.a,'station',version=3,plan=plan())
        self.time.return_value += timedelta(days=1)
        self.cmd(self.a,'station',version=3,plan=plan())

    def test_custom_name_and_moderation(self):
        f = self.fort(self.a)
        old = world.identity(f)
        for value in (None, 22, '', '성', '가나다라마바사아자', '시 발', '씨1발', '병신성',
                      '시이발', '개새끼', '씨팔성', '븅신', '짱깨', '운영자', '시\u200b발', '<b>진</b>'):
            with self.subTest(value=value), self.assertRaises(samguk.GameError):
                self.cmd(self.a, 'name', name=value, version=f.version)
        self.assertEqual(world.identity(self.fort(self.a)), old)
        expected = '푸른달성 · ' + str(f.pk)
        self.assertEqual(self.cmd(self.a, 'name', name='푸른달성', version=f.version)['fort']['name'], expected)
        self.assertIn(expected, [c['name'] for c in self.cmd(self.b, 'map')['cities']])
        with self.assertRaises(campaign.Conflict):
            self.cmd(self.a, 'name', name='다른성', version=f.version)

    def test_siege_and_revenge(self):
        args = self.hit()
        self.assertTrue(self.cmd(self.a,'attack',**args)['battle']['win'])
        self.assertEqual(SamgukSiege.objects.count(),1)
        with self.assertRaises(samguk.GameError):
            self.cmd(self.c,'attack',**args)
        item = self.cmd(self.b,'map')['inbox'][0]
        self.assertTrue(item['pending'])
        self.assertEqual(item['letter'],world.LETTERS[1])
        ref = dict(id=item['id'], target=self.fort(self.a).pk)
        with self.assertRaises(samguk.GameError):
            self.cmd(self.c,'watch',**ref)
        self.time.return_value += timedelta(hours=12)
        first = self.cmd(self.b,'read',**ref)
        self.assertTrue(first['firstOpen'])
        self.assertFalse(first['inbox'][0]['pending'])
        self.assertFalse(self.cmd(self.b,'read',**ref)['firstOpen'])
        self.cmd(self.b,'reply',**ref,reply=0)
        self.assertTrue(self.cmd(self.a,'map')['inbox'][0]['reply'])
        self.cmd(self.a,'station',version=1,plan=plan(2))
        replay = self.cmd(self.b,'revenge',**ref,plan=plan(2))['battle']
        self.assertEqual(replay['tactic'],0)
        self.assertEqual(self.fort(self.b).shield,self.now+timedelta(days=1))
        self.assertEqual(SamgukSiege.objects.count(),1)
        with self.assertRaises(samguk.GameError):
            self.cmd(self.b,'revenge',**ref,plan=plan())
        with self.assertRaises(samguk.GameError):
            self.cmd(self.b,'attack',**dict(args,target=self.fort(self.c).pk))
        self.time.return_value += timedelta(hours=12)
        with self.assertRaises(samguk.GameError):
            self.cmd(self.b,'attack',**dict(args,target=self.fort(self.a).pk,version=2))
        self.cmd(self.c,'attack',**args)

    def test_unread_expiry_and_block(self):
        args=self.hit()
        self.time.return_value += timedelta(days=8)
        with self.assertRaises(samguk.GameError):
            self.cmd(self.c,'attack',**args)
        ref=dict(id=SamgukSiege.objects.get().pk,target=self.fort(self.a).pk)
        self.cmd(self.b,'read',**ref)
        with self.assertRaises(samguk.GameError):
            self.cmd(self.b,'revenge',**ref,plan=plan())
        self.cmd(self.b,'report',**ref)
        self.assertTrue(SamgukSiege.objects.get().reported)
        result=self.cmd(self.b,'block',target=ref['target'])
        self.assertEqual(len(result['cities']),2)
        self.assertFalse(result['inbox'][0]['letter'])
        with self.assertRaises(samguk.GameError):
            self.cmd(self.a,'attack',**dict(args,nonce='another-order-123'))
        self.cmd(self.b,'retry',**ref,plan=plan())

    def test_only_pvp_losses_spend_tickets(self):
        args = self.hit()
        self.assertEqual(self.cmd(self.a, 'map')['fort']['tickets'], 3)
        # Use distinct forts to respect the three-day rematch cooldown.
        for i in range(4):
            user = verified('losspeer'+str(i))
            campaign.execute(user, {'op':'sync'})
            row = SamgukCampaign.objects.get(user=user)
            row.state['level'] = 3
            row.save()
            self.cmd(user, 'station', version=0, plan=plan())
            order = dict(args, target=self.fort(user).pk, nonce='lost-order-00'+str(i))
            if i == 3:
                with self.assertRaisesRegex(samguk.GameError, '출정권'):
                    self.cmd(self.a, 'attack', **order)
                break
            with patch.object(world, 'fort_battle', return_value={'win':False}):
                for _ in range(2):
                    self.cmd(self.a, 'attack', **order)
                    self.assertEqual(self.cmd(self.a, 'map')['fort']['tickets'], 2-i)
        self.assertEqual(SamgukSiege.objects.count(), 4)
        self.cmd(self.a, 'training', plan=plan())
        self.assertTrue(self.cmd(self.a, 'map')['fort']['used'])
        self.time.return_value += timedelta(days=1)
        self.assertEqual(self.cmd(self.a, 'map')['fort']['tickets'], 3)

    def test_invalid_plan_and_stale_target(self):
        for invalid in (dict(t=True),dict(team=['guanyu']*3),dict(pos=[1,1,2]),dict(aim=[3]*3)):
            with self.assertRaises(samguk.GameError):
                self.cmd(self.a,'station',version=1,plan=dict(plan(),**invalid))
        args=dict(target=self.fort(self.b).pk,version=0,nonce='stale-order-123',plan=plan())
        with self.assertRaises(samguk.GameError):
            self.cmd(self.a,'attack',**args)
        self.assertIsNone(self.fort(self.a).last_attack)
        self.assertFalse(SamgukSiege.objects.exists())

    def test_practice_friend_and_gate(self):
        self.cmd(self.a,'training',plan=plan())
        self.cmd(self.a,'drill',plan=plan())
        self.cmd(self.a,'friend',target=self.fort(self.b).pk)
        self.cmd(self.b,'friend',target=self.fort(self.a).pk)
        self.cmd(self.a,'spar',target=self.fort(self.b).pk,version=1,plan=plan())
        self.assertGreater(self.cmd(self.a,'gate',plan=plan())['scores'][1],0)
        with self.assertRaises(samguk.GameError):
            self.cmd(self.a,'gate',plan=plan())
        self.assertFalse(SamgukSiege.objects.exists())
        self.assertIsNone(self.fort(self.a).last_attack)
        self.time.return_value += timedelta(days=7)
        self.assertEqual(self.cmd(self.a,'map')['owner'],1)
        self.assertEqual(self.cmd(self.a,'map')['scores'],[0,0,0])

    def test_http_privacy_and_home(self):
        from django.urls import reverse
        self.client.force_login(self.a)
        url = reverse('community:samguk_campaign_command')
        self.client.defaults['HTTP_USER_AGENT'] = 'Mozilla/5.0 (iPhone) Mobile'
        response = self.client.post(url,dict(op='world',value=dict(action='map')),content_type='application/json')
        self.assertEqual(response.status_code,200)
        city = next(c for c in response.json()['result']['cities'] if c['id']==self.fort(self.b).pk)
        for field in ('stock','owned','t','team','aim','pos','username','user_id','shield','last_attack'):
            self.assertNotIn(field,city)
        self.assertEqual(city['troops'],world.counts(plan(1)))
        self.assertNotContains(response,self.b.username)
        self.assertContains(self.client.get(reverse('community:samguk_campaign')),'world.css')

    def test_withdrawal(self):
        self.hit()
        SamgukCampaign.objects.get(user=self.a).delete()
        result = self.cmd(self.b,'map')['inbox'][0]
        self.assertFalse(result['letter'])
        self.cmd(self.b,'read',target=0,id=result['id'])
        self.assertFalse(self.fort(self.b).pending)

    def test_switch(self):
        with self.settings(SAMGUK_WORLD_ENABLED=False), self.assertRaises(samguk.GameError):
            self.cmd(self.a,'map')


@override_settings(SAMGUK_WORLD_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=True,
                   SAMGUK_ENABLED=True, GAME_CONTROLS_USE_DB=False)
class SiegeLockTests(TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_twelve_simultaneous_orders(self):
        players = [verified('castle_'+str(i)) for i in range(13)]

        def send(user, action, **values):
            return campaign.execute(user, dict(op='world', revision=0, value=dict(action=action, **values)))

        for user in players:
            state = campaign.execute(user,dict(op='sync'))['state']
            state['level'] = 3
            SamgukCampaign.objects.filter(user=user).update(state=state)
            send(user, 'station', plan=plan(1), version=0)
        defender = players[0]
        target = SamgukFort.objects.get(campaign__user=defender)

        def race(fn):
            gate = Barrier(12,timeout=20)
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
                self.assertEqual(sum(pool.map(run, range(1,13))), 1)

        race(lambda i:send(players[i], 'attack', target=target.pk, plan=plan(), version=1,
                           nonce='unique-order-'+str(i)))
        battle = SamgukSiege.objects.get()
        self.assertTrue(battle.victory)
        self.assertEqual(SamgukFort.objects.exclude(last_attack=None).count(), 1)
        ref = dict(target=battle.attacker_id, id=battle.pk)
        send(defender, 'read', **ref)
        race(lambda i:send(defender, 'revenge', plan=plan(2), **ref))
        target.refresh_from_db()
        self.assertEqual(target.shield,battle.created+timedelta(days=1))
        self.assertEqual(SamgukSiege.objects.count(),1)
