import base64
from datetime import timedelta
from io import StringIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.auth.hashers import check_password
from django.core import mail
from django.core.cache import caches
from django.core.management import call_command
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import member_auth, totp
from .models import MemberAuthState, MemberLoginChallenge, MemberTOTPDevice, Profile, SocialIdentity

KEY = Fernet.generate_key().decode('ascii')
SECRET = 'JBSWY3DPEHPK3PXP'
PASSWORD = 'Test-Member-Password-47!'
UA = 'Mozilla/5.0 Chrome/130'
MOBILE_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Mobile/15E148'


@override_settings(
    MEMBER_TOTP_KEY=KEY,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],
    KAKAO_REST_API_KEY='test-kakao',
    GOOGLE_CLIENT_ID='test-google',
    GOOGLE_CLIENT_SECRET='test-secret',
)
class MemberTOTPTests(TestCase):
    def setUp(self):
        caches['throttle'].clear()
        self.user = get_user_model().objects.create_user('member', 'member@example.com', PASSWORD)
        Profile.objects.filter(user=self.user).update(is_email_verified=True, terms_agreed_at=timezone.now())
        self.client.defaults['HTTP_USER_AGENT'] = UA
        self.setup_url = reverse('common:member_totp_setup')
        self.login_url = reverse('common:login')
        self.challenge_url = reverse('common:member_totp_challenge')

    def _code(self, secret=SECRET):
        step = int(timezone.now().timestamp()) // totp.PERIOD
        return totp.code_for_step(base64.b32decode(secret), step)

    def _enable(self):
        MemberAuthState.objects.update_or_create(user=self.user, defaults={'generation': 1})
        return MemberTOTPDevice.objects.create(
            user=self.user, confirmed_at=timezone.now(),
            secret_encrypted=Fernet(KEY.encode()).encrypt(SECRET.encode()).decode(),
        )

    def _password(self, client=None):
        return (client or self.client).post(self.login_url, {'username': self.user.username, 'password': PASSWORD})

    def _attempt(self, code, *, client=None, remember=False):
        values = {'code': code, **({'remember': '1'} if remember else {})}
        return (client or self.client).post(self.challenge_url, values)

    def test_regular_login_is_unchanged(self):
        self.assertEqual(self._password().status_code, 302)
        self.assertIn(SESSION_KEY, self.client.session)
        self.assertNotIn(member_auth.PENDING, self.client.session)

    def test_setup_requires_reauthentication_and_issues_hashed_codes(self):
        other = Client(HTTP_USER_AGENT=UA)
        other.force_login(self.user)
        self.client.force_login(self.user)
        self.client.post(self.setup_url, {'action': 'start'})
        self.assertFalse(MemberTOTPDevice.objects.exists())
        self.client.post(self.setup_url, {'action': 'reauth', 'password': PASSWORD})
        self.assertRedirects(self.client.post(self.setup_url, {'action': 'start'}), self.setup_url)
        page = self.client.get(self.setup_url)
        secret = page.context['secret']
        self.assertContains(page, '설정 키')
        self.assertNotEqual(MemberTOTPDevice.objects.get().secret_encrypted, secret)
        confirmed = self.client.post(self.setup_url, {'action': 'confirm', 'code': self._code(secret)})
        codes = confirmed.context['recovery_codes']
        self.assertEqual(len(set(codes)), 10)
        stored_codes = list(MemberTOTPDevice.objects.get().recovery_codes.order_by('position'))
        self.assertEqual(len(stored_codes), 10)
        self.assertTrue(all(check_password(code, row.code_hash) for code, row in zip(codes, stored_codes)))
        self.assertNotContains(self.client.get(self.setup_url), codes[0])
        self.assertFalse(other.get('/').wsgi_request.user.is_authenticated)
        self.assertTrue(self.client.get('/').wsgi_request.user.is_authenticated)

    def test_password_waits_for_factor_and_remember_sets_persistent_cookie(self):
        self._enable()
        self.assertRedirects(self._password(), self.challenge_url, fetch_redirect_response=False)
        self.assertNotIn(SESSION_KEY, self.client.session)
        for ua in (UA, MOBILE_UA):
            self.assertContains(self.client.get(self.challenge_url, HTTP_USER_AGENT=ua), '로그인 유지')
        result = self._attempt(self._code(), remember=True)
        self.assertEqual(result.status_code, 302)
        self.assertIn(SESSION_KEY, self.client.session)
        lifetime = int(result.cookies[settings.SESSION_COOKIE_NAME]['max-age'])
        self.assertGreater(lifetime, settings.SESSION_COOKIE_AGE - 10)
        self.assertLessEqual(lifetime, settings.SESSION_COOKIE_AGE)
        self.assertFalse(self.client.session.get_expire_at_browser_close())

    def test_primary_check_replaces_a_previous_account_session(self):
        previous = get_user_model().objects.create_user('previous')
        self.client.force_login(previous)
        self._enable()
        self.assertRedirects(self._password(), self.challenge_url, fetch_redirect_response=False)
        self.assertNotIn(SESSION_KEY, self.client.session)
        self._attempt(self._code())
        self.assertEqual(self.client.session[SESSION_KEY], str(self.user.pk))

    def test_reissue_replaces_all_recovery_codes(self):
        device = self._enable()
        old_codes = member_auth.replace_recovery_codes(device)
        self._password()
        self._attempt(self._code())
        self.client.post(self.setup_url, {'action': 'reauth', 'password': PASSWORD})
        step = int(timezone.now().timestamp()) // totp.PERIOD + 1
        code = totp.code_for_step(base64.b32decode(SECRET), step)
        page = self.client.post(self.setup_url, {'action': 'reissue', 'code': code})
        self.assertEqual(len(page.context['recovery_codes']), 10)
        self.assertFalse(check_password(old_codes[0], device.recovery_codes.get(position=1).code_hash))
        self.assertNotContains(self.client.get(self.setup_url), page.context['recovery_codes'][0])

    def test_unchecked_remember_uses_browser_session_and_codes_are_one_use(self):
        self._enable()
        self._password()
        code = self._code()
        self.assertEqual(self._attempt(code).status_code, 302)
        self.assertTrue(self.client.session.get_expire_at_browser_close())
        another = Client(HTTP_USER_AGENT=UA)
        self._password(another)
        self.assertContains(self._attempt(code, client=another), '이미 사용됐어요')
        self.assertNotIn(SESSION_KEY, another.session)

    def test_five_failures_end_pending_login_and_old_challenge_expires(self):
        self._enable()
        self._password()
        for _ in range(4):
            self.assertEqual(self._attempt('wrong').status_code, 200)
        self.assertRedirects(self._attempt('wrong'), self.login_url, fetch_redirect_response=False)
        self.assertNotIn(member_auth.PENDING, self.client.session)
        self.assertNotIn(SESSION_KEY, self.client.session)
        caches['throttle'].clear()
        self._password()
        MemberLoginChallenge.objects.update(created_at=timezone.now() - timedelta(minutes=5))
        self.assertRedirects(self._attempt(self._code()), self.login_url, fetch_redirect_response=False)

    def test_recovery_code_consumed_once_even_when_encryption_key_is_missing(self):
        device = self._enable()
        code = member_auth.replace_recovery_codes(device)[0]
        with override_settings(MEMBER_TOTP_KEY=''):
            self.assertRedirects(self._password(), self.challenge_url, fetch_redirect_response=False)
            self.assertEqual(self._attempt(code).status_code, 302)
        self.assertEqual(device.recovery_codes.count(), 9)
        another = Client(HTTP_USER_AGENT=UA)
        self._password(another)
        self.assertContains(self._attempt(code, client=another), '이미 사용됐어요')

    def test_email_recovery_is_session_bound_expires_and_revokes_other_sessions(self):
        self._enable()
        existing = Client(HTTP_USER_AGENT=UA)
        self._password(existing)
        self._attempt(self._code(), client=existing, remember=True)
        self._password()
        self.client.post(reverse('common:member_totp_send_recovery'))
        token = mail.outbox[0].body.strip().rsplit('#', 1)[1]
        self.assertNotEqual(MemberLoginChallenge.objects.get().recovery_digest, token)
        recover_url = reverse('common:member_totp_recover')
        self.assertEqual(Client(HTTP_USER_AGENT=UA).post(recover_url, {'token': token}).status_code, 400)
        MemberLoginChallenge.objects.update(created_at=timezone.now() - timedelta(minutes=6))
        self.assertRedirects(self.client.get(self.challenge_url), self.login_url, fetch_redirect_response=False)
        self.assertRedirects(self.client.post(recover_url, {'token': token}), self.login_url, fetch_redirect_response=False)
        self.assertFalse(MemberTOTPDevice.objects.exists())
        self.user.profile.save()
        self.assertFalse(existing.get('/').wsgi_request.user.is_authenticated)
        self.assertEqual(self.client.post(recover_url, {'token': token}).status_code, 400)
        self.assertEqual(len(mail.outbox), 2)
        self._password()
        self.assertTrue(self.client.get('/').wsgi_request.user.is_authenticated)

    def test_email_recovery_link_expires_at_ten_minutes(self):
        self._enable()
        self._password()
        self.client.post(reverse('common:member_totp_send_recovery'))
        token = mail.outbox[0].body.strip().rsplit('#', 1)[1]
        MemberLoginChallenge.objects.update(recovery_sent_at=timezone.now() - timedelta(minutes=10))
        url = reverse('common:member_totp_recover')
        self.assertEqual(self.client.post(url, {'token': token}).status_code, 400)
        self.assertTrue(MemberTOTPDevice.objects.exists())

    @patch('common.social_views._identity', return_value=('linked-subject', '', '', False))
    def test_social_login_also_waits_for_member_factor(self, identity):
        self._enable()
        SocialIdentity.objects.create(user=self.user, provider='kakao', subject='linked-subject')
        self.client.get(reverse('common:kakao_login'))
        flow = self.client.session['social_kakao']
        response = self.client.get(reverse('common:kakao_callback'), {'state': flow['state'], 'code': 'example'})
        self.assertRedirects(response, self.challenge_url, fetch_redirect_response=False)
        self.assertNotIn(SESSION_KEY, self.client.session)
        self._attempt(self._code())
        self.assertIn(SESSION_KEY, self.client.session)

    @patch('common.social_views._identity')
    def test_social_reauthentication_requires_same_linked_subject(self, identity):
        self.client.force_login(self.user)
        SocialIdentity.objects.create(user=self.user, provider='google', subject='linked-subject')
        reauth_url = reverse('common:member_totp_reauth', args=['google'])
        callback_url = reverse('common:google_callback')
        for subject in ('different-subject', 'linked-subject'):
            self.client.post(reauth_url)
            flow = self.client.session['social_google']
            identity.return_value = subject, '', '', False
            self.client.get(callback_url, {'state': flow['state'], 'code': 'example'})
            self.assertEqual(member_auth.REAUTH in self.client.session, subject == 'linked-subject')

    def test_primary_only_session_cannot_access_enrolled_account(self):
        self._enable()
        self.client.force_login(self.user)
        self.assertFalse(self.client.get('/').wsgi_request.user.is_authenticated)

    def test_expired_pending_rows_are_purged(self):
        self._password()
        device = self._enable()
        MemberLoginChallenge.objects.create(
            user=self.user, created_at=timezone.now() - timedelta(days=2),
            generation=1, primary_auth_hash=self.user.get_session_auth_hash(),
        )
        call_command('purge_personal_data', stdout=StringIO())
        self.assertFalse(MemberLoginChallenge.objects.exists())
        self.assertTrue(MemberTOTPDevice.objects.filter(pk=device.pk).exists())


class MemberWebSocketSessionTests(SimpleTestCase):
    async def test_closed_when_existing_session_is_revoked(self):
        received = []

        async def application(scope, receive, send):
            received.extend([await receive(), await receive()])

        middleware = member_auth.MemberWebSocketSession(application)
        scope = {'user': SimpleNamespace(is_authenticated=True), 'session': {}}
        receive = AsyncMock(side_effect=[{'type': 'websocket.connect'}, {'type': 'websocket.receive'}])
        send = AsyncMock()
        with patch('common.member_auth._websocket_session_current', side_effect=[True, False]):
            await middleware(scope, receive, send)
        self.assertEqual(received, [{'type': 'websocket.connect'}, {'type': 'websocket.disconnect', 'code': 4401}])
        send.assert_awaited_once_with({'type': 'websocket.close', 'code': 4401})
