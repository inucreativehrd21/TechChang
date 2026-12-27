"""회원 전역: 접근과 화면, 명령 검증, 보상, 전투 뒤처리. 다른 회원의 상태와 섞이지 않는지 봐요."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from io import StringIO
import json
import re
from threading import Barrier
from unittest.mock import patch

from django.conf import settings
from django.core.cache import caches
from django.core.management import call_command
from django.db import connection, connections
from django.test import Client, TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from . import samguk, samguk_campaign as campaign, samguk_campaign_battle as battle, samguk_estate as estate, samguk_growth as growth
from .models import SamgukActivity, SamgukCampaign, SamgukCodex, SamgukFriend
from .test_samguk import verified


def later(**delta):
    return patch('django.utils.timezone.now', return_value=timezone.now()+timedelta(**delta))


@override_settings(SAMGUK_CAMPAIGN_ENABLED=False, GAME_CONTROLS_USE_DB=False, SAMGUK_ENABLED=True, SAMGUK_CHAPTER_LIMIT=20,
                   CACHES={alias: {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
                                   'LOCATION': 'campaign-tests-' + alias} for alias in settings.CACHES})
class CampaignCase(TestCase):
    """운영자 한 명의 전역. 공개 스위치가 꺼져 있어도 운영자는 먼저 해 볼 수 있어요."""
    def setUp(self):
        for store in caches.all():                              # 요청 횟수 집계를 시험마다 비워요
            store.clear()
        self.client.defaults['HTTP_USER_AGENT'] = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/140.0'
        self.staff = verified('campaignstaff', is_staff=True)
        self.other = verified('campaignmember')
        self.path = reverse('community:samguk_campaign_command')
        self.home = reverse('community:samguk_campaign')
        self.login(self.staff)

    def login(self, user):
        self.user = user
        self.client.force_login(user)

    def post(self, op='sync', value=None, status=200, rev=None, **extra):
        """rev 를 비우면 저장된 처리 번호로 보내요."""
        if rev is None:
            rev = SamgukCampaign.objects.filter(user=self.user).values_list('revision', flat=True).first() or 0
        response = self.client.post(self.path, dict(op=op, revision=rev, value=value, **extra), content_type='application/json')
        self.assertEqual(response.status_code, status, response.content.decode()[:250])
        return response.json() if status != 404 else None

    @property
    def row(self):
        return SamgukCampaign.objects.get(user=self.user)

    def edit(self, **changes):
        """저장된 상태를 바로 고쳐 시험할 자리를 만들어요. 영지는 estate={...} 에 적은 것만 바꿔요."""
        row = self.row
        row.state['estate'].update(changes.pop('estate', {}))
        row.state.update(changes)
        row.save()
        return row.state

    def army(self, n):
        self.edit(estate=dict(army=dict(n=n, at=int(timezone.now().timestamp()*1000))))


class ShellTests(CampaignCase):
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
        for agent, base in (('desktop', 'base.html'), ('Mozilla/5.0 (iPhone) Mobile', 'base_mobile.html')):
            html = csrf.get(self.home, HTTP_USER_AGENT=agent)
            self.assertTemplateUsed(html, base)
            self.assertContains(html, 'id="realm"', count=1)
            self.assertContains(html, 'csrfmiddlewaretoken')
            self.assertIn('no-store', html['Cache-Control'])
        self.login(self.other)
        self.assertEqual(self.client.get(self.home).status_code, 404)
        self.assertEqual(self.client.get(reverse('community:samguk_campaign_rules', args=['x'])).status_code, 404)
        self.post(status=404)
        with self.settings(SAMGUK_CAMPAIGN_ENABLED=True):
            self.post()

    def test_module_addresses_carry_a_version(self):
        """정적 파일은 1년 동안 간직되니, 모듈끼리 부르는 주소도 빠짐없이 버전이 붙어야 해요."""
        from .views.samguk_campaign_views import first_scripts, scripts
        table, static = scripts(), settings.BASE_DIR/'static'
        self.assertTrue(all(url.endswith(f'?v={settings.SAMGUK_CODE_VERSION}') for url in table.values()))
        # 첫 화면이 쓰는 모듈은 미리 받고, 나중에 여는 화면은 미리 받지 않아요.
        first = first_scripts()
        self.assertLessEqual({table[settings.STATIC_URL+f'samguk/{name}.js'] for name in ('realm/main', 'realm/core', 'field/player', 'field/styles')}, set(first))
        self.assertLessEqual(set(first), set(table.values()))
        self.assertNotIn(table[settings.STATIC_URL+'samguk/realm/war.js'], first)
        self.login(self.staff)
        page = self.client.get(self.home).content.decode()
        self.assertLess(page.index('type="importmap"'), page.index('rel="modulepreload"'))
        self.assertEqual(page.count('rel="modulepreload"'), len(first))
        called = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*)['"](\.[^'"]+)['"]""")
        for folder in ('realm', 'field'):
            for path in (static/'samguk'/folder).glob('*.js'):
                for name in called.findall(path.read_text(encoding='utf-8')):
                    target = (path.parent/name).resolve().relative_to(static.resolve()).as_posix()
                    self.assertIn(settings.STATIC_URL+target, table, f'{path.name} → {name}')

    def test_rulebook(self):
        from .views.samguk_campaign_views import rulebook
        tag, body = rulebook()
        address = lambda t: self.client.get(reverse('community:samguk_campaign_rules', args=[t]))
        self.assertIn('immutable', address(tag)['Cache-Control'])
        self.assertIn('no-store', address('old')['Cache-Control'])
        book = json.loads(body)
        self.assertEqual((len(book['roster']), len(book['stages'])), (len(battle.OFFICERS), 200))
        # 돌격 병과의 번호는 0이에요. 빈 값으로 보고 빠뜨리면 화면이 병과를 그리지 못해요.
        self.assertEqual({g['troop'] for g in book['roster'].values()}, set(range(6)))
        self.assertEqual(book['roster']['guanyu']['passive'][0], '오관참장')
        for key in ('foes', 'arts', 'kinds', 'growth', 'estate', 'quests', 'duelSkills', 'bonds', 'places', 'cardStages'):
            self.assertTrue(book[key], key)

    @override_settings(GAME_CONTROLS_USE_DB=True, SAMGUK_WORLD_ENABLED=False)
    def test_admin_switches_keep_progress(self):
        from common.models import GameControlState
        from .models import SamgukFort
        self.login(self.other)
        switches = dict(SAMGUK_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=False, SAMGUK_WORLD_ENABLED=True)
        state = GameControlState.objects.create(pk=1, overrides=switches)
        self.assertEqual(self.client.get(self.home).status_code, 404)
        self.post(status=404)
        self.assertFalse(SamgukCampaign.objects.exists())
        switches['SAMGUK_CAMPAIGN_ENABLED'] = True
        state.save()
        fort = self.post()['result']['fort']
        self.post('fight')
        switches['SAMGUK_WORLD_ENABLED'] = False
        state.save()
        self.assertNotIn('fort', self.post()['result'])
        self.post('world', {'action': 'map'}, 400)
        self.assertEqual(self.client.get(reverse('community:samguk_campaign_chat')).status_code, 404)
        switches['SAMGUK_WORLD_ENABLED'] = True
        state.save()
        again = self.post()
        self.assertEqual(len(again['state']['logs']), 1)
        self.assertEqual(again['result']['fort']['id'], fort['id'])
        self.assertEqual(SamgukFort.objects.count(), 1)


