"""사이트 안내 창 — 처리방침 변경 안내, 이용 의견 창·저장·관리 화면."""
import time
from datetime import date, timedelta
from io import StringIO
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import caches
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from common import legal
from common.models import AccessRecord, SiteFeedback
from common.services.account import withdraw
from common.test_legal import MOBILE, PC

NOTICE = 'id="privacy-notice"'


def on(day):
    return mock.patch('django.utils.timezone.localdate', return_value=day)


class PrivacyNoticeTests(TestCase):
    def page(self, path='/', ua=PC):
        return self.client.get(path, HTTP_USER_AGENT=ua).content.decode()

    def test_notice_window_runs_from_announcement_to_two_weeks_after_effective(self):
        info = legal.info('privacy', '20270108')
        self.assertGreaterEqual(info['effective'] - info['announced'], timedelta(days=7))   # 처리방침 15조
        self.assertIsNone(legal.privacy_notice(info['announced'] - timedelta(days=1)))
        self.assertEqual(legal.privacy_notice(info['announced'])['key'], '20270108')
        self.assertIsNotNone(legal.privacy_notice(date(2027, 1, 22)))
        self.assertIsNone(legal.privacy_notice(date(2027, 1, 23)))

    def test_home_shows_notice_with_summary_on_pc_and_mobile(self):
        with on(date(2027, 1, 2)):
            for ua in (PC, MOBILE):
                with self.subTest(ua=ua):
                    html = self.page(ua=ua)
                    self.assertIn(NOTICE, html)
                    self.assertIn('data-version="20270108"', html)
                    self.assertIn('2027년 1월 8일부터', html)
                    self.assertIn('/privacy/20270108/', html)
                    self.assertIn('js/site-popups.js', html)

    def test_legal_and_login_pages_stay_quiet(self):
        with on(date(2027, 1, 2)):
            for path in ('/privacy/', '/privacy/20270108/', '/terms/', '/common/login/'):
                with self.subTest(path=path):
                    self.assertNotIn(NOTICE, self.page(path))

    def test_no_popup_assets_outside_the_window(self):
        with on(date(2027, 2, 1)):
            html = self.page()
        self.assertNotIn(NOTICE, html)
        self.assertNotIn('js/site-popups.js', html)


FEEDBACK = 'id="site-feedback"'
OUTSIDE_NOTICE = date(2027, 2, 1)   # 처리방침 안내 기간 밖 — 의견 창만 보게


