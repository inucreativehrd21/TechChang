from contextlib import contextmanager
from ipaddress import ip_address
from pathlib import Path
from threading import Lock
from time import time
from zlib import crc32

from django.conf import settings
from django.core.cache import caches
from django.core.files import locks
from django.db import DatabaseError

from .models import BlockedIP

MANUAL_BLOCKS_KEY = 'manual_blocked_ips'
RATE_METRICS = ('rate_limit', 'game_rate_limit', 'ddos_detection', 'game_ddos_detection')
TEMPORARY_KEYS = (
    'blocked_ip', 'block_reason', 'suspicion_score', 'protected_access', *RATE_METRICS,
    *(f'window:{metric}' for metric in RATE_METRICS),
)
_THREAD_LOCKS = tuple(Lock() for _ in range(64))


def _canonical_ip(ip):
    if ip.startswith('user-'):                                  # 회원마다 세는 게임 요청(common.middleware)
        return ip
    try:
        return ip_address(ip).compressed
    except ValueError:
        return '0.0.0.0'


@contextmanager
def throttle_lock(key):
    stripe = crc32(key.encode('utf-8')) % len(_THREAD_LOCKS)
    config = settings.CACHES['throttle']
    with _THREAD_LOCKS[stripe]:
        if config['BACKEND'] != 'django.core.cache.backends.filebased.FileBasedCache':
            yield
            return

        # shortcut: 파일 캐시라 요청마다 디스크 I/O가 생겨요. 초당 수십 요청을 넘기면 Redis를 검토해요.
        directory = Path(config['LOCATION']) / '.request-locks'
        directory.mkdir(parents=True, exist_ok=True)
        with (directory / str(stripe)).open('ab') as lock_file:
            if not locks.lock(lock_file, locks.LOCK_EX):
                raise OSError('요청 제한 캐시 잠금을 열지 못했어요.')
            try:
                yield
            finally:
                locks.unlock(lock_file)


def requested_count(metric, ip, timeout, *, amount=1, ceiling=None):
    ip = _canonical_ip(ip)
    key = f'{metric}:{ip}'
    store = caches['throttle']
    with throttle_lock(ip):
        if metric in RATE_METRICS and ceiling is not None:
            # 캐시 만료는 청소용이에요. 해당 구간에 들어오는 요청만 세고 거절 시 연장하지 않아요.
            now = time()
            window = f'window:{key}'
            hits = store.get(window)
            if hits is None:
                # 구버전의 정수 카운터는 자체 만료까지 보수적으로 인계해요.
                hits = (now,) * min(store.get(key, 0), ceiling)
            recent = [stamp for stamp in hits if stamp > now - timeout]
            updated = len(recent) + amount
            if updated <= ceiling:
                recent.extend([now] * amount)
                store.set(window, recent, timeout)
            return updated
        current = store.get(key, 0)
        updated = current + amount
        if ceiling is None or current < ceiling:
            store.set(key, updated, timeout)
        return updated


def block_ip_temporarily(ip, reason, timeout):
    ip = _canonical_ip(ip)
    with throttle_lock(ip):
        caches['throttle'].set_many({f'blocked_ip:{ip}': True, f'block_reason:{ip}': reason}, timeout)


def is_ip_blocked(ip):
    ip = _canonical_ip(ip)
    store = caches['throttle']
    if store.get(f'blocked_ip:{ip}', False):
        return True

    manual_blocks = store.get(MANUAL_BLOCKS_KEY)
    if manual_blocks is None:
        with throttle_lock(MANUAL_BLOCKS_KEY):
            manual_blocks = store.get(MANUAL_BLOCKS_KEY)
            if manual_blocks is None:
                try:
                    active_ips = BlockedIP.objects.filter(is_active=True).values_list('ip_address', flat=True)
                    manual_blocks = frozenset(_canonical_ip(address) for address in active_ips)
                except DatabaseError:
                    return False
                store.set(MANUAL_BLOCKS_KEY, manual_blocks)
    return ip in manual_blocks


def sync_manual_block(ip, active):
    store = caches['throttle']
    with throttle_lock(MANUAL_BLOCKS_KEY):
        store.delete(MANUAL_BLOCKS_KEY)
    if not active:
        ip = _canonical_ip(ip)
        with throttle_lock(ip):
            store.delete_many([f'{metric}:{ip}' for metric in TEMPORARY_KEYS])