class AccountTests(CampaignCase):
    @override_settings(SAMGUK_CAMPAIGN_ENABLED=True, SAMGUK_WORLD_ENABLED=True)
    def test_first_visit(self):
        from .models import SamgukFort, SamgukGateRun, SamgukSiege
        self.login(self.other)
        self.assertEqual(self.client.get(self.home).status_code, 200)
        self.assertFalse(SamgukCampaign.objects.exists())
        first = self.post()
        s = first['state']
        self.assertEqual(first['revision'], 0)
        self.assertEqual((s['level'], s['stage'], s['points'], s['count'], s['stamps']), (0, 0, 0, 0, 0))
        self.assertEqual(s['team'], campaign.START)
        self.assertEqual(s['owned'], s['team'])
        self.assertTrue(s['first'])
        self.assertFalse(s['logs'] or s['scenes'] or s['history'] or s['cards'] or s['limits'] or s['exp'])
        # 빈 부지에 본채 하나로 시작해요.
        self.assertEqual([(b['k'], b['l']) for b in s['estate']['b']], [('hall', 1)])
        self.assertEqual(s['estate']['walls'], [0]*estate.WALLS)
        self.assertEqual((s['estate']['grain'], s['estate']['army']['n']), (estate.GRAIN_START, estate.army_cap(s['estate'])))
        fort = first['result']['fort']
        self.assertFalse(fort['active'] or fort['shield'] or fort['pending'] or fort['honor'])
        self.assertEqual(self.post()['result']['fort']['id'], fort['id'])
        self.assertFalse(SamgukFort.objects.get().defense)
        self.assertFalse(SamgukSiege.objects.exists() or SamgukGateRun.objects.exists())
        self.assertFalse(self.row.entries.exists())

    def test_import_once_and_isolation(self):
        for code, count in [('guanyu', 3), ('caocao', 0), ('unknown', 2)]:
            SamgukCodex.objects.create(user=self.staff, general=code, times_recruited=count)
        s = self.post()['state']
        self.assertEqual(s['recruits']['guanyu'], 3)
        self.assertIn('caocao', s['seen'])
        self.assertNotIn('caocao', s['owned'])
        self.assertNotIn('unknown', s['seen'])
        self.assertNotIn('guanyu', campaign.execute(self.other, {'op': 'sync'})['state']['owned'])
        self.assertEqual(self.post()['state']['recruits'], s['recruits'])
        self.assertEqual(self.post('showcase', 'guanyu')['state']['display'], 'guanyu')
        self.post('showcase', 'caocao', 400)

    def test_invalid_commands(self):
        self.post()
        good = dict(team=campaign.START, types=[0, 1, 2], men=[1500]*3, t=0, captain=None)
        for field, value in [('team', ['guanyu', 'zhangfei', 'liubei']), ('team', ['liaohua']*3), ('team', [[], {}, None]),
                             ('types', [0, 1, 3]), ('types', [0, 1, True]), ('men', [1500, 1500, 1550]), ('men', [200, 2000, 2300]),
                             ('men', [100, 100, -100]), ('t', 3), ('t', False), ('captain', 'lubu'), ('stage', 10), ('stage', -1),
                             ('target', 'liaohua'), ('estate', {})]:
            with self.subTest(field=field, value=value):
                self.post('plan', plan={**good, field: value}, status=400)
        self.post('plan', plan=[], status=400)
        for op, value in [
                ('fight', 'win'), ('nothing', None), (None, None), ('build', 'farm'), ('build', ['hall', 0, 0]), ('build', ['farm', 7, 6]),
                ('build', ['farm', '0', 0]), ('build', ['clinic', 0, 0]), ('raise', True), ('raise', 9), ('wall', 12), ('wall', 'x'),
                ('move', [1, 99, 99]), ('move', [1, 0]), ('remove', 1), ('collect', None), ('levy', 50), ('levy', -100), ('levy', True),
                ('train', [0, 'liaohua']), ('appoint', [['liaohua'], None]), ('promote', 'liaohua'), ('limit', 'liaohua'), ('mission', None),
                ('mission', 7), ('join', 3), ('prize', None), ('raid', None), ('redeem', 'guanyu'), ('redeem', None), ('showcase', 'liaohua'),
                ('bond', 99), ('card', None), ('duelRoll', 'x'), ('duelEquip', ['liaohua', 'x']), ('legend', 'nope'), ('legend', 'yuji'),
                ('side', 'yuji'), ('rumor', 'yuji'), ('passUse', ['lol', None]), ('passUse', ['brothers', []]), ('eventClaim', None),
                ('envoy', 3), ('invite', 5), ('replay', 'x'), ('replay', 3), ('suggest', None), ('savePreset', None), ('hero', None)]:
            with self.subTest(op=op, value=value):
                self.post(op, value, 400)
        self.post('fight', status=400, points=500)              # 화면이 결과를 적어 보낼 수 없어요
        self.post('fight', rev=5, status=409)
        self.assertEqual(self.row.revision, 0)
        self.assertFalse(self.row.entries.exists())
        for body, kind in (('x', 'text/plain'), ('['*3000, 'application/json'), ('[]', 'application/json'), ('{"op":"'+'x'*5000+'"}', 'application/json')):
            self.assertEqual(self.client.post(self.path, body, content_type=kind).status_code, 400)

    def test_presets_keep_their_own_formation(self):
        self.post()
        plans = [dict(team=campaign.START[i:]+campaign.START[:i], types=[i, 1, 2], men=[2000, 1500, 1000], t=i,
                      captain=campaign.START[i]) for i in range(3)]
        for i, plan in enumerate(plans):
            self.post('savePreset', i, plan=plan)
        self.post('savePreset', 3, 400)
        self.post('savePreset', True, 400)
        self.assertEqual(self.post()['state']['presets'], {str(i): plan for i, plan in enumerate(plans)})

    def test_plan_is_kept_and_withdrawal_erases_everything(self):
        from common.services.account import withdraw
        from .models import SamgukCampaignEntry
        self.post()
        self.assertIsNone(self.post('plan', plan=dict(types=[2, 0, 1], captain='jianyong'))['state'])
        s = self.post()['state']
        self.assertEqual((s['types'], s['captain']), ([2, 0, 1], 'jianyong'))
        self.post('fight')
        self.assertTrue(SamgukCampaignEntry.objects.exists())
        withdraw(self.staff)
        self.assertFalse(SamgukCampaign.objects.exists())
        self.assertFalse(SamgukCampaignEntry.objects.exists())

    def test_legacy_grants_after_first_sync(self):
        from .models import SamgukLegend
        self.assertNotIn('milu', self.post()['state']['owned'])
        SamgukLegend.objects.create(user=self.staff, series='milu', recruited_at=timezone.localdate())
        for _ in range(2):
            s = self.post()['state']
            self.assertTrue(s['legends']['milu']['recruited'])
            self.assertEqual(s['points'], 0)
            for code in ('milu', 'yuyu'):
                self.assertEqual(s['owned'].count(code), 1)
                self.assertEqual(s['recruits'][code], 1)
        self.post('legend', 'milu', 400)
        self.post('plan', plan=dict(target='kenshin'), status=400)


