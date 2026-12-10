"""사이트 안내 창 — 처리방침 변경 안내."""
from datetime import date
from unittest import mock

from django.test import TestCase

from common import legal
from common.test_legal import MOBILE, PC

NOTICE = 'id="privacy-notice"'


def on(day):
    return mock.patch('django.utils.timezone.localdate', return_value=day)


class PrivacyNoticeTests(TestCase):
    def page(self, path='/', ua=PC):
        return self.client.get(path, HTTP_USER_AGENT=ua).content.decode()

    def test_notice_window_runs_from_announcement_to_two_weeks_after_effective(self):
        info = legal.info('privacy', '20270107')
        self.assertIsNone(legal.privacy_notice(date(2026, 12, 9)))
        self.assertEqual(legal.privacy_notice(info['announced'])['key'], '20270107')
        self.assertIsNotNone(legal.privacy_notice(date(2027, 1, 21)))
        self.assertIsNone(legal.privacy_notice(date(2027, 1, 22)))

    def test_home_shows_notice_with_summary_on_pc_and_mobile(self):
        with on(date(2026, 12, 10)):
            for ua in (PC, MOBILE):
                with self.subTest(ua=ua):
                    html = self.page(ua=ua)
                    self.assertIn(NOTICE, html)
                    self.assertIn('data-version="20270107"', html)
                    self.assertIn('2027년 1월 7일부터', html)
                    self.assertIn('/privacy/20270107/', html)
                    self.assertIn('js/site-popups.js', html)

    def test_legal_and_login_pages_stay_quiet(self):
        with on(date(2026, 12, 10)):
            for path in ('/privacy/', '/privacy/20270107/', '/terms/', '/common/login/'):
                with self.subTest(path=path):
                    self.assertNotIn(NOTICE, self.page(path))

    def test_no_popup_assets_outside_the_window(self):
        with on(date(2027, 2, 1)):
            html = self.page()
        self.assertNotIn(NOTICE, html)
        self.assertNotIn('js/site-popups.js', html)
