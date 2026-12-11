import time
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache, caches
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from common.middleware import SecurityMiddleware
from common.models import BlockedIP


class SharedRequestThrottleTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        fixture = override_settings(
            RATE_LIMIT_REQUESTS=2,
            CACHES={
                **settings.CACHES,
                'throttle': {
                    'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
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
        self.assertEqual(caches['throttle'].get(f'rate_limit:{self.ip}'), 2)

        for worker in (self.first, self.second, self.first):
            self.assertFalse(worker.is_game_rate_limited(self.ip))
        self.assertTrue(self.second.is_game_rate_limited(self.ip))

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
        self.assertEqual(caches['throttle'].get(f'rate_limit:{self.ip}'), 2)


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