class MissionTests(CampaignCase):
    def act(self, source, ref='', day=None, user=None):
        SamgukActivity.objects.create(user=user or self.staff, source=source, ref=ref, day=day or samguk.game_day())

    def test_site_activity_pays_by_itself_once(self):
        self.assertEqual(self.post()['state']['points'], 0)
        self.act('checkin')
        data = self.post()
        self.assertEqual((data['state']['points'], data['revision']), (60, 1))
        self.assertEqual([row['done'] for row in data['missions']['site']], [True, False, False, False])
        for source, ref in (('column', '1'), ('column', '2'), ('column', '3'), ('comment', 'c1'), ('comment', 'c2')):
            self.act(source, ref)
        self.assertEqual(self.post()['state']['points'], 160)
        self.assertEqual(self.post()['state']['points'], 160)
        self.assertEqual(list(self.row.entries.order_by('revision').values_list('action', 'delta')), [('claim', 60), ('claim', 100)])

    def test_missed_days_are_paid_for_a_week_but_never_before_the_start(self):
        today = samguk.game_day()
        self.post()
        self.edit(siteFrom=(today-timedelta(days=30)).isoformat())
        for back in (1, 6, 7):
            self.act('checkin', day=today-timedelta(days=back))
        self.assertEqual(self.post()['state']['points'], 120)
        campaign.execute(self.other, {'op': 'sync'})
        self.act('checkin', day=today-timedelta(days=1), user=self.other)
        self.assertEqual(campaign.execute(self.other, {'op': 'sync'})['state']['points'], 0)

    def test_column_answer_reaches_the_game(self):
        """칼럼에 단 답변이 미션까지 이어지는지 실제 글로 확인해요."""
        from .models import Answer, Category, Question
        column = Question.objects.create(author=self.other, category=Category.objects.create(name='칼럼'),
                                        subject='글', content='본문', create_date=timezone.now())
        self.post()
        Answer.objects.create(question=column, author=self.staff, content='좋네요', create_date=timezone.now())
        self.assertEqual(self.post()['state']['points'], 0)     # 다섯 글자부터 세요
        Answer.objects.create(question=column, author=self.staff, content='잘 읽었어요', create_date=timezone.now())
        data = self.post()
        self.assertEqual(data['state']['points'], 20)
        self.assertEqual(data['missions']['site'][3], dict(label='댓글이나 답변 남기기(5자 이상)', points=20, done=True))

    def test_game_missions_count_actions_and_pay_points(self):
        self.post()
        self.post('fight', 'practice')
        self.assertEqual(self.post()['missions']['game'][0]['have'], 0)     # 연습은 세지 않아요
        self.edit(daily=dict(fight=3, arena=1, train=1, collect=1, guest=1))
        self.assertTrue(all(row['ready'] for row in self.post()['missions']['game']))
        self.assertEqual(self.post('mission', 'fight')['state']['points'], 20)
        self.post('mission', 'fight', 400)
        data = self.post('mission')
        self.assertEqual(data['state']['points'], sum(row[2] for row in campaign.missions.GAME)+campaign.missions.ALL)
        self.assertTrue(all(row['done'] for row in data['missions']['game']))
        self.post('mission', status=400)
        with later(days=1):
            self.assertFalse(any(row['done'] or row['have'] for row in self.post()['missions']['game']))


