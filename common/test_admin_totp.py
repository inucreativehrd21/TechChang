import base64
import time
from urllib.parse import parse_qs, urlsplit

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache, caches
from django.core.management import call_command
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from common.models import AccessRecord, AdminTOTPDevice
from common.totp import PERIOD, code_for_step, matching_step, provisioning_uri

RFC_SECRET = b'12345678901234567890'


class TOTPAlgorithmTests(SimpleTestCase):
    def test_rfc_6238_sha1_vector(self):
        step = 59 // PERIOD
        self.assertEqual(code_for_step(RFC_SECRET, step, digits=8), '94287082')
        self.assertEqual(code_for_step(RFC_SECRET, step), '287082')

    def test_accepts_only_current_and_adjacent_steps(self):
        code = code_for_step(RFC_SECRET, 6)
        for step in (5, 6, 7):
            self.assertEqual(matching_step(RFC_SECRET, code, timestamp=step * PERIOD), 6)
        for step in (4, 8):
            self.assertIsNone(matching_step(RFC_SECRET, code, timestamp=step * PERIOD))
        self.assertIsNone(matching_step(RFC_SECRET, '１２３４５６', timestamp=6 * PERIOD))

    def test_provisioning_uri_keeps_account_label_out_of_parameters(self):
        uri = urlsplit(provisioning_uri('AAA', 'name&other'))
        self.assertEqual((uri.scheme, uri.netloc, uri.path), ('otpauth', 'totp', '/TechChang:name%26other'))
        self.assertEqual(parse_qs(uri.query), {
            'secret': ['AAA'], 'issuer': ['TechChang'], 'algorithm': ['SHA1'], 'digits': ['6'], 'period': ['30'],
        })


@override_settings(ADMIN_TOTP_KEY=Fernet.generate_key().decode(),
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                   ADMINS=[('관리자', 'operator@example.com')])
class AdminTOTPTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = get_user_model().objects.create_user('app-admin', is_staff=True)

    def setUp(self):
        cache.clear()
        caches['throttle'].clear()
        self.client.defaults['HTTP_USER_AGENT'] = 'Mozilla/5.0'
        self.client.force_login(self.operator)
        self.otp_url = reverse('common:admin_otp')
        self.setup_url = reverse('common:admin_totp_setup')

    def device(self):
        cipher = Fernet(settings.ADMIN_TOTP_KEY)
        return AdminTOTPDevice.objects.create(
            user=self.operator,
            secret_encrypted=cipher.encrypt(base64.b32encode(RFC_SECRET)).decode(),
            confirmed_at=timezone.now(),
        )

    def pass_email_otp(self):
        self.assertEqual(self.client.get(self.otp_url).status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        code = self.client.session['admin_otp_pending']['code']
        self.assertEqual(self.client.post(self.otp_url, {'code': code}).status_code, 302)
        self.assertEqual(self.client.session['admin_otp_method'], 'email')

    def test_enrollment_requires_email_otp_and_confirmation(self):
        self.assertRedirects(self.client.get(self.setup_url), self.otp_url, fetch_redirect_response=False)
        self.assertFalse(AdminTOTPDevice.objects.exists())
        self.pass_email_otp()
        self.assertContains(self.client.get(self.setup_url), '인증 앱 등록 시작')
        self.assertFalse(AdminTOTPDevice.objects.exists())
        self.assertRedirects(self.client.post(self.setup_url, {'action': 'start'}), self.setup_url)

        device = AdminTOTPDevice.objects.get()
        self.assertIsNone(device.confirmed_at)
        response = self.client.get(self.setup_url)
        self.assertIn('no-store', response['Cache-Control'])
        shared = response.context['secret']
        self.assertNotIn(shared, device.secret_encrypted)
        self.assertEqual(Fernet(settings.ADMIN_TOTP_KEY).decrypt(device.secret_encrypted).decode(), shared)
        self.assertContains(self.client.post(self.setup_url, {'action': 'confirm', 'code': 'invalid'}),
                            '6자리 코드를 확인')
        device.refresh_from_db()
        self.assertIsNone(device.confirmed_at)

        step = int(time.time()) // PERIOD
        code = code_for_step(base64.b32decode(shared), step)
        self.assertRedirects(self.client.post(self.setup_url, {'action': 'confirm', 'code': code}), self.setup_url)
        device.refresh_from_db()
        self.assertIsNotNone(device.confirmed_at)
        self.assertEqual(device.last_step, step)
        self.assertNotContains(self.client.get(self.setup_url), shared)
        self.assertEqual(self.client.post(self.setup_url, {'action': 'start'}).status_code, 200)
        self.assertEqual(AdminTOTPDevice.objects.count(), 1)

    def test_confirmed_device_binds_ip_and_denies_replay_across_sessions(self):
        device = self.device()
        code = code_for_step(RFC_SECRET, int(time.time()) // PERIOD)
        self.assertContains(self.client.get(self.otp_url), '앱의 6자리 코드')
        self.assertEqual(self.client.post(self.otp_url, {'code': code}).status_code, 302)
        session = self.client.session
        self.assertEqual(session['admin_otp_method'], 'totp')
        self.assertEqual(session['admin_otp_ip'], '127.0.0.1')
        self.assertGreater(session['admin_otp_until'], time.time())
        self.assertRedirects(self.client.get(self.setup_url, REMOTE_ADDR='192.0.2.82'), self.otp_url,
                             fetch_redirect_response=False)
        device.refresh_from_db()
        self.assertGreaterEqual(device.last_step, 0)

        another = Client(HTTP_USER_AGENT='Mozilla/5.0')
        another.force_login(self.operator)
        self.assertContains(another.post(self.otp_url, {'code': code}), '이미 사용됐어요')
        self.assertNotIn('admin_otp_until', another.session)
        event = AccessRecord.objects.get(action=AccessRecord.Action.ADMIN_OTP_FAILURE)
        self.assertEqual(event.detail, {'method': 'totp', 'reason': 'invalid_or_used_code'})
        self.assertEqual(mail.outbox, [])

    def test_missing_key_keeps_email_auth_and_disables_setup(self):
        self.device()
        with override_settings(ADMIN_TOTP_KEY=''):
            self.pass_email_otp()
            self.assertContains(self.client.get(self.setup_url), '운영자 설정이 필요해요')

    def test_wrong_encryption_key_does_not_use_email(self):
        self.device()
        with override_settings(ADMIN_TOTP_KEY=Fernet.generate_key().decode()):
            response = self.client.post(self.otp_url, {'code': '123456'})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('admin_otp_until', self.client.session)
        self.assertEqual(mail.outbox, [])

    def test_reset_command_removes_only_the_requested_device(self):
        self.device()
        second = get_user_model().objects.create_user('other-app-admin', is_staff=True)
        other = AdminTOTPDevice.objects.create(user=second, secret_encrypted='unconfirmed-encrypted-value')
        call_command('reset_admin_totp', self.operator.username)
        self.assertFalse(AdminTOTPDevice.objects.filter(user=self.operator).exists())
        self.assertTrue(AdminTOTPDevice.objects.filter(pk=other.pk).exists())
