import os
import time
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache, caches
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from common.middleware import SecurityMiddleware
from common.models import BlockedIP
from common.request_throttle import MANUAL_BLOCKS_KEY, ThrottleCache


class SharedRequestThrottleTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        fixture = override_settings(
            RATE_LIMIT_REQUESTS=2,
            CACHES={
                **settings.CACHES,
                'throttle': {
                    'BACKEND': 'common.request_throttle.ThrottleCache',
                    'LOCATION': directory.name,
                },
            },
        )
        fixture.enable()
        self.addCleanup(fixture.disable)
        self.first = SecurityMiddleware(lambda request: None)
        self.second = SecurityMiddleware(lambda request: None)
        self.ip = '192.0.2.52'

    def test_general_and_game_limits_are_independently_shared(self):
        self.first.GAME_RATE_LIMIT_REQUESTS = self.second.GAME_RATE_LIMIT_REQUESTS = 3
        self.assertFalse(self.first.is_rate_limited(self.ip))
        self.assertFalse(self.second.is_rate_limited(self.ip))
        self.assertTrue(self.first.is_rate_limited(self.ip))
        self.assertIsNone(cache.get(f'rate_limit:{self.ip}'))
        self.assertEqual(len(caches['throttle'].get(f'window:rate_limit:{self.ip}')), 2)

        for worker in (self.first, self.second, self.first):
            self.assertFalse(worker.is_game_rate_limited(self.ip))
        self.assertTrue(self.second.is_game_rate_limited(self.ip))

    def test_expired_records_are_swept_without_listing_every_write(self):
        store, old = caches['throttle'], time.time() - 7200
        for key, timeout in (('gone', -1), ('kept', 9000)):
            store.set(key, 1, timeout)
            os.utime(store._key_to_file(key), (old, old))
        ThrottleCache._next_sweep = 0
        store.set('new', 1)
        self.assertEqual([os.path.exists(store._key_to_file(key)) for key in ('gone', 'kept', 'new')], [False, True, True])
        with patch('common.request_throttle.os.scandir') as listing, patch.object(store, '_list_cache_files') as counting:
            store.set('again', 1)
        listing.assert_not_called()
        counting.assert_not_called()

    def test_parallel_login_counts(self):
        from common.login_throttle import _bump, _count

        now = time.time()
        with ThreadPoolExecutor(max_workers=8) as workers:
            totals = list(workers.map(lambda _: _bump('login-counter', now), range(32)))
        self.assertEqual(sorted(totals), list(range(1, 33)))
        self.assertEqual(_count('login-counter', now), 32)

    def test_parallel_requests_do_not_lose_counts(self):
        with ThreadPoolExecutor(max_workers=8) as workers:
            limited = list(workers.map(self.first.is_rate_limited, [self.ip] * 20))
        self.assertEqual(limited.count(False), 2)
        self.assertEqual(len(caches['throttle'].get(f'window:rate_limit:{self.ip}')), 2)

    @patch('common.request_throttle.time')
    def test_rolling_boundary_and_legacy_counts(self, clock):
        clock.return_value = 0
        caches['throttle'].set(f'rate_limit:{self.ip}', 1)
        self.assertFalse(self.first.is_rate_limited(self.ip))
        clock.return_value = self.first.RATE_LIMIT_WINDOW - 1
        self.assertTrue(self.second.is_rate_limited(self.ip))
        clock.return_value += 1
        self.assertFalse(self.first.is_rate_limited(self.ip))
        self.assertFalse(self.second.is_rate_limited(self.ip))