class InnTests(CampaignCase):
    def test_scroll_hero_and_grant(self):
        self.post()
        self.post('draw', 'scroll', 400)
        self.assertTrue(campaign.grant(self.staff, scrolls=1, heroes=1, reason='test'))
        self.assertFalse(campaign.grant(self.other, scrolls=1))
        self.post('draw', 'scroll', 409, rev=0)
        s = self.post('draw')['state']
        self.assertEqual((s['scrolls'], s['points'], s['owned'][-1]), (1, 0, 'luzhi'))
        self.post('draw', 'gold', 400)
        hero = self.post('hero')
        self.assertGreaterEqual(campaign.OFFICERS[hero['result']['code']]['tier'], 3)
        self.assertFalse(hero['result']['dup'])
        self.assertEqual(hero['state']['heroes'], 0)
        self.assertEqual(list(self.row.entries.values_list('action', flat=True).order_by('revision')), ['grant', 'draw', 'hero'])
        self.edit(owned=[*dict.fromkeys(hero['state']['owned']+campaign.POOL[3]+campaign.POOL[4])], heroes=1)
        self.post('hero', status=400)
        self.assertEqual(self.row.state['heroes'], 1)
        only = campaign.POOL[3][0]
        for _ in range(20):
            self.assertEqual(campaign.hero_pick({'owned': campaign.POOL[3][1:]+campaign.POOL[4]}), only)

    def test_grant_command(self):
        self.post()
        call_command('samguk_grant', '--scrolls', '2', '--all', '--reason', 'x', '--dry-run', stdout=StringIO())
        self.assertEqual(self.row.state['scrolls'], 0)
        call_command('samguk_grant', '--heroes', '1', '--user', 'campaignstaff', '--reason', 'x', stdout=StringIO())
        self.assertEqual(self.row.state['heroes'], 1)

    def test_pity_brings_the_chosen_officer(self):
        self.post()
        self.edit(points=100, count=29, first=False)
        self.assertEqual(self.post('draw')['result']['code'], 'guanyu')
        s = self.post()['state']
        self.assertEqual((s['count'], s['points']), (0, 0))
        self.post('draw', status=400)

    def test_ten_draws_are_one_transaction_with_free_tutorial_and_pity(self):
        self.post()
        self.edit(scrolls=9, points=999, count=28)
        self.post('drawTen', 'scroll', 400)
        self.post('drawTen', status=400)
        self.assertTrue(self.row.state['first'])
        self.edit(scrolls=10, points=1000)
        same = campaign.POOL[1][0]
        with patch.object(campaign.secrets, 'randbelow', return_value=0), patch.object(campaign.secrets, 'choice', return_value=same):
            batch = self.post('drawTen', 'scroll')
            cards = batch['result']['cards']
            self.assertEqual((batch['result']['bonus']['code'], len(cards), cards[1]['code']), ('luzhi', 10, 'guanyu'))
            self.assertTrue(cards[2]['dup'])
            self.assertEqual((batch['state']['count'], batch['state']['scrolls']), (8, 0))
            self.assertEqual(batch['state']['cards'], {same: sum(card['dup'] for card in cards)})
            self.post('drawTen', 'scroll', 409, rev=0)
            self.assertEqual(self.post('drawTen')['state']['points'], 0)
            self.assertEqual(self.row.entries.filter(action='drawTen').count(), 2)

    def test_recent_recruits_from_entries(self):
        self.post()
        campaign.grant(self.staff, scrolls=20)
        now = timezone.now()
        with patch('django.utils.timezone.now', return_value=now):
            first = self.post('drawTen', 'scroll')
        recent = self.post('recent')
        self.assertEqual(recent['revision'], 2)
        items = recent['result']['items']
        self.assertEqual([item['code'] for item in items], first['state']['history'])
        self.assertEqual(items[-1], dict(code='luzhi', at=int(now.timestamp()*1000)))
        second = self.post('drawTen', 'scroll')
        items = self.post('recent')['result']['items']
        self.assertEqual(len(items), 20)
        self.assertEqual([item['code'] for item in items], second['state']['history'])

    def test_hidden_officers_never_come_from_the_inn(self):
        from .samguk_legends import HIDDEN
        found = {code for tier in campaign.POOL.values() for code in tier}
        self.assertEqual(found, set(campaign.OFFICERS)-set(HIDDEN))
        for code in HIDDEN:
            with self.assertRaises(samguk.GameError):
                campaign.obtain(dict(owned=[], stamps=5), code)

    def test_bonds_pay_once(self):
        self.post()
        self.post('bond', 0, 400)
        self.post('draw')
        self.assertEqual(self.post('bond', 0)['state']['points'], battle.BONDS[0][2])
        self.post('bond', 0, 400)


