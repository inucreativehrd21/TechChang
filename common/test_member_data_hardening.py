"""2026-12-20 회원 데이터 점검(run-4) 회귀 — 세션만으로 복구·로그인 수단을 바꾸지 못하게, 가입 여부 비노출, 탈퇴 파기."""
import json
import random
import re
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache, caches
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Profile, SocialIdentity

PASSWORD = 'Member-Password-47!'
UA = 'Mozilla/5.0 Chrome/130'


def _json(client, name, body):
    return client.post(reverse(name), json.dumps(body), content_type='application/json')


def _code(to):
    return re.search(r'인증코드: (\d+)', [m for m in mail.outbox if m.to == [to]][-1].body)[1]


@override_settings(
    MEMBER_TOTP_KEY=Fernet.generate_key().decode('ascii'),
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],
    GOOGLE_CLIENT_ID='test-google', GOOGLE_CLIENT_SECRET='test-secret',
)
class MemberDataHardeningTests(TestCase):
    def setUp(self):
        caches['throttle'].clear()
        cache.clear()
        self.user = get_user_model().objects.create_user('member', 'member@example.test', PASSWORD)
        Profile.objects.filter(user=self.user).update(is_email_verified=True, terms_agreed_at=timezone.now(),
                                                      nickname='회원닉')
        self.client = Client(HTTP_USER_AGENT=UA)
        self.client.force_login(self.user)

    def _reauth(self, next_url=''):
        return self.client.post(reverse('common:member_totp_setup'),
                                {'action': 'reauth', 'password': PASSWORD, 'next': next_url})

    # 1번 — 이메일 변경
    def test_email_change_needs_reauth(self):
        r = _json(self.client, 'common:send_profile_verification_email', {'email': 'new@example.test'})
        self.assertEqual(r.status_code, 403)
        self.assertIn(reverse('common:member_totp_setup'), r.json()['reauth_url'])
        self.assertEqual(mail.outbox, [])
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'member@example.test')

    def test_code_from_signup_screen_cannot_change_email(self):
        _json(Client(HTTP_USER_AGENT=UA), 'common:send_verification_email', {'email': 'attacker@evil.test'})
        r = _json(self.client, 'common:verify_email_change',
                  {'email': 'attacker@evil.test', 'code': _code('attacker@evil.test')})
        self.assertEqual(r.status_code, 403)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'member@example.test')

    def test_email_change_after_reauth_returns_and_notifies_old_address(self):
        back = reverse('community:profile', args=[self.user.pk])
        self.assertRedirects(self._reauth(back), back, fetch_redirect_response=False)
        self.assertEqual(_json(self.client, 'common:send_profile_verification_email',
                               {'email': 'new@example.test'}).status_code, 200)
        r = _json(self.client, 'common:verify_email_change', {'email': 'new@example.test', 'code': _code('new@example.test')})
        self.assertEqual(r.status_code, 200, r.content)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'new@example.test')
        self.assertEqual(mail.outbox[-1].to, ['member@example.test'])   # 이전 주소로 변경 알림

    def test_reauth_next_rejects_other_hosts(self):
        r = self._reauth('https://evil.test/')
        self.assertEqual(r['Location'], reverse('common:member_totp_setup'))

    def test_unverified_member_can_still_verify_email_without_reauth(self):
        Profile.objects.filter(user=self.user).update(is_email_verified=False)
        self.assertEqual(_json(self.client, 'common:send_profile_verification_email',
                               {'email': 'real@example.test'}).status_code, 200)
        r = _json(self.client, 'common:verify_email_change', {'email': 'real@example.test', 'code': _code('real@example.test')})
        self.assertEqual(r.status_code, 200, r.content)

    # 2번 — 소셜 연결
    def test_social_connect_needs_reauth(self):
        r = self.client.post(reverse('common:social_connect', args=['google']))
        self.assertTrue(r['Location'].startswith(reverse('common:member_totp_setup')))
        self.assertNotIn('social_google', self.client.session)

    def test_social_connect_after_reauth(self):
        self._reauth()
        r = self.client.post(reverse('common:social_connect', args=['google']))
        self.assertTrue(r['Location'].startswith('https://accounts.google.com/'))
        state = self.client.session['social_google']['state']
        with patch('common.social_views._identity', return_value=('google-sub', '', '', False)):
            self.client.get(reverse('common:google_callback'), {'state': state, 'code': 'x'})
        self.assertTrue(SocialIdentity.objects.filter(user=self.user, subject='google-sub').exists())

    # 3번 — 가입 여부 비노출
    def test_signup_code_request_does_not_reveal_registered_email(self):
        anon = Client(HTTP_USER_AGENT=UA)
        known = _json(anon, 'common:send_verification_email', {'email': 'member@example.test'})
        self.assertEqual(known.status_code, 200)
        self.assertNotIn('인증코드', mail.outbox[-1].body)                 # 주소 주인에게는 안내만
        caches['default'].clear()
        cache.clear()
        unknown = _json(Client(HTTP_USER_AGENT=UA), 'common:send_verification_email', {'email': 'nobody@example.test'})
        self.assertEqual(known.json()['message'].replace('member@example.test', ''),
                         unknown.json()['message'].replace('nobody@example.test', ''))
        again = _json(anon, 'common:send_verification_email', {'email': 'member@example.test'})
        self.assertEqual(again.status_code, 429)                           # 가입된 주소도 대기 시간이 걸려요

    def test_signup_form_asks_for_verification_before_duplicate_check(self):
        r = Client(HTTP_USER_AGENT=UA).post(reverse('common:signup'), {
            'username': 'newbie', 'email': 'member@example.test', 'password1': 'Newbie-Pass-1234!',
            'password2': 'Newbie-Pass-1234!', 'agree_age': '1', 'agree_terms': '1', 'agree_privacy': '1'})
        self.assertContains(r, '이메일 인증을 먼저 완료해주세요.')
        self.assertNotContains(r, '이미 사용 중인 이메일입니다.')

    # 4번 — 탈퇴 파기
    def test_withdraw_deletes_lite_careers(self):
        from community import rookie_lite as X
        from community.models import LiteCareer, LiteSeason
        from common.services.account import withdraw
        c = X.create(self.user, name='회원닉', role='batter', position='SS', style='power', region='서울',
                     team='lg', rng=random.Random(3))
        LiteSeason.objects.create(career=c, year=1, age=25, league='kbo1', club='lg', games=144, war=8.0)
        X.retire(c)
        c.save()
        withdraw(self.user)
        self.assertFalse(LiteCareer.objects.filter(pk=c.pk).exists())
        cache.clear()
        self.assertNotContains(Client(HTTP_USER_AGENT=UA).get('/rookie/lite/hall/'), '회원닉')