@override_settings(CACHES={**settings.CACHES, 'throttle': {
    'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'samguk-tests',
}}, RATE_LIMIT_REQUESTS=300, RATE_LIMIT_WINDOW=3600, DDOS_THRESHOLD=120)
class SamgukRequestTests(SimpleTestCase):
    def setUp(self):
        self.store = caches['throttle']
        self.store.clear()
        self.addCleanup(self.store.clear)
        self.store.set(MANUAL_BLOCKS_KEY, frozenset())
        self.security = SecurityMiddleware(lambda request: None)
        self.request = RequestFactory().post('/samguk/campaign/command/', HTTP_USER_AGENT='Mozilla/5.0')
        self.request.user = SimpleNamespace(is_authenticated=True, pk=7)

    @patch('common.request_throttle.time')
    def test_long_play_and_hour_limit(self, clock):
        for n in range(700):
            clock.return_value = n * 9
            self.assertIsNone(self.security.check_security(self.request))
        self.assertEqual(len(self.store.get('window:game_rate_limit:user-7')), 400)
        # 동일한 시각에 200번을 더 보내면 분당 제한에도 걸리므로 시간을 나눠요.
        for n in range(1, 563):
            clock.return_value = 699 * 9 + n
            self.assertIsNone(self.security.check_security(self.request))
        self.assertEqual(self.security.check_security(self.request).status_code, 429)
        self.request.user.pk = 8                                # 같은 IP를 쓰는 다른 회원은 그대로 놀 수 있어요
        self.assertIsNone(self.security.check_security(self.request))

    @patch('common.request_throttle.time')
    def test_baseball_uses_the_game_limit(self, clock):
        # 라이트는 한 번 누를 때 요청이 두 번이라, 일반 한도(300회)로는 한 시간도 못 하고 막혔어요.
        request = RequestFactory().post('/rookie/lite/act/', HTTP_USER_AGENT='Mozilla/5.0')
        request.user = SimpleNamespace(is_authenticated=False)
        for n in range(900):
            clock.return_value = n * 3
            self.assertIsNone(self.security.check_security(request))
        self.assertEqual(self.security.check_security(request).status_code, 429)

    def test_members_behind_one_address_are_counted_apart(self):
        self.request.path, self.request.method = '/samguk/campaign/chat/', 'GET'
        for n in range(600):
            self.request.user.pk = n % 40
            self.assertIsNone(self.security.check_security(self.request))

    def test_burst_and_temporary_block(self):
        for _ in range(200):
            self.assertIsNone(self.security.check_security(self.request))
        self.assertEqual(self.security.check_security(self.request).status_code, 403)
        self.assertEqual(self.store.get('block_reason:127.0.0.1'), 'Game DDoS pattern detected')
        self.request.path = '/'
        self.assertEqual(self.security.check_security(self.request).status_code, 403)

    def test_only_authenticated_play_uses_game_limits(self):
        for path, method, authenticated in [
            ('/samguk/campaign/command/', 'POST', False),
            ('/samguk/campaign/command/', 'GET', True),
            ('/samguk/campaign/command/extra/', 'POST', True),
        ]:
            self.request.path, self.request.method = path, method
            self.request.user.is_authenticated = authenticated
            self.assertIsNone(self.security.check_security(self.request))
        self.assertEqual(len(self.store.get('window:rate_limit:127.0.0.1')), 3)
        self.request.path, self.request.method = '/samguk/campaign/', 'GET'
        with patch.object(self.security, 'is_suspicious_user_agent', return_value=False) as check:
            self.assertIsNone(self.security.check_security(self.request))
            check.assert_called_once()
        self.assertEqual(len(self.store.get('window:game_rate_limit:user-7')), 1)
        self.store.set(MANUAL_BLOCKS_KEY, frozenset(['127.0.0.1']))
        self.assertEqual(self.security.check_security(self.request).status_code, 403)


class ManualBlockCacheTests(TestCase):
    def test_admin_block_and_unblock_are_visible_to_other_workers(self):
        caches['throttle'].clear()
        self.addCleanup(caches['throttle'].clear)
        operator = get_user_model().objects.create_user('ip-review-admin', is_staff=True)
        self.client.force_login(operator)
        session = self.client.session
        session['admin_otp_until'] = time.time() + 60
        session['admin_otp_ip'] = '127.0.0.1'
        session.save()
        address = '2001:db8::23'
        first = SecurityMiddleware(lambda request: None)
        second = SecurityMiddleware(lambda request: None)
        self.assertFalse(first.is_ip_blocked(address))
        self.assertFalse(second.is_ip_blocked(address))

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse('common:admin_block_ip'), {'ip_address': address})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(second.is_ip_blocked('2001:0db8:0000:0000:0000:0000:0000:0023'))

        first.block_ip(address, 'test temporary block')
        self.assertEqual(caches['throttle'].get(f'block_reason:{address}'), 'test temporary block')
        blocked = BlockedIP.objects.get(ip_address=address)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse('common:admin_unblock_ip', args=[blocked.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(first.is_ip_blocked(address))
        self.assertFalse(second.is_ip_blocked(address))
        self.assertIsNone(caches['throttle'].get(f'block_reason:{address}'))