class EventTests(CampaignCase):
    def test_seven_days_of_attendance(self):
        def at(day, hour=0, minute=0):
            return patch('django.utils.timezone.now', return_value=timezone.make_aware(datetime(2026, 12, day, hour, minute)))
        with at(22, 23, 50):
            self.assertEqual(self.post()['state']['welcome'], {'claimed': 0, 'last': None})
            self.assertEqual(self.post('eventClaim', 'daily')['state']['scrolls'], 10)
            self.post('eventClaim', 'daily', 400)
        with at(23, 0, 1):
            self.post('eventClaim', 'daily')
        for day in (28, 29, 30, 31):                            # 며칠 비워도 이어서 받아요
            with at(day, 9):
                self.post('eventClaim', 'daily')
        with at(31, 23, 59):
            self.post('eventClaim', 'daily', 400)
        with patch('django.utils.timezone.now', return_value=timezone.make_aware(datetime(2027, 1, 1))):
            s = self.post('eventClaim', 'daily')['state']
            self.assertEqual((s['welcome']['claimed'], s['scrolls'], s['heroes'], s['lessons'], s['unseen']), (7, 40, 1, 5, 1))
            self.post('eventClaim', 'daily', 400)

    def test_rally_full_budget_and_report(self):
        from .models import SamgukArena, SamgukArenaMatch, SamgukFort
        jan = campaign.rally.LAUNCH
        self.post()
        fort, _ = SamgukFort.objects.get_or_create(campaign=self.row)
        arena, _ = SamgukArena.objects.get_or_create(fort=fort, mode=0)
        SamgukArenaMatch.objects.create(attacker=arena, created=jan, day=jan.date(), nonce='one', win=False, delta=0, battle={})
        s = self.edit(level=20, owned=[*dict.fromkeys([*campaign.START, *campaign.OFFICERS])][:20], limits={'luzhi': 1},
                      duelBook={'luzhi': ['a', 'b', 'c']})
        for n in range(7, 0, -1):
            campaign.rally.claim(s, self.staff, jan-timedelta(days=n), 'all')
        self.assertEqual(s['scrolls'], 60)
        self.edit(**s)
        with patch('django.utils.timezone.now', return_value=jan):
            data = self.post('eventClaim', 'all')
            self.assertEqual(data['result']['events']['total'], 100)
            self.assertEqual(data['state']['scrolls'], 110)     # 축제 10장은 별도
            self.post('passUse', ['brothers', 'guanyu'])
            self.post('eventClaim', 'daily', 400)
        with patch('django.utils.timezone.now', return_value=jan+timedelta(days=1)):
            self.post('drawTen', 'scroll')
        with patch('django.utils.timezone.now', return_value=jan+timedelta(days=8)):
            output = StringIO()
            call_command('samguk_event_report', '--since', '2027-01-01', '--until', '2027-01-01', stdout=output)
            self.assertEqual(output.getvalue().splitlines()[1], '2027-01-01,1,1,0,0,0,0,1,0,1,0,0,0,0,0,1,0')

    def test_rally_launch_and_legacy_credit(self):
        jan = campaign.rally.LAUNCH
        self.post()
        self.edit(scrolls=0, level=10, welcome=dict(claimed=7, last='2026-12-29'))
        with patch('django.utils.timezone.now', return_value=jan-timedelta(seconds=1)):
            self.post('eventClaim', 'meet', 400)
            data = self.post('eventClaim', 'all')
            self.assertEqual(data['result']['events']['total'], 60)
            self.assertEqual((data['state']['scrolls'], data['state']['heroes'], data['state']['unseen']), (30, 1, 1))
            self.post('eventClaim', 'all', 400)
            self.post('passUse', ['selectors', 'zhurong'], 400)
            self.post('passUse', ['selectors', 'guanyu'])
            self.post('passUse', ['selectors', 'guanyu'], 400)
        with patch('django.utils.timezone.now', return_value=jan):
            data = self.post('eventClaim', 'all')
            self.assertEqual((data['state']['scrolls'], data['state']['brothers']), (50, 1))
            self.post('eventClaim', 'all', 409, rev=2)
            self.post('passUse', ['brothers', 'lubu'], 400)
            self.post('passUse', ['brothers', 'liubei'])
            self.post('passUse', ['unseen', 'lubu'], 400)
            self.assertFalse(self.post('passUse', ['unseen', None])['result']['dup'])
            self.post('eventClaim', 'newYear', 400)
        with patch('django.utils.timezone.now', return_value=campaign.rally.END):
            self.login(self.staff)
            groups = {row['group'] for row in self.post('events')['result']['events']['rows']}
            self.assertNotIn('festival', groups)
            self.assertIn('oath', groups)

    def test_rally_battles_and_weekly_reading(self):
        jan = campaign.rally.LAUNCH
        self.post()
        s = self.edit(lessons=1, rally=dict(brother='liubei'))
        with patch('django.utils.timezone.now', return_value=jan):
            data = self.post('duelRoll', [campaign.START[0], 0])
            self.assertEqual((data['state']['lessons'], data['state']['points']), (0, 0))
            for i in range(3):
                SamgukActivity.objects.create(user=self.staff, day=jan.date(), source='column', ref=str(i))
            self.post('eventClaim', 'read')
            self.post('eventClaim', 'read', 400)
        with patch('django.utils.timezone.now', return_value=jan+timedelta(days=7)):
            self.login(self.staff)
            self.post('eventClaim', 'read', 400)
            for i in range(3):
                SamgukActivity.objects.create(user=self.staff, day=jan.date()+timedelta(days=7), source='column', ref=str(i))
            self.assertEqual(self.post('eventClaim', 'read')['state']['scrolls'], 4)
        fought = dict(report=dict(practice=True), ids=list(campaign.rally.BROTHERS), win=True, open=0)
        campaign.rally.record_battle(s, fought, jan)
        self.assertNotIn('march', s['rally'])
        fought['report']['practice'] = False
        campaign.rally.record_battle(s, fought, jan-timedelta(seconds=1))
        self.assertNotIn('duels', s['rally'])
        campaign.rally.record_battle(s, fought, jan)
        self.assertTrue(s['rally']['oathWin'])
        self.assertEqual((s['rally']['duels'], s['rally']['march']), (1, 1))


