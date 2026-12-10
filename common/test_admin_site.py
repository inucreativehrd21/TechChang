"""Django 관리자 사이트도 관리자 2차 인증과 사이트 로그인(실패 잠금)을 거쳐야 해요(2026-12-10 점검 run-2)."""
import time
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import caches
from django.test import TestCase
from django.urls import reverse

from common import login_throttle


class AdminSiteBoundaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user('site_staff', 'staff@example.test', 'Staff-pass-123',
                                             is_staff=True, is_superuser=True)
        cls.member = User.objects.create_user('site_member', 'member@example.test', 'Member-pass-123')

    def setUp(self):
        caches['throttle'].clear()
        self.client.defaults['HTTP_USER_AGENT'] = 'Mozilla/5.0'
        self.user_list = reverse('admin:auth_user_changelist')
        self.password_form = reverse('admin:auth_user_password_change', args=[self.member.pk])

    def login_staff(self, *, otp):
        with patch('common.signals.record'):
            self.client.force_login(self.staff)
        if otp:
            session = self.client.session
            session['admin_otp_until'] = time.time() + 60
            session['admin_otp_ip'] = '127.0.0.1'
            session.save()

    def test_staff_without_admin_otp_is_sent_to_otp(self):
        self.login_staff(otp=False)
        for url in (self.user_list, self.password_form):
            response = self.client.get(url, follow=True)
            self.assertEqual(response.redirect_chain[-1][0], reverse('common:admin_otp'))
            self.assertNotContains(response, 'site_member')
        self.assertEqual(self.client.session['admin_otp_next'], self.password_form)

    def test_staff_with_admin_otp_reaches_admin_site(self):
        self.login_staff(otp=True)
        response = self.client.get(self.user_list)
        self.assertContains(response, 'site_member')

    def test_admin_otp_from_other_ip_is_not_enough(self):
        self.login_staff(otp=True)
        response = self.client.get(self.user_list, REMOTE_ADDR='203.0.113.9')
        self.assertEqual(response.status_code, 302)

    def test_admin_login_page_does_not_check_passwords(self):
        login_url = reverse('admin:login')
        response = self.client.post(login_url, {'username': 'site_staff', 'password': 'Staff-pass-123'})
        self.assertRedirects(response, reverse('common:login') + '?next=' + reverse('admin:index'),
                             fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_admin_access_still_needs_staff(self):
        with patch('common.signals.record'):
            self.client.force_login(self.member)
        response = self.client.get(self.user_list, follow=True)
        self.assertTrue(response.redirect_chain)
        self.assertNotEqual(response.redirect_chain[-1][0], self.user_list)
        self.assertNotContains(response, 'site_staff')   # 다른 회원 목록이 보이지 않아요

    def test_site_login_lockout_now_covers_admin_accounts(self):
        for _ in range(login_throttle.ACCOUNT_LIMIT):
            self.client.post(reverse('common:login'), {'username': 'site_staff', 'password': 'wrong'})
        response = self.client.post(reverse('common:login'), {'username': 'site_staff', 'password': 'Staff-pass-123'})
        self.assertEqual(response.status_code, 429)
        self.assertNotIn('_auth_user_id', self.client.session)