@override_settings(CACHES={**settings.CACHES, 'throttle': {
    'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'feedback-tests'}})
class FeedbackPopupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.member = User.objects.create_user('feedback-member', email='member@example.com', password='pw-12345678')
        cls.member.profile.is_email_verified = True   # 이메일 인증 게이트를 지난 회원
        cls.member.profile.save()

    def setUp(self):
        caches['throttle'].clear()

    def page(self, path='/', ua=PC):
        with on(OUTSIDE_NOTICE):
            return self.client.get(path, HTTP_USER_AGENT=ua).content.decode()

    def send(self, **data):
        payload = {'source': 'login', 'page': '', 'text': '게임 기록 화면이 더 보기 쉬우면 좋겠어요.', **data}
        return self.client.post(reverse('common:feedback_submit'), payload, HTTP_ACCEPT='application/json')

    def test_login_shows_feedback_once_on_next_page(self):
        self.client.login(username='feedback-member', password='pw-12345678')
        first = self.page()
        self.assertIn(FEEDBACK, first)
        self.assertIn('name="source" value="login"', first)
        self.assertNotIn(FEEDBACK, self.page())

    def test_login_flag_waits_while_on_common_pages(self):
        self.client.login(username='feedback-member', password='pw-12345678')
        self.assertNotIn(FEEDBACK, self.page('/common/login/'))
        self.assertIn(FEEDBACK, self.page())

    def test_game_entry_shows_feedback_to_members_only_on_pc_and_mobile(self):
        for ua in (PC, MOBILE):
            with self.subTest(guest=ua):
                self.assertNotIn(FEEDBACK, self.page(reverse('community:lite_home'), ua=ua))
        self.client.force_login(self.member)
        for ua in (PC, MOBILE):
            with self.subTest(ua=ua):
                html = self.page(reverse('community:lite_home'), ua=ua)
                self.assertIn(FEEDBACK, html)
                self.assertIn('name="page" value="lite_home"', html)

    def test_plain_page_without_login_has_no_feedback(self):
        self.assertNotIn(FEEDBACK, self.page())

    def test_guest_and_member_submissions_are_saved_without_ip(self):
        self.assertEqual(self.send(source='game', page='lite_home').json(), {'ok': True, 'error': ''})
        self.client.login(username='feedback-member', password='pw-12345678')
        self.assertEqual(self.send().status_code, 200)
        guest, member = SiteFeedback.objects.order_by('pk')
        self.assertEqual((guest.user, guest.source, guest.page), (None, 'game', 'lite_home'))
        self.assertEqual((member.user, member.source, member.page), (self.member, 'login', ''))
        self.assertNotIn('ip', {f.name for f in SiteFeedback._meta.fields})

    def test_invalid_input_is_rejected(self):
        self.assertEqual(self.send(text=' ').status_code, 400)
        self.assertEqual(self.send(text='가' * 1001).status_code, 400)
        self.assertEqual(self.send(source='game', page='admin_dashboard').status_code, 400)
        self.assertFalse(SiteFeedback.objects.exists())

    def test_hourly_limit_per_ip(self):
        for _ in range(5):
            self.assertEqual(self.send().status_code, 200)
        self.assertEqual(self.send().status_code, 429)
        self.assertEqual(SiteFeedback.objects.count(), 5)

    def test_form_post_without_script_redirects_back(self):
        response = self.client.post(reverse('common:feedback_submit'),
                                    {'source': 'login', 'text': '좋아요!', 'next': '/games/'})
        self.assertRedirects(response, '/games/', fetch_redirect_response=False)
        response = self.client.post(reverse('common:feedback_submit'),
                                    {'source': 'login', 'text': '좋아요!', 'next': 'https://evil.example/'})
        self.assertRedirects(response, '/', fetch_redirect_response=False)

    def test_purge_after_one_year_and_withdraw_deletes_members_feedback(self):
        old = SiteFeedback.objects.create(source='login', text='오래된 의견')
        SiteFeedback.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=366))
        recent = SiteFeedback.objects.create(source='login', text='최근 의견')
        mine = SiteFeedback.objects.create(user=self.member, source='login', text='회원 의견')
        call_command('purge_personal_data', stdout=StringIO())
        self.assertEqual(set(SiteFeedback.objects.values_list('pk', flat=True)), {recent.pk, mine.pk})
        withdraw(self.member)
        self.assertEqual(list(SiteFeedback.objects.values_list('pk', flat=True)), [recent.pk])


class FeedbackAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('feedback-admin', is_staff=True, is_superuser=True)
        cls.first = SiteFeedback.objects.create(source='game', page='samguk_home', text='삼국지 재밌어요')
        cls.second = SiteFeedback.objects.create(source='login', text='로그인이 편해졌어요')

    def setUp(self):
        self.client.force_login(self.admin)
        session = self.client.session
        session['admin_otp_until'] = time.time() + 60
        session['admin_otp_ip'] = '127.0.0.1'
        session.save()

    def test_list_shows_unread_with_game_name_and_records_access(self):
        html = self.client.get(reverse('common:admin_feedback')).content.decode()
        self.assertIn('삼국지 재밌어요', html)
        self.assertIn('테크창 삼국지', html)
        self.assertTrue(AccessRecord.objects.filter(action=AccessRecord.Action.FEEDBACK_VIEW).exists())

    def test_mark_one_then_all_read(self):
        url = reverse('common:admin_feedback_read')
        self.client.post(url, {'id': self.first.pk})
        self.assertEqual(list(SiteFeedback.objects.filter(is_read=False)), [self.second])
        self.client.post(url, {'all': '1'})
        self.assertFalse(SiteFeedback.objects.filter(is_read=False).exists())
        html = self.client.get(reverse('common:admin_feedback')).content.decode()
        self.assertIn('조건에 맞는 의견이 없어요', html)

    def test_dashboard_shows_unread_count(self):
        html = self.client.get(reverse('common:admin_dashboard')).content.decode()
        self.assertIn('안 읽음 2건', html)

    def test_non_admin_cannot_open(self):
        self.client.force_login(User.objects.create_user('plain-member'))
        self.assertNotEqual(self.client.get(reverse('common:admin_feedback')).status_code, 200)
