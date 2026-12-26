"""천하도의 만남: 채팅 거르기와 신고, 보관 기한, 다른 성 구경과 방명록."""
from datetime import datetime, timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import samguk, samguk_campaign as campaign, samguk_plaza as plaza
from .models import SamgukArenaMatch, SamgukCampaign, SamgukChat, SamgukFort, SamgukGuestbook, SamgukSiege
from .test_samguk import verified


class FilterTests(SimpleTestCase):
    def test_curses_and_links_are_refused(self):
        for text in ('시발', '시 발', '씨1발', '시이발', 'ㅅㅂ', 'ㅆㅂ', 'ㅈㄹ', '병신', '븅신', '개새끼', '개1새끼', '이 새끼야', '지랄하네', '존나 못하네', '좆',
                     '느금마', '니애미', '짱깨', '한남충', '미친놈', '꺼져라', 'fuck you', 'http://a.b', 'www.abc', 'techchang.com', '오픈채팅 오세요',
                     '카톡 아이디 알려 주세요'):
            with self.subTest(text=text), self.assertRaises(samguk.GameError):
                plaza.clean(text)

    def test_ordinary_sentences_pass(self):
        for text in ('다시 방패병으로 가요', '보지 마세요, 부끄러워요', '궁병 신규 편성 어때요?', '창병 신나게 모았어요', '기병 신경 써야 해요', '이 판이 시발점이에요',
                     '새끼손가락 걸고 약속해요', '미친 듯이 재미있어요', '18단계까지 올렸어요', '아 시 발표했어요?', 'ㅋㅋㅋㅋ', 'ㅇㅋ', '게임이 존재하는 이유', '반가워요~',
                     '관우 좋아요', '여포는 못 이기겠어요'):
            with self.subTest(text=text):
                self.assertEqual(plaza.clean(text), text)

    def test_text_is_tidied(self):
        self.assertEqual(plaza.clean('  안녕\u200b하세요 \n\n 여러분  '), '안녕하세요 여러분')
        self.assertEqual(plaza.clean('와'+'!'*50), '와'+'!'*7)
        for text in (None, 3, '', '   ', '!!!', '\u200b', '가나다라마'*21):
            with self.subTest(text=text), self.assertRaises(samguk.GameError):
                plaza.clean(text)


@override_settings(SAMGUK_WORLD_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=True, SAMGUK_ENABLED=True, GAME_CONTROLS_USE_DB=False)
class PlazaCase(TestCase):
    def setUp(self):
        self.time = patch('django.utils.timezone.now', return_value=timezone.make_aware(datetime.combine(plaza.OPENS, datetime.min.time().replace(hour=12)))).start()
        self.addCleanup(patch.stopall)
        self.a, self.b, self.c = [verified('plaza'+i) for i in 'ABC']
        self.op = verified('plazaOp', is_staff=True)
        for user in (self.a, self.b, self.c, self.op):
            campaign.execute(user, {'op': 'sync'})

    def wait(self, **delta):
        self.time.return_value += timedelta(**delta)

    def fort(self, user):
        return SamgukFort.objects.get(campaign__user=user)

    def cmd(self, user, action, **kw):
        return campaign.execute(user, dict(op='world', value=dict(action=action, **kw)))['result']

    def refuse(self, message, fn, *args, **kw):
        with self.assertRaisesRegex(samguk.GameError, message):
            fn(*args, **kw)

    def seen(self, user, after=0):
        return [row['text'] for row in plaza.chat(user, after)['items']]


