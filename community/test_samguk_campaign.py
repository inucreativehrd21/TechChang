"""Account isolation and command validation against an isolated Django test DB."""
from concurrent.futures import ThreadPoolExecutor
import os
from datetime import datetime, timedelta
from threading import Barrier
from unittest.mock import patch

from django.conf import settings
from django.core.cache import caches
from django.db import connection, connections
from django.test import Client, TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from . import samguk, samguk_campaign as campaign
from .models import SamgukActivity, SamgukCampaign, SamgukCodex, SamgukFriend
from .test_samguk import verified


@override_settings(SAMGUK_CAMPAIGN_ENABLED=False, GAME_CONTROLS_USE_DB=False, SAMGUK_ENABLED=True,
                   CACHES={alias: {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
                                       'LOCATION': 'campaign-tests-' + alias} for alias in settings.CACHES})
class CampaignTests(TestCase):
    def setUp(self):
        # These aliases are isolated LocMemCache instances for this test class.
        # Each test has its own player journey, including its own request counters.
        for store in caches.all():
            store.clear()
        self.client.defaults['HTTP_USER_AGENT'] = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/140.0'
        self.staff = verified('campaignstaff', is_staff=True)
        self.other = verified('campaignmember')
        self.path = reverse('community:samguk_campaign_command')
        self.home = reverse('community:samguk_campaign')
        self.client.force_login(self.staff)
        self.plan = dict(team=campaign.START.copy(), pos=[0,2,4], aim=[-1]*3,
                         stage=0, t=2, captain=None, target='guanyu', plots=list(range(5)))

    def post(self, op='sync', rev=0, value=None, status=200, **extra):
        payload = dict(op=op, revision=rev, plan=extra.pop('plan', self.plan), value=value, **extra)
        response = self.client.post(self.path, payload, content_type='application/json')
        self.assertEqual(response.status_code, status, response.content[:250])
        return response.json()

    @override_settings(SAMGUK_CAMPAIGN_ENABLED=True, SAMGUK_WORLD_ENABLED=True)
    def test_cutover(self):
        for url in ('/samguk/', '/samguk/manor/', '/samguk/tutorial/', '/samguk/codex/'):
            self.assertRedirects(self.client.get(url), self.home, fetch_redirect_response=False)
        self.assertRedirects(self.client.post('/samguk/start/'), self.home, fetch_redirect_response=False)
        self.assertRedirects(Client().get('/samguk/'), self.home, fetch_redirect_response=False)
        for agent in ('desktop', 'Mozilla/5.0 (iPhone) Mobile'):
            html = self.client.get('/games/', HTTP_USER_AGENT=agent)
            self.assertContains(html, self.home)
            self.assertNotContains(html, '오늘의 천하')
        with self.settings(SAMGUK_CAMPAIGN_ENABLED=False):
            self.assertNotEqual(self.client.get('/samguk/').get('Location'), self.home)

    def test_access_and_shell(self):
        self.assertEqual(Client().get(self.home).status_code, 302)
        self.assertEqual(self.client.get(self.path).status_code, 405)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.staff)
        self.assertEqual(csrf.post(self.path, {}, content_type='application/json').status_code, 403)
        for agent in ('desktop','Mozilla/5.0 (iPhone) Mobile'):
            html = csrf.get(self.home, HTTP_USER_AGENT=agent)
            self.assertContains(html, 'id="campaign-root"', count=1)
            self.assertContains(html, 'samguk/rpg/rpg.js', count=1)
            self.assertContains(html, 'id="app"', count=1)
            for required in ('"foes"', '"contests"', '"missions"', '"bonds"'):
                self.assertContains(html, required)
            self.assertIn('no-store', html['Cache-Control'])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.home).status_code, 404)
        with self.settings(SAMGUK_CAMPAIGN_ENABLED=True):
            self.post()

    @override_settings(SAMGUK_CAMPAIGN_ENABLED=True, SAMGUK_WORLD_ENABLED=True)
    def test_release_initial_state_and_neutrality(self):
        from .models import SamgukFort, SamgukSiege, SamgukGateRun
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.home).status_code, 200)
        self.assertFalse(SamgukCampaign.objects.exists())
        first = self.post()
        s = first['state']
        self.assertEqual(first['revision'],0)
        self.assertEqual((s['level'],s['stage'],s['points'],s['count'],s['stamps']), (0,0,0,0,0))
        self.assertEqual(s['team'], ['liaohua','zhoucang','jianyong'])
        self.assertEqual(s['owned'],s['team'])
        self.assertTrue(s['first'])
        self.assertFalse(s['logs'] or s['scenes'] or s['claimed'] or s['history'])
        self.assertIsNone(s['army'])
        self.assertEqual(s['estate']['stock'],[36,36,36,30])
        self.assertEqual(s['estate']['grain'],120)
        self.assertEqual(s['estate']['level'],[1]*5)
        fort = first['result']['fort']
        self.assertFalse(fort['active'] or fort['shield'] or fort['pending'] or fort['honor'])
        self.assertEqual(self.post()['result']['fort']['id'],fort['id'])
        plan = {k:self.plan[k] for k in ('team','pos','t','aim','captain')}
        self.post('world',value=dict(action='station',plan=plan,version=0),status=400)
        self.assertEqual(SamgukFort.objects.count(),1)
        self.assertFalse(SamgukFort.objects.get().defense)
        self.assertFalse(SamgukSiege.objects.exists() or SamgukGateRun.objects.exists())
        self.assertFalse(SamgukCampaign.objects.get().entries.exists())

    @override_settings(GAME_CONTROLS_USE_DB=True, SAMGUK_WORLD_ENABLED=False)
    def test_admin_switches_keep_progress(self):
        from common.models import GameControlState
        from .models import SamgukFort
        self.client.force_login(self.other)
        switches = dict(SAMGUK_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=False, SAMGUK_WORLD_ENABLED=True)
        state = GameControlState.objects.create(pk=1,overrides=switches)
        self.assertEqual(self.client.get(self.home).status_code,404)
        denied = self.client.post(self.path, {'op':'sync'}, content_type='application/json')
        self.assertEqual(denied.status_code,404)
        self.assertFalse(SamgukCampaign.objects.exists())
        switches['SAMGUK_CAMPAIGN_ENABLED'] = True
        state.save()
        fort = self.post()['result']['fort']
        self.post('fight')
        switches['SAMGUK_WORLD_ENABLED'] = False
        state.save()
        self.assertNotIn('fort',self.post()['result'])
        self.post('world',rev=1,value={'action':'map'},status=400)
        switches['SAMGUK_WORLD_ENABLED'] = True
        state.save()
        again = self.post()
        self.assertEqual(again['state']['level'],1)
        self.assertEqual(again['result']['fort']['id'],fort['id'])
        self.assertEqual(SamgukFort.objects.count(),1)

    def test_import_once_and_isolation(self):
        for code, count in [('guanyu',3),('caocao',0),('unknown',2)]:
            SamgukCodex.objects.create(user=self.staff, general=code, times_recruited=count)
        s = self.post()['state']
        self.assertEqual(s['recruits']['guanyu'], 3)
        self.assertIn('caocao', s['seen'])
        self.assertNotIn('caocao', s['owned'])
        self.assertNotIn('unknown', s['seen'])
        self.assertNotIn('guanyu', campaign.execute(self.other, {'op':'sync'})['state']['owned'])
        self.assertEqual(self.post()['state']['recruits'], s['recruits'])
        self.assertEqual(self.post('showcase', 0, 'guanyu')['state']['display'], 'guanyu')
        self.post('showcase', 1, 'caocao', 400)

    def test_activity_and_retry(self):
        self.post('claim', value=0, status=400)
        for i, source in enumerate(['checkin','column','column','comment']):
            SamgukActivity.objects.create(user=self.staff, source=source, ref=str(i), day=samguk.game_day())
            self.post('claim', i, i)
            self.post('claim', i, i, status=409)
            self.post('claim', i+1, i, status=400)
        self.assertEqual(self.post()['state']['points'], 160)
        self.assertEqual(SamgukCampaign.objects.get().entries.count(), 4)
        self.assertEqual(self.post('draw', 4)['result']['code'], 'luzhi')
        self.assertEqual(self.post()['state']['points'], 160)
        self.post('draw', 5)
        self.post('draw', 6, status=400)
        self.assertEqual(self.post()['state']['points'], 60)

    def test_saved_formations_are_independent_and_validated(self):
        self.post()
        for i in range(3):
            self.plan.update(pos=[i, 3, 5], aim=[-1, 0, 2], captain=self.plan['team'][i])
            self.post('savePreset', i, i)
        self.post('savePreset', 3, 3, 400)
        self.post('savePreset', 3, True, 400)
        self.post('savePreset', 3, 0, 400, plan=dict(self.plan, pos=[1, 1, 2]))
        saved = self.post()['state']['presets']
        for i in range(3):
            self.assertEqual(saved[str(i)], dict(team=self.plan['team'], pos=[i, 3, 5],
                                                aim=[-1, 0, 2], captain=self.plan['team'][i]))

    def test_recent_recruits_from_entries(self):
        self.post()
        campaign.grant(self.staff, scrolls=20)
        now = timezone.now()
        with patch('django.utils.timezone.now', return_value=now):
            first = self.post('drawTen', 1, 'scroll')
        recent = self.post('recent')
        self.assertEqual(recent['revision'], 2)
        items = recent['result']['items']
        self.assertEqual([item['code'] for item in items], first['state']['history'])
        self.assertEqual(items[-1], dict(code='luzhi', at=int(now.timestamp()*1000)))
        second = self.post('drawTen', 2, 'scroll')
        items = self.post('recent')['result']['items']
        self.assertEqual(len(items), 20)
        self.assertEqual([item['code'] for item in items], second['state']['history'])

    def test_invalid_commands(self):
        self.post('fight', status=400, points=500, win=True)
        for field, value in [('pos',[1,1,2]), ('aim',[0,0,False]), ('stage',20),
                             ('captain','lubu'), ('target','liaohua'), ('plots',[4,0,1,2,3]),
                             ('team',['guanyu','zhangfei','liubei'])]:
            self.post('plan', plan={**self.plan,field:value}, status=400)
        self.post('redeem', value='guanyu', status=400)
        self.assertEqual(self.post()['revision'], 0)

    def test_first_clear_and_practice(self):
        self.plan['stage'] = 9
        first = self.post('fight')
        self.assertTrue(first['result']['practice'])
        self.assertEqual(first['state']['points'], 0)
        self.plan['stage'] = 0
        result = self.post('fight', 1)
        self.assertEqual(result['result']['reward'],100)
        self.assertTrue(result['state']['logs'][0]['report']['support'])
        self.assertEqual(result['state']['estate']['stock'][:3],[36]*3)
        self.post('fight', 1, status=409)
        self.assertEqual(self.post('fight', 2)['result']['reward'], 0)
        self.assertEqual(self.post()['state']['points'], 100)
        self.assertEqual(self.post('draw', 3)['state']['stage'], 1)

    def test_estate_and_pity(self):
        self.assertGreaterEqual(self.post('harvest')['result']['grain'],30)
        self.post('upgrade', 1, True, 400)
        self.assertEqual(self.post('upgrade', 1, 0)['state']['estate']['level'][0],2)
        row = SamgukCampaign.objects.get()
        row.state.update(points=100, count=29, first=False)
        row.state['estate']['stock'][:3] = [0]*3
        row.save()
        self.post('fight', 2, status=400)
        self.assertEqual(self.post('draw', 2)['result']['code'],'guanyu')
        self.assertEqual(self.post()['state']['count'],0)

    def test_scroll_hero_and_grant(self):
        self.post()
        self.post('draw', 0, 'scroll', 400)
        self.post('hero', 0, status=400)
        self.assertTrue(campaign.grant(self.staff, scrolls=1, heroes=1, reason='test'))
        self.assertFalse(campaign.grant(self.other, scrolls=1))
        self.post('draw', 0, 'scroll', 409)
        s = self.post('draw', 1)['state']
        self.assertEqual((s['scrolls'], s['points'], s['owned'][-1]), (1, 0, 'luzhi'))
        self.post('draw', 2, 'gold', 400)
        hero = self.post('hero', 2)
        self.assertGreaterEqual(campaign.OFFICERS[hero['result']['code']]['tier'], 3)
        self.assertFalse(hero['result']['dup'])
        self.assertEqual(hero['state']['heroes'], 0)
        row = SamgukCampaign.objects.get(user=self.staff)
        self.assertEqual(list(row.entries.values_list('action', flat=True).order_by('revision')),
                         ['grant', 'draw', 'hero'])
        row.state['owned'] += [k for k in campaign.POOL[3]+campaign.POOL[4] if k not in row.state['owned']]
        row.state['heroes'] = 1
        row.save()
        self.post('hero', 3, status=400)
        self.assertEqual(SamgukCampaign.objects.get(user=self.staff).state['heroes'], 1)
        only = campaign.POOL[3][0]
        for _ in range(20):
            self.assertEqual(campaign.hero_pick({'owned': campaign.POOL[3][1:]+campaign.POOL[4]}), only)

    def test_grant_command(self):
        from django.core.management import call_command
        self.post()
        call_command('samguk_grant', '--scrolls', '2', '--all', '--reason', 'x', '--dry-run', stdout=open(os.devnull, 'w'))
        self.assertEqual(SamgukCampaign.objects.get().state['scrolls'], 0)
        call_command('samguk_grant', '--heroes', '1', '--user', 'campaignstaff', '--reason', 'x', stdout=open(os.devnull, 'w'))
        self.assertEqual(SamgukCampaign.objects.get().state['heroes'], 1)

    def test_welcome_reward(self):
        def at(day, hour=0, minute=0):
            return patch('django.utils.timezone.now', return_value=timezone.make_aware(datetime(2026, 12, day, hour, minute)))
        with at(22, 23, 50):
            self.assertEqual(self.post()['state']['welcome'], {'claimed': 0, 'last': None})
            self.assertEqual(self.post('welcome', 0)['state']['scrolls'], 10)
            self.post('welcome', 1, status=400)
        with at(23, 0, 1):
            self.post('welcome', 1)
        rev = 2
        for day in (28, 29, 30, 31):        # 며칠 비워도 이어서 받아요
            with at(day, 9):
                self.post('welcome', rev)
                rev += 1
        with at(31, 23, 59):
            self.post('welcome', rev, status=400)
        with patch('django.utils.timezone.now', return_value=timezone.make_aware(datetime(2027, 1, 1))):
            s = self.post('welcome', rev)['state']
            self.assertEqual((s['welcome']['claimed'], s['scrolls'], s['heroes']), (7, 40, 1))
            self.assertEqual((s['lessons'], s['unseen']), (5, 1))
            self.post('welcome', rev + 1, status=400)
        campaign.execute(self.other, {'op': 'sync'})
        row = SamgukCampaign.objects.get(user=self.other)
        del row.state['welcome']                     # 이벤트 전에 시작한 계정
        row.save()
        with self.assertRaises(samguk.GameError):
            campaign.execute(self.other, dict(op='welcome', revision=0, plan=self.plan))

    def test_ten_draws_are_one_transaction_with_free_tutorial_and_pity(self):
        self.post()
        row = SamgukCampaign.objects.get(user=self.staff)
        row.state.update(scrolls=9, points=999, count=28)
        row.save()
        self.post('drawTen', 0, 'scroll', 400)
        self.post('drawTen', 0, status=400)
        row.refresh_from_db()
        self.assertTrue(row.state['first'])
        row.state.update(scrolls=10, points=1000)
        row.save()
        with patch.object(campaign.secrets, 'randbelow', return_value=0), patch.object(
                campaign.secrets, 'choice', return_value=campaign.POOL[1][0]):
            batch = self.post('drawTen', 0, 'scroll')
            self.assertEqual(batch['result']['bonus']['code'], 'luzhi')
            self.assertEqual(len(batch['result']['cards']), 10)
            self.assertEqual(batch['result']['cards'][1]['code'], 'guanyu')
            self.assertTrue(batch['result']['cards'][2]['dup'])
            self.assertEqual(batch['state']['count'], 8)
            self.assertEqual(batch['state']['scrolls'], 0)
            self.post('drawTen', 0, 'scroll', 409)
            self.assertEqual(self.post('drawTen', 1)['state']['points'], 0)
            self.assertEqual(row.entries.filter(action='drawTen').count(), 2)

    def test_rally_full_budget_and_report(self):
        from io import StringIO
        from django.core.management import call_command
        from .models import SamgukArena, SamgukArenaMatch, SamgukFort
        jan = campaign.rally.LAUNCH
        self.post()
        row = SamgukCampaign.objects.get(user=self.staff)
        fort, _ = SamgukFort.objects.get_or_create(campaign=row)
        arena, _ = SamgukArena.objects.get_or_create(fort=fort, mode=0)
        SamgukArenaMatch.objects.create(attacker=arena, created=jan, day=jan.date(),
                                         nonce='one', win=False, delta=0, battle={})
        s = row.state
        s.update(level=20, owned=list(dict.fromkeys([*s['team'], *campaign.OFFICERS]))[:20], ranks={'luzhi': 1},
                 duelBook={'luzhi': ['a', 'b', 'c']})
        for n in range(7, 0, -1):
            campaign.rally.claim(s, self.staff, jan-timedelta(days=n), 'all')
        self.assertEqual(s['scrolls'], 60)
        row.save()
        with patch('django.utils.timezone.now', return_value=jan):
            data = self.post('eventClaim', 0, 'all')
            self.assertEqual(data['result']['events']['total'], 100)
            self.assertEqual(data['state']['scrolls'], 110)  # 축제 10장은 별도
            self.post('passUse', 1, ['brothers', 'guanyu'])
            self.post('eventClaim', 2, 'daily', 400)
        with patch('django.utils.timezone.now', return_value=jan+timedelta(days=1)):
            self.post('drawTen', 2, 'scroll')
        with patch('django.utils.timezone.now', return_value=jan+timedelta(days=8)):
            output = StringIO()
            call_command('samguk_event_report', '--since', '2027-01-01', '--until', '2027-01-01', stdout=output)
            self.assertEqual(output.getvalue().splitlines()[1], '2027-01-01,1,1,0,0,0,0,1,0,1,0,0,0,0,0,1,0')

    def test_rally_launch_and_legacy_credit(self):
        jan = campaign.rally.LAUNCH
        self.post()
        row = SamgukCampaign.objects.get(user=self.staff)
        row.state.update(scrolls=0, level=10, welcome=dict(claimed=7, last='2026-12-29'))
        row.save()
        with patch('django.utils.timezone.now', return_value=jan-timedelta(seconds=1)):
            self.post('eventClaim', 0, 'meet', 400)
            data = self.post('eventClaim', 0, 'all')
            self.assertEqual(data['result']['events']['total'], 60)
            self.assertEqual(data['state']['scrolls'], 30)
            self.assertEqual(data['state']['heroes'], 1)
            self.assertEqual(data['state']['unseen'], 1)
            self.post('eventClaim', 1, 'all', 400)
            self.post('passUse', 1, ['selectors', 'zhurong'], 400)
            self.post('passUse', 1, ['selectors', 'guanyu'])
            self.post('passUse', 2, ['selectors', 'guanyu'], 400)
        with patch('django.utils.timezone.now', return_value=jan):
            data = self.post('eventClaim', 2, 'all')
            self.assertEqual(data['state']['scrolls'], 50)
            self.assertEqual(data['state']['brothers'], 1)
            self.post('eventClaim', 2, 'all', 409)
            self.post('passUse', 3, ['brothers', 'lubu'], 400)
            self.post('passUse', 3, ['brothers', 'liubei'])
            self.post('passUse', 4, ['unseen', 'lubu'], 400)
            self.assertFalse(self.post('passUse', 4, ['unseen', None])['result']['dup'])
            self.post('eventClaim', 5, 'newYear', 400)
        with patch('django.utils.timezone.now', return_value=campaign.rally.END):
            self.client.force_login(self.staff)
            rows = self.post('events')['result']['events']['rows']
            self.assertNotIn('festival', {row['group'] for row in rows})
            self.assertIn('oath', {row['group'] for row in rows})

    @override_settings(SAMGUK_SKILLS_V9=True)
    def test_rally_battle_week_and_lesson(self):
        jan = campaign.rally.LAUNCH
        self.post()
        row = SamgukCampaign.objects.get(user=self.staff)
        s = row.state
        s.update(lessons=1, rally=dict(brother='liubei'))
        row.save()
        with patch('django.utils.timezone.now', return_value=jan):
            data = self.post('duelRoll', 0, [s['team'][0], 0])
            self.assertEqual(data['state']['lessons'], 0)
            self.assertEqual(data['state']['points'], 0)
            for i in range(3):
                SamgukActivity.objects.create(user=self.staff, day=jan.date(), source='column', ref=str(i))
            self.post('eventClaim', 1, 'read')
            self.post('eventClaim', 2, 'read', 400)
        with patch('django.utils.timezone.now', return_value=jan+timedelta(days=7)):
            self.client.force_login(self.staff)
            self.post('eventClaim', 2, 'read', 400)
            for i in range(3):
                SamgukActivity.objects.create(user=self.staff, day=jan.date()+timedelta(days=7), source='column', ref=str(i))
            self.assertEqual(self.post('eventClaim', 2, 'read')['state']['scrolls'], 4)
        s['logs'] = [dict(report=dict(practice=True), ids=list(campaign.rally.BROTHERS),
                          win=True, duel=dict(winner=0))]
        campaign.rally.record_battle(s, jan)
        self.assertNotIn('march', s['rally'])
        s['logs'][0]['report']['practice'] = False
        campaign.rally.record_battle(s, jan-timedelta(seconds=1))
        self.assertNotIn('duels', s['rally'])
        campaign.rally.record_battle(s, jan)
        self.assertTrue(s['rally']['oathWin'])
        self.assertEqual(s['rally']['duels'], 1)

    def test_production(self):
        estate = campaign.fresh(self.staff, 0)['estate']
        campaign.grow(estate, 4999)
        self.assertEqual(estate['stock'][:3], [36]*3)
        campaign.grow(estate, 5000)
        self.assertEqual(estate['stock'][:3], [37]*3)
        campaign.grow(estate, 86400000)
        self.assertEqual(estate['stock'], [48,48,48,120])
        estate['stock'][0] = 0
        campaign.grow(estate, 86404999)
        self.assertEqual(estate['stock'][0],0)

    def test_plan_and_withdrawal(self):
        from common.services.account import withdraw
        from .models import SamgukCampaignEntry

        self.plan.update(pos=[2, 4, 0], captain='jianyong', aim=[0, -1, 2])
        response = self.post('plan')
        self.assertIsNone(response['state'])
        self.assertEqual(self.post()['state']['pos'], [2, 4, 0])
        self.post('fight', 1)
        self.assertTrue(SamgukCampaignEntry.objects.exists())
        withdraw(self.staff)
        self.assertFalse(SamgukCampaign.objects.exists())
        self.assertFalse(SamgukCampaignEntry.objects.exists())

    def test_new_day_requires_new_activity(self):
        yesterday = samguk.game_day() - timedelta(days=1)
        self.post()
        row = SamgukCampaign.objects.get()
        row.state.update(day=yesterday.isoformat(), claimed=[0], points=60)
        row.save()
        SamgukActivity.objects.create(user=self.staff, day=yesterday, source='checkin')
        self.post('claim', value=0, status=400)
        SamgukActivity.objects.create(user=self.staff, day=samguk.game_day(), source='checkin')
        self.assertEqual(self.post('claim', value=0)['state']['points'],120)

    def test_governors_and_bonds(self):
        self.post('appoint', value=['guanyu',None], status=400)
        self.post('appoint', value=['liaohua','liaohua'], status=400)
        e = self.post('appoint', value=['jianyong','liaohua'])['state']['estate']
        self.assertLess(campaign.period(e,3),4000)
        self.assertLess(campaign.period(e,0),5000)
        self.post('bond',1,0,400)
        self.post('fight',1)
        self.post('draw',2)
        self.assertEqual(self.post('bond',3,0)['state']['points'],140)
        self.post('bond',4,0,400)

    def test_friend_consent_aid_and_revocation(self):
        invite = self.other.pk
        campaign.execute(self.other,dict(op='envoy',value='liaohua',revision=0,plan=self.plan))
        SamgukFriend.objects.create(from_user=self.staff,to_user=self.other,status='accepted')
        self.assertEqual(self.post()['result']['cities'],[])
        link = SamgukFriend.objects.create(from_user=self.other,to_user=self.staff,status='accepted')
        self.assertEqual(set(self.post()['result']['cities'][0]['estate']),{'level','plots'})
        self.post('invite',0,invite)
        link.status='blocked'
        link.save()
        self.assertEqual(self.post('fight',1)['state']['logs'][0]['support'],0)
        link.status='accepted'
        link.save()
        self.post('invite',2,invite)
        self.assertGreater(self.post('fight',3)['state']['logs'][0]['support'],0)
        self.post('invite',4,invite,400)

    def test_season_team_and_once_only_prize(self):
        self.post('raid',status=400)
        self.post('join',0,1)
        self.post('join',1,0,400)
        result = self.post('raid',1)
        damage = result['result']['damage']
        self.assertGreater(damage,0)
        self.assertEqual(result['result']['total'],damage)
        self.assertEqual(result['state']['level'],0)
        self.post('raid',2,status=400)
        self.post('prize',2,status=400)
        row = SamgukCampaign.objects.get()
        for i in range(5):
            ally = verified('allied'+str(i))
            campaign.execute(ally,dict(op='join',value=1,revision=0,plan=self.plan))
            campaign.execute(ally,dict(op='raid',revision=1,plan=self.plan))
        self.assertEqual(self.post()['result']['total'],damage*6)
        self.assertEqual(self.post('prize',2)['state']['points'],100)
        self.post('prize',3,status=400)
        row.refresh_from_db()
        row.state['season']='2001-01-01'
        row.save()
        state = self.post()['state']
        self.assertIsNone(state['army'])
        self.assertEqual(state['contribution'],0)

    def test_missions_and_replays(self):
        from .samguk_campaign_battle import STAGES, MISSIONS, START, fight
        from .samguk_story import EPISODES
        self.assertEqual(len(STAGES),len(EPISODES))
        self.assertEqual(len(MISSIONS),len(STAGES))
        chiefs=set()
        for n,(_,enemy,order) in enumerate(STAGES):
            self.assertFalse(set(fight(n, START, 0)["ids"][3:]).intersection(START))
            battle=fight(n, START, (order+2)%3,advise=True)
            self.assertEqual(battle,fight(n, START, (order+2)%3,advise=True))
            self.assertLessEqual(len(battle['frames'])-1,MISSIONS[n][1])
            chiefs.add(battle['duel']['pair'][0])
        self.assertEqual(chiefs,{0,1,2})
        self.assertIn('zhangbao_yt',STAGES[9][1])
        self.assertNotIn('zhangjiao',STAGES[9][1])
        self.assertFalse(set(fight(19,['dongzhuo',*START[:2]],1)['ids'][3:]).intersection(['dongzhuo']))

    def test_six_estate_levels_and_cap(self):
        self.post()
        row = SamgukCampaign.objects.get()
        row.state['estate']['grain']=100000
        row.save()
        for rev in range(5):
            e = self.post('upgrade',rev,3)['state']['estate']
            self.assertEqual(e['level'][3],rev+2)
            self.assertGreater(campaign.period(e,3),0)
        self.post('upgrade',5,3,400)
        campaign.grow(e,e['clock'][3]+86400000)
        self.assertEqual(e['stock'][3],16000)

    def test_duplicate_cards_are_spent_once_per_star(self):
        self.post()
        row = SamgukCampaign.objects.get()
        row.state['recruits']['zhoucang'] = 16
        row.save()
        for level in range(1, 6):
            result = self.post('breakthrough', level-1, 'zhoucang')
            self.assertEqual(result['result']['spent'], level)
            self.assertEqual(result['state']['ranks']['zhoucang'], level)
        self.post('breakthrough', 5, 'zhoucang', 400)
        self.post('breakthrough', 5, 'liaohua', 400)
        self.post('breakthrough', 5, 'guanyu', 400)
        self.post('cast', 5, 0, 400)
        self.post('cast', 5, 1)
        battle = self.post('fight', 6)['state']['logs'][0]
        hits = [h for f in battle['frames'] for h in f['hits'] if h['src']==1 and h.get('skill')]
        self.assertEqual(len(hits), 1)
        self.assertIn(hits[0], battle['frames'][1]['hits'])
        self.assertEqual(battle['frames'][0]['hp'][1], campaign.OFFICERS['zhoucang']['hp'] + 30)

    def test_rare_officers_have_named_arts(self):
        names = [g['artName'] for g in campaign.OFFICERS.values() if g['tier'] >= 3]
        self.assertTrue(all(names))
        self.assertEqual(len(names), len(set(names)))
        self.assertIn('청룡언월', names)
        self.assertIn('팔진도', names)

    def test_strikes_only_involve_survivors_in_animation_order(self):
        eliminated = set()
        order = (0, 3, 1, 4, 2, 5)
        for stage in range(len(campaign.STAGES)):
            for tactic in range(3):
                frames = campaign.fight(stage, self.plan['team'], tactic, aims=[0]*3)['frames']
                hp = frames[0]['hp'].copy()
                for frame in frames[1:]:
                    self.assertTrue(frame['hits'])
                    last = -1
                    for hit in frame['hits']:
                        src, dst = hit['src'], hit['dst']
                        self.assertGreater(order.index(src), last)
                        last = order.index(src)
                        self.assertGreater(hp[src], 0)
                        self.assertGreater(hp[dst], 0)
                        self.assertNotEqual(src // 3, dst // 3)
                        hp[dst] = max(0, hp[dst] - hit['damage'])
                    self.assertEqual(hp, frame['hp'])
                for side in (0, 1):
                    if not any(hp[side*3:side*3+3]):
                        eliminated.add(side)
        self.assertEqual(eliminated, {0, 1})

    def test_feedback_paid_once_and_not_copied_into_game_records(self):
        from common.models import SiteFeedback
        text = '손상향의 전법이 좋아요.\n다시 보고 싶어요.'
        data = self.post('feedback', 0, text)
        self.assertEqual(data['state']['points'], 300)
        self.assertTrue(data['state']['feedbackRewarded'])
        self.assertNotIn(text, str(data))
        saved = SiteFeedback.objects.get(user=self.staff)
        self.assertEqual((saved.page, saved.source, saved.text), ('samguk_home', 'game', text))
        entry = SamgukCampaign.objects.get().entries.get()
        self.assertEqual((entry.delta, entry.result), (300, {'reward': 300}))
        self.post('feedback', 0, text, 409)
        self.post('feedback', 1, text, 400)
        with patch('community.samguk_campaign.timezone.now', return_value=timezone.now()+timedelta(days=1)):
            again = self.post('feedback', 1, '객잔이 재미있어요.')
        self.assertEqual(again['result']['reward'], 0)
        self.assertEqual(again['state']['points'], 300)
        self.assertEqual(SiteFeedback.objects.filter(user=self.staff).count(), 2)

    def test_invalid_or_throttled_feedback_cannot_earn_points(self):
        from common.models import SiteFeedback
        for value in (None, {}, '   ', '가', '\u200b\u200b', '가'*201, '가나\x00'):
            self.post('feedback', 0, value, 400)
        with patch('common.feedback._over_limit', return_value=True):
            self.post('feedback', 0, '게임 의견', 429)
        self.assertFalse(SiteFeedback.objects.filter(user=self.staff).exists())
        self.assertEqual(self.post()['state']['points'], 0)

    def test_recommendations_share_daily_limit_and_do_not_fight(self):
        self.post()
        self.plan['pos'] = [5,4,3]
        for i in range(3):
            self.plan['stage'] = i + 1
            data = self.post('recommend', i, 'stage' if i < 2 else 'raid')
            self.assertEqual(data['result']['remaining'], 2-i)
            state = data['state']
            self.assertEqual(state['recommendations'], i+1)
            self.assertEqual(state['logs'], [])
            self.assertEqual(len(set(state['pos'])), 3)
            self.assertTrue(set(state['team']) <= set(state['owned']))
            self.assertEqual(state['estate']['stock'][:3], [36]*3)
        self.post('recommend', 2, 'stage', 409)
        self.plan['stage'] = 7
        self.assertIn('reason', self.post('recommend', 3, 'stage')['result'])
        self.plan['stage'] = 1
        self.assertTrue(self.post('recommend', 4, 'stage')['result']['free'])
        with patch('community.samguk_campaign.timezone.now', return_value=timezone.now()+timedelta(days=1)):
            self.assertEqual(self.post('recommend', 5, 'stage')['result']['remaining'], 2)

    def test_unchanged_and_undone_recommendations_are_free(self):
        data = self.post('recommend', 0, 'stage')
        self.assertFalse(data['result']['changed'])
        self.assertEqual(data['state']['recommendations'], 0)
        self.plan['stage'] = 9
        original = self.plan.copy()
        data = self.post('recommend', 1, 'stage')
        for field in ('team', 'pos', 'aim', 't', 'captain'):
            self.plan[field] = data['state'][field]
        self.assertTrue(self.post('recommend', 2, 'stage')['result']['free'])
        restored = self.post('recommend', 3, 'stage', plan=original)
        self.assertTrue(restored['result']['changed'])
        self.assertEqual(restored['state']['recommendations'], 1)

    def test_card_rewards_follow_first_clears_and_do_not_grant_stamps(self):
        self.post('card', 0, 'zhoucang', 400)
        self.post()
        row = SamgukCampaign.objects.get()
        row.state['level'] = 3
        row.save()
        self.post('card', 0, 'guanyu', 400)
        state = self.post('card', 0, 'zhoucang')['state']
        self.assertEqual((state['stamps'], state['points'], state['recruits']['zhoucang']), (0, 0, 2))
        self.post('card', 0, 'zhoucang', 409)
        self.post('card', 1, 'jianyong', 400)
        self.post('breakthrough', 1, 'zhoucang')
        row.refresh_from_db()
        row.state['level'] = 20
        row.save()
        for rev in range(2, 6):
            self.post('card', rev, 'liaohua')
        self.post('card', 6, 'liaohua', 400)

    def test_no_recommendation_charge_when_out_of_troops(self):
        self.post()
        row = SamgukCampaign.objects.get()
        row.state['estate']['stock'][:3] = [0]*3
        row.save()
        data = self.post('recommend', 0, 'stage')
        self.assertIn('reason', data['result'])
        self.assertEqual(data['state']['recommendations'], 0)

    def test_advice_changes_actual_result(self):
        self.plan['stage']=9
        first=self.post('fight')['state']['logs'][0]
        self.assertFalse(first['win'])
        review=first['review']
        self.plan[review['key']]=review['value']
        second=self.post('fight',1)['state']['logs'][0]
        self.assertTrue(second['win'])
        self.assertTrue(second['report']['practice'])
        self.assertEqual(self.post()['state']['points'],0)

    def test_second_chapter_progress(self):
        self.post()
        row=SamgukCampaign.objects.get()
        row.state['level']=10
        row.save()
        self.plan.update(stage=10,t=2)
        state=self.post('fight')['state']
        self.assertEqual(state['level'],11)
        self.assertIn('10-4',state['scenes'])
        self.assertEqual(state['points'],20)

    @override_settings(SAMGUK_CHAPTER_LIMIT=3, SAMGUK_BATTLE_V8=True)
    def test_unlock_practice_and_final_replay(self):
        self.post()
        self.plan['stage'] = 10
        self.post('fight', status=400)
        row = SamgukCampaign.objects.get(user=self.staff)
        team = ['guanyu','caocao','zhaoyun']
        row.state.update(level=9, owned=team)
        row.save()
        self.plan.update(stage=9,team=team,t=1)
        s = self.post('fight')['state']
        self.assertEqual(s['level'],10)
        self.assertEqual(s['boss']['version'],8)
        self.assertEqual(self.post('final',1,'1')['result']['replay'],s['boss'])
        self.plan['stage'] = 19
        self.assertEqual(self.post('fight',1)['state']['tally'],s['tally'])
        self.plan['stage'] = 20
        self.post('fight',2,status=400)
        row.refresh_from_db()
        row.state.update(level=20)
        row.save()
        with self.settings(SAMGUK_CHAPTER_LIMIT=2):
            self.post('fight',2,status=400)
        from .samguk_strategy import ORDERS, preset
        self.plan.update(t=(campaign.STAGES[20][2]+1)%3, aim=[-1]*3)
        self.post('fight',2,status=400)
        pos, aim, cast = preset(ORDERS[20][0])
        self.plan.update(pos=pos, aim=aim, t=(campaign.STAGES[20][2]+2)%3)
        self.post('cast',2,cast)
        self.assertTrue(self.post('fight',3)['state']['logs'][0]['ordersMet'])
        self.client.force_login(verified('other-campaign-reviewer', is_staff=True))
        self.post('final',value='1',status=400)

    @override_settings(SAMGUK_SKILLS_V9=True,SAMGUK_CAMPAIGN_ENABLED=True,SAMGUK_WORLD_ENABLED=False)
    def test_duel_training_account_and_cost(self):
        from .samguk_duel import COST, NAMES
        self.post()
        k,other=self.plan['team'][:2]
        self.post('duelRoll',0,[k,0],status=400)
        row=SamgukCampaign.objects.get(user=self.staff)
        row.state['points']=COST*14
        row.save()
        self.post('duelRoll',0,['guanyu',0],status=400)
        self.post('duelEquip',0,[k,NAMES[0]],status=400)
        first=self.post('duelRoll',0,[k,0])['result']['skill']
        self.post('duelRoll',0,[k,0],status=409)
        self.post('duelRoll',1,[k,0],status=400)
        self.post('duelEquip',1,[other,first],status=400)
        for i in range(1,13):
            state=self.post('duelRoll',i,[k,i])['state']
        self.assertEqual(set(state['duelBook'][k]),set(NAMES))
        self.assertEqual(state['duelGear'][k],first)
        self.post('duelRoll',13,[k,13],status=400)
        chosen=state['duelBook'][k][-1]
        self.post('duelEquip',13,[k,chosen])
        state=self.post()['state']
        self.assertEqual(state['points'],COST)
        self.assertEqual(state['duelGear'][k],chosen)
        self.plan['captain']=k
        a=self.post('fight',14)['state']['logs'][0]
        self.assertEqual(a['duel']['gear'][0],chosen)
        self.assertNotIn(k,self.post('duelEquip',15,[k,None])['state']['duelGear'])

    def test_legacy_grants_after_first_sync(self):
        from .models import SamgukLegend
        s = self.post()['state']
        self.assertNotIn('milu',s['owned'])
        SamgukLegend.objects.create(user=self.staff,series='milu',recruited_at=timezone.localdate())
        for _ in range(2):
            s = self.post()['state']
            self.assertTrue(s['legends']['milu']['recruited'])
            self.assertEqual(s['points'],0)
            for code in ('milu','yuyu'):
                self.assertEqual(s['owned'].count(code),1)
                self.assertEqual(s['recruits'][code],1)
        self.post('legend',value='milu',status=400)
        self.plan['target']='kenshin'
        self.post('plan',status=400)

    def test_complete_campaign_with_starting_roster(self):
        # Advance the test clock between sorties so production replenishes each troop type.
        now = timezone.now()
        for n,(_,_,opponent) in enumerate(campaign.STAGES[:20]):
            self.plan.update(stage=n,t=(opponent+2)%3,pos=[0,2,4],aim=[-1]*3,captain=None)
            preview=campaign.fight(n,self.plan['team'],self.plan['t'],advise=True)
            if not preview['win']:
                tip=preview['review']
                self.plan[tip['key']]=tip['value']
            with patch('community.samguk_campaign.timezone.now',return_value=now+timedelta(minutes=5*n)):
                state=self.post('fight',n)['state']
            self.assertEqual(state['level'],n+1)
        self.assertEqual(state['points'],sum(map(campaign.reward_for, range(20))))
        self.assertEqual(len(state['logs']),20)
        self.assertEqual(len(state['scenes']),40)
        self.assertEqual(state['boss']['stage'],9)
        self.assertEqual(state['finale']['stage'],19)


class CampaignFirstVisitTests(TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_simultaneous_first_visits_share_one_campaign(self):
        user = verified('parallel-first-visit')
        workers = 8
        gate = Barrier(workers, timeout=15)

        def first_visit(_):
            try:
                connection.ensure_connection()
                gate.wait()
                return campaign.execute(user, {'op': 'sync'})
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=workers) as executor:
            replies = list(executor.map(first_visit, range(workers)))
        row = SamgukCampaign.objects.get(user=user)
        self.assertFalse(row.entries.exists())
        for reply in replies:
            self.assertEqual(reply['revision'], 0)
            self.assertEqual(reply['state']['owned'], campaign.START)
            self.assertEqual(reply['state']['estate']['clock'], row.state['estate']['clock'])