class BattleTests(CampaignCase):
    def test_first_clear_practice_and_soldiers(self):
        self.post()
        self.post('plan', plan=dict(stage=9))
        self.army(4500)
        first = self.post('fight')
        self.assertTrue(first['result']['practice'])            # 아직 열리지 않은 전투는 연습이에요
        self.assertEqual((first['state']['points'], first['state']['level']), (0, 0))
        self.assertGreaterEqual(first['state']['estate']['army']['n'], 4500)
        self.post('plan', plan=dict(stage=0))
        with patch.object(campaign.secrets, 'randbits', return_value=7):
            won = self.post('fight')
        self.assertTrue(won['result']['win'])
        self.assertEqual((won['result']['reward'], won['state']['level']), (100, 1))
        report = won['result']['battle']['report']
        self.assertEqual(report['lost'], 0)                     # 처음 네 전투는 이기면 부상병이 모두 돌아와요
        self.assertGreater(report['back'], 0)
        self.assertEqual(won['state']['exp'], dict.fromkeys(campaign.START, 120))
        self.post('fight', status=409, rev=1)
        with patch.object(campaign.secrets, 'randbits', return_value=7):
            again = self.post('fight')
        report = again['result']['battle']['report']
        self.assertEqual((again['result']['reward'], again['state']['points']), (0, 100))
        self.assertGreater(report['lost'], 0)
        self.assertAlmostEqual(again['state']['estate']['army']['n'], won['state']['estate']['army']['n']-report['lost'], delta=5)
        self.army(1000)
        self.assertIn('병사가 모자라요', self.post('fight', status=400)['error'])
        self.assertTrue(self.post('fight', 'practice')['result']['practice'])

    def test_logs_replays_and_chapter_limit(self):
        self.post()
        team = ['guanyu', 'caocao', 'zhaoyun']
        self.edit(level=9, owned=[*campaign.START, *team], stars=dict.fromkeys(team, 5), first=False)
        self.post('plan', plan=dict(stage=10), status=400)
        self.post('plan', plan=dict(team=team, stage=9))
        self.army(99_000)
        for seed in range(20):
            with patch.object(campaign.secrets, 'randbits', return_value=seed):
                s = self.post('fight')['state']
            if s['level'] == 10:
                break
        self.assertEqual((s['level'], s['points']), (10, 100))
        final = s['finals']['1']
        dropped = None
        for _ in range(campaign.LOGS+1):                        # 장의 마지막 전투는 처음 이긴 장면을 계속 남겨요
            s = self.post('fight', 'practice')['state']
            dropped = dropped or s['logs'][0]['id']
        self.assertEqual(len(s['logs']), campaign.LOGS)
        self.assertFalse({final, dropped} & {log['id'] for log in s['logs']})
        self.assertNotIn('rec', s['logs'][0])
        self.assertTrue(self.post('replay', final)['result']['rec']['win'])
        self.post('replay', dropped, 400)
        self.assertEqual(sum('replay' in e.result for e in self.row.entries.all()), campaign.LOGS+1)
        with self.assertRaises(samguk.GameError):               # 남의 기록은 볼 수 없어요
            campaign.execute(self.other, dict(op='replay', value=final))
        self.edit(level=20)
        with self.settings(SAMGUK_CHAPTER_LIMIT=2):
            self.post('plan', plan=dict(stage=20), status=400)
            self.assertEqual(self.post()['state']['stage'], 9)
        with self.settings(SAMGUK_CHAPTER_LIMIT=3):
            self.post('plan', plan=dict(stage=20))

    def test_stages_are_repeatable_and_end_in_time(self):
        self.assertEqual({len(x) for x in (battle.STAGES, battle.MISSIONS, battle.STAGE_MEN, campaign.EPISODES)}, {200})
        me = dict(team=campaign.START, types=[0, 1, 2], men=[1500]*3, t=1, captain=None)
        for n in range(0, 200, 13):
            with self.subTest(stage=n):
                foe = battle.stage_side(n, me['team'])
                self.assertFalse(set(foe['team']) & set(me['team']))
                self.assertEqual(sum(foe['men']), round(battle.STAGE_MEN[n], -2))
                a, b = (battle.stage_war(n, me, seed=n) for _ in range(2))
                self.assertEqual(a, b)
                self.assertLessEqual(a['t'], battle.MISSIONS[n][1]+1)
                self.assertEqual(len(a['left']), len(a['men']))
                self.assertTrue(all(0 <= left <= men for left, men in zip(a['left'], a['men'])))
        self.assertIn('zhangbao_yt', battle.STAGES[9][1])
        self.assertNotIn('zhangjiao', battle.STAGES[9][1])
        self.assertNotIn('dongzhuo', battle.stage_side(19, ['dongzhuo', *campaign.START[:2]])['team'])

    def test_beginner_wins_the_first_battles(self):
        """시작 장수와 첫 영입으로 오는 노식이면, 추천대로 나눠 처음 네 전투를 어렵지 않게 이겨야 해요."""
        for n in range(4):
            team = ['luzhi', *campaign.START[:2]] if n else campaign.START
            foe = battle.stage_side(n, team)
            grow = campaign.grow_of(dict(exp=dict.fromkeys(team, 120*n), limits={}), team)
            me = dict(battle.suggest(team, foe, 4500), team=team, grow=grow, t=(foe['t']+2) % 3, captain=None)
            self.assertGreaterEqual(sum(battle.stage_war(n, me, seed=k, log=False) for k in range(10)), 8, n)

    def test_camp_three_times_a_day(self):
        self.post()
        for _ in range(campaign.CAMPS_A_DAY):
            self.army(9_900)
            data = self.post('camp')
        self.assertEqual(data['missions']['game'][0]['have'], 3)
        self.assertGreater(data['state']['exp']['liaohua'], 0)
        self.army(9_900)
        self.post('camp', status=400)
        with later(days=1):
            self.post('camp')

    def test_season_team_and_once_only_prize(self):
        self.post()
        self.post('raid', status=400)
        self.post('join', 1)
        self.post('join', 0, 400)
        result = self.post('raid')
        score = result['result']['damage']
        self.assertTrue(0 < score <= 500)
        self.assertEqual(result['result']['total'], score)
        self.assertEqual((result['state']['level'], result['result']['battle']['report']['lost']), (0, 0))
        self.post('raid', status=400)
        self.post('prize', status=400)
        ally = verified('allied')
        campaign.execute(ally, dict(op='join', value=1, revision=0))
        campaign.execute(ally, dict(op='raid', revision=1))
        entry = SamgukCampaign.objects.get(user=ally).entries.get(action='raid')
        entry.result['damage'] = 1500                           # 여러 사람이 모은 점수를 한 줄로 대신해요
        entry.save()
        self.assertEqual(self.post()['result']['total'], score+1500)
        self.assertEqual(self.post('prize')['state']['points'], 100)
        self.post('prize', status=400)
        self.edit(season='2001-01-01')
        state = self.post()['state']
        self.assertEqual((state['army'], state['contribution']), (None, 0))

    @override_settings(SAMGUK_CAMPAIGN_ENABLED=True, SAMGUK_WORLD_ENABLED=True)
    def test_friend_consent_aid_and_revocation(self):
        self.post()
        campaign.execute(self.other, {'op': 'sync'})
        campaign.execute(self.other, dict(op='envoy', value='liaohua', revision=0))
        fort = SamgukCampaign.objects.get(user=self.other).fort.pk
        SamgukFriend.objects.create(from_user=self.staff, to_user=self.other, status='accepted')
        self.assertEqual(self.post()['result']['cities'], [])   # 서로 수락해야 보여요
        link = SamgukFriend.objects.create(from_user=self.other, to_user=self.staff, status='accepted')
        self.assertEqual([(c['id'], c['envoy']) for c in self.post()['result']['cities']], [(fort, 'liaohua')])
        guest = lambda: self.post('fight')['state']['logs'][0]['guest']
        self.edit(level=1)
        self.post('invite', fort)
        self.assertIsNone(guest())                              # 이미 이긴 전투에는 오지 않고, 부른 것도 그대로예요
        self.assertEqual(self.row.state['guest'], fort)
        self.edit(level=0)
        link.status = 'blocked'
        link.save()
        self.assertIsNone(guest())
        self.edit(level=0)
        link.status = 'accepted'
        link.save()
        self.post('invite', fort)
        self.assertEqual(guest(), 'liaohua')
        self.post('invite', fort, 400)                          # 하루 한 번

    def test_duel_training_account_and_cost(self):
        from .samguk_duel import COST, NAMES
        self.post()
        code, other = campaign.START[:2]
        self.post('duelRoll', [code, 0], 400)
        self.edit(points=COST*(len(NAMES)+1))
        self.post('duelRoll', ['guanyu', 0], 400)
        self.post('duelEquip', [code, NAMES[0]], 400)
        first = self.post('duelRoll', [code, 0])['result']['skill']
        self.post('duelRoll', [code, 0], 409, rev=0)
        self.post('duelRoll', [code, 0], 400)
        self.post('duelEquip', [other, first], 400)
        for i in range(1, len(NAMES)):
            state = self.post('duelRoll', [code, i])['state']
        self.assertEqual(set(state['duelBook'][code]), set(NAMES))
        self.assertEqual(state['duelGear'][code], first)
        self.post('duelRoll', [code, len(NAMES)], 400)
        chosen = state['duelBook'][code][-1]
        self.post('duelEquip', [code, chosen])
        state = self.post()['state']
        self.assertEqual((state['points'], state['duelGear'][code]), (COST, chosen))
        self.assertEqual(campaign.grow_of(state, [code])[0][3], chosen)
        self.assertNotIn(code, self.post('duelEquip', [code, None])['state']['duelGear'])