class ChatTests(PlazaCase):
    def test_opens_with_the_new_privacy_policy(self):
        """처리방침에 채팅을 적고 시행한 날부터 열어요. 운영자는 먼저 확인할 수 있어요."""
        from common.legal import VERSIONS
        self.assertIn(plaza.OPENS, [row[2] for row in VERSIONS['privacy']])
        self.wait(days=-1)
        self.assertFalse(plaza.chat(self.a)['open'])
        self.refuse('열려요', plaza.say, self.a, '안녕하세요')
        self.assertTrue(plaza.chat(self.op)['open'])
        self.wait(days=1)
        self.assertTrue(plaza.chat(self.a)['open'])

    def test_flood_rules(self):
        plaza.say(self.a, '첫 번째 말이에요')
        self.refuse('천천히', plaza.say, self.a, '두 번째 말이에요')
        plaza.say(self.b, '다른 사람은 바로 말할 수 있어요')
        self.wait(seconds=4)
        self.refuse('같은 말', plaza.say, self.a, '첫 번째  말이에요!!')
        for i in range(5):
            plaza.say(self.a, f'{"가나다라마"[i]} 이야기')
            self.wait(seconds=4)
        self.refuse('1분에', plaza.say, self.a, '일곱 번째 말이에요')
        self.wait(minutes=1)
        plaza.say(self.a, '일곱 번째 말이에요')
        self.wait(minutes=6)
        plaza.say(self.a, '첫 번째 말이에요')

    def test_new_lines_names_and_blocks(self):
        plaza.say(self.a, '반가워요')
        first = plaza.chat(self.b)
        self.assertEqual((first['items'][0]['name'], first['items'][0]['mine']), (self.cmd(self.a, 'map')['fort']['name'], False))
        self.assertNotIn(self.a.username, str(first))
        self.assertNotIn('reports', first['items'][0])
        self.assertEqual(plaza.chat(self.b, first['last'])['items'], [])
        self.wait(seconds=4)
        plaza.say(self.a, '또 만나요')
        self.assertEqual(self.seen(self.b, first['last']), ['또 만나요'])
        self.cmd(self.b, 'block', target=self.fort(self.a).pk)
        self.assertEqual((self.seen(self.b), self.seen(self.c)), ([], ['반가워요', '또 만나요']))

    def test_reports_hide_and_operators_mute(self):
        pk = plaza.say(self.a, '조금 심한 말')['id']
        last = plaza.chat(self.b)['last']
        self.refuse('내 글', plaza.moderate, self.a, 'report', pk)
        with patch.object(plaza, 'HIDE_AT', 2):
            self.assertFalse(plaza.moderate(self.b, 'report', pk)['hidden'])
            self.refuse('이미 신고', plaza.moderate, self.b, 'report', pk)
            self.assertTrue(plaza.moderate(self.c, 'report', pk)['hidden'])
        self.assertEqual((self.seen(self.b), plaza.chat(self.b, last)['gone']), ([], [pk]))
        staff = plaza.chat(self.op)['items'][0]
        self.assertEqual((staff['reports'], staff['hidden']), (2, True))
        self.wait(seconds=4)
        mine = plaza.say(self.a, '지울 말')['id']
        for op in ('delete', 'mute', 'unknown'):
            self.refuse('할 수 없는', plaza.moderate, self.b, op, mine)
        self.refuse('', plaza.moderate, self.b, 'report', '1')
        self.assertTrue(plaza.moderate(self.a, 'delete', mine)['hidden'])
        self.wait(seconds=4)
        plaza.moderate(self.op, 'mute', plaza.say(self.a, '쉬게 될 말')['id'])
        self.wait(hours=23)
        self.refuse('신고가 확인', plaza.say, self.a, '말할 수 있을까요')
        self.refuse('신고가 확인', self.cmd, self.a, 'greet', target=self.fort(self.b).pk, text='놀러 왔어요')
        self.wait(hours=2)
        plaza.say(self.a, '이제 말할 수 있어요')

    def test_kept_for_seven_days_and_reported_for_ninety(self):
        plaza.say(self.a, '평범한 말')
        plaza.moderate(self.c, 'report', plaza.say(self.b, '신고된 말')['id'])
        self.wait(days=8)
        self.assertEqual(self.seen(self.c), [])                 # 정리가 늦어도 화면에는 나오지 않아요
        siege = SamgukSiege.objects.create(attacker=self.fort(self.a), defender=self.fort(self.b), created=timezone.now()-timedelta(days=31),
                                           nonce='old', victory=True, letter=0, plans=[{}, {}], battle=dict(win=True, replay='x'))
        call_command('samguk_daily', stdout=StringIO())
        self.assertEqual([*SamgukChat.objects.values_list('text', flat=True)], ['신고된 말'])
        siege.refresh_from_db()
        self.assertEqual(siege.battle, dict(win=True))
        self.wait(days=83)
        call_command('samguk_daily', stdout=StringIO())
        self.assertFalse(SamgukChat.objects.exists())

    def test_http(self):
        url = reverse('community:samguk_campaign_chat')
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.a)
        send = lambda **data: self.client.post(url, data, content_type='application/json')
        self.assertEqual(send(op='say', text='안녕하세요').status_code, 200)
        self.assertEqual(send(op='say', text='바로 또 보내요').status_code, 400)
        self.assertEqual(send(op='explode', id=1).status_code, 400)
        self.assertEqual(self.client.post(url, 'x', content_type='application/json').status_code, 400)
        for after in ('0', '-1', 'x', '9'*30):
            self.assertEqual(len(self.client.get(url, dict(after=after)).json()['items']), 1)
        self.assertEqual(self.client.put(url).status_code, 405)


class VisitTests(PlazaCase):
    def test_visit_shows_the_town_but_not_the_stores(self):
        view = self.cmd(self.a, 'visit', target=self.fort(self.b).pk)['visit']
        self.assertEqual(set(view), {'id', 'name', 'level', 'power', 'mine', 'b', 'walls', 'team', 'officers', 'stage', 'honors', 'wrote', 'notes'})
        self.assertEqual(set(view['b'][0]), {'i', 'k', 'x', 'y', 'l'})
        self.assertFalse(view['mine'] or view['wrote'])
        self.assertNotIn(self.b.username, str(view))
        self.refuse('', self.cmd, self.a, 'visit', target=10**6)

    def test_one_greeting_a_day_counts_as_a_mission(self):
        target = self.fort(self.b).pk
        view = self.cmd(self.a, 'greet', target=target, text='성이 멋져요')['visit']
        self.assertEqual((view['wrote'], view['notes'][0]['text'], view['notes'][0]['mine']), (True, '성이 멋져요', True))
        self.assertEqual(SamgukCampaign.objects.get(user=self.a).state['daily']['guest'], 1)
        self.refuse('오늘 이미', self.cmd, self.a, 'greet', target=target, text='또 왔어요')
        self.refuse('욕설', self.cmd, self.c, 'greet', target=target, text='시발')
        self.refuse('', self.cmd, self.a, 'greet', target=self.fort(self.a).pk, text='내 성')
        self.wait(days=1)
        self.cmd(self.a, 'greet', target=target, text='또 왔어요')
        self.assertEqual(SamgukGuestbook.objects.count(), 2)
        self.cmd(self.b, 'block', target=self.fort(self.a).pk)
        self.wait(days=1)
        self.refuse('교류할 수 없는', self.cmd, self.a, 'greet', target=target, text='차단되면 못 남겨요')
        self.assertEqual(self.cmd(self.b, 'guestbook')['visit']['notes'], [])

    def test_only_the_host_and_the_writer_can_tidy(self):
        target = self.fort(self.b).pk
        pk = self.cmd(self.a, 'greet', target=target, text='구경 잘했어요')['visit']['notes'][0]['id']
        for how in ('hide', 'delete', 'burn'):
            self.refuse('할 수 없는', self.cmd, self.c, 'tidy', how=how, id=pk)
        self.refuse('할 수 없는', self.cmd, self.a, 'tidy', how='hide', id=pk)
        self.cmd(self.c, 'tidy', how='report', id=pk)
        self.assertTrue(SamgukGuestbook.objects.get().reported)
        self.assertTrue(self.cmd(self.b, 'tidy', how='hide', id=pk)['visit']['notes'][0]['hidden'])
        self.assertEqual(self.cmd(self.c, 'visit', target=target)['visit']['notes'], [])
        self.cmd(self.a, 'tidy', how='delete', id=pk)
        self.assertFalse(SamgukGuestbook.objects.exists())
        self.refuse('지워진', self.cmd, self.b, 'tidy', how='hide', id=pk)

    def test_withdrawn_writers_leave_nothing(self):
        self.cmd(self.a, 'greet', target=self.fort(self.b).pk, text='구경 잘했어요')
        plaza.say(self.a, '안녕히 계세요')
        self.a.delete()
        self.assertFalse(SamgukGuestbook.objects.exists() or SamgukChat.objects.exists() or SamgukArenaMatch.objects.exists())