class GrowthCommandTests(CampaignCase):
    def test_limit_break_spends_cards_step_by_step(self):
        self.post()
        self.edit(cards={'zhoucang': 55})                       # 1 + 2 + … + 10
        for step in range(1, growth.LIMIT_MAX+1):
            result = self.post('limit', 'zhoucang')
            self.assertEqual((result['result']['spent'], result['state']['limits']['zhoucang']), (step, step))
        self.assertEqual(result['state']['cards']['zhoucang'], 0)
        self.edit(cards={'zhoucang': 99, 'liaohua': 0, 'guanyu': 9})
        for code in ('zhoucang', 'liaohua', 'guanyu'):          # 끝까지 올린 장수, 카드가 없는 장수, 없는 장수
            self.post('limit', code, 400)

    def test_promotion_uses_experience_up_to_five_stars(self):
        self.post()
        born = battle.OFFICERS['liaohua']['tier']
        self.edit(exp={'liaohua': sum(growth.NEED[n] for n in range(born, growth.STAR_MAX))+10})
        for star in range(born+1, growth.STAR_MAX+1):
            self.assertEqual(self.post('promote', 'liaohua')['result']['star'], star)
        self.assertNotIn('liaohua', self.row.state['exp'])
        self.post('promote', 'liaohua', 400)
        self.edit(exp={'zhoucang': growth.NEED[battle.OFFICERS['zhoucang']['tier']]-1})
        self.post('promote', 'zhoucang', 400)

    def test_training_yard_teaches_over_time(self):
        self.post()
        self.edit(estate=dict(b=[dict(i=1, k='hall', x=8, y=7, l=3), dict(i=2, k='yard', x=0, y=0, l=1)], yard=[None], seq=2))
        self.post('train', [0, 'guanyu'], 400)
        self.post('train', [1, 'liaohua'], 400)
        self.post('train', [0, 'liaohua'])
        with later(hours=2):
            self.assertAlmostEqual(self.post()['state']['exp']['liaohua'], 2*estate.DRILL, delta=1)
        with later(days=90):
            self.login(self.staff)
            self.assertEqual(self.post()['state']['exp']['liaohua'], growth.NEED[battle.OFFICERS['liaohua']['tier']])

    def test_card_rewards_follow_first_clears(self):
        self.post()
        self.post('card', 'zhoucang', 400)
        self.edit(level=3)
        self.post('card', 'guanyu', 400)
        state = self.post('card', 'zhoucang')['state']
        self.assertEqual((state['stamps'], state['points'], state['cards']['zhoucang'], state['recruits']['zhoucang']), (0, 0, 1, 2))
        self.post('card', 'jianyong', 400)
        self.edit(level=20)
        for _ in range(4):
            self.post('card', 'liaohua')
        self.post('card', 'liaohua', 400)

    def test_governors_speed_up_the_estate(self):
        self.post()
        self.post('appoint', ['guanyu', None], 400)
        self.post('appoint', ['liaohua', 'liaohua'], 400)
        e = self.post('appoint', ['jianyong', 'liaohua'])['state']['estate']
        self.assertEqual(e['bonus'], [battle.OFFICERS[c]['pol']//5 for c in ('jianyong', 'liaohua')])
        self.assertGreater(estate.refill_rate(e), estate.army_cap(e)/estate.REFILL_HOURS)

    def test_building_through_the_page(self):
        """짓고, 거두고, 옮기고, 꾸미는 한 바퀴를 실제 요청으로 해 봐요."""
        self.post()
        farm = self.post('build', ['farm', 0, 0])['result']['i']
        with later(hours=3):
            grain = self.post('collect', farm)
            self.assertGreater(grain['result']['grain'], 0)
            self.assertEqual(grain['missions']['game'][3]['have'], 1)
            self.post('move', [farm, 0, 4])
            tree = self.post('build', ['plum', 5, 0])['result']['i']
            self.post('remove', tree)
            self.edit(estate=dict(grain=1000))
            self.assertEqual(self.post('wall')['result']['walls'], [0, 1, 2])   # 군량이 되는 만큼만 올려요
            s = self.post()['state']
        self.assertEqual([(b['k'], b['x'], b['y'], b['l']) for b in s['estate']['b']], [('hall', 8, 7, 1), ('farm', 0, 4, 1)])

    def test_suggested_split_follows_the_enemy(self):
        self.post()
        foe = battle.stage_side(0, campaign.START)
        value = dict(team=campaign.START, types=foe['types'], men=foe['men'], total=4500)
        found = self.post('suggest', value)
        self.assertIsNone(found['state'])
        self.assertEqual(sum(found['result']['men']), 4500)
        self.post('plan', plan=found['result'])
        for bad in (dict(value, total=99_999), dict(value, team=['guanyu']*3), dict(value, men=[0]*3), dict(value, types=[])):
            self.post('suggest', bad, 400)


class FeedbackTests(CampaignCase):
    def test_feedback_paid_once_and_not_copied_into_game_records(self):
        from common.models import SiteFeedback
        text = '손상향의 전법이 좋아요.\n다시 보고 싶어요.'
        data = self.post('feedback', text)
        self.assertEqual(data['state']['points'], 300)
        self.assertTrue(data['state']['feedbackRewarded'])
        self.assertNotIn(text, str(data))
        saved = SiteFeedback.objects.get(user=self.staff)
        self.assertEqual((saved.page, saved.source, saved.text), ('samguk_home', 'game', text))
        entry = self.row.entries.get()
        self.assertEqual((entry.delta, entry.result), (300, {'reward': 300}))
        self.post('feedback', text, 409, rev=0)
        self.post('feedback', text, 400)
        with later(days=1):
            again = self.post('feedback', '객잔이 재미있어요.')
        self.assertEqual((again['result']['reward'], again['state']['points']), (0, 300))
        self.assertEqual(SiteFeedback.objects.filter(user=self.staff).count(), 2)

    def test_invalid_or_throttled_feedback_cannot_earn_points(self):
        from common.models import SiteFeedback
        for value in (None, {}, '   ', '가', '\u200b\u200b', '가'*201, '가나\x00'):
            self.post('feedback', value, 400)
        with patch('common.feedback._over_limit', return_value=True):
            self.post('feedback', '게임 의견', 400)
        self.assertFalse(SiteFeedback.objects.filter(user=self.staff).exists())
        self.assertEqual(self.post()['state']['points'], 0)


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
            self.assertEqual(reply['state']['estate']['b'], row.state['estate']['b'])
