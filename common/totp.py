"""RFC 6238의 SHA-1 시간 기반 일회용 코드."""
import base64
import hmac
import secrets
import struct
import time
from urllib.parse import quote, urlencode

PERIOD = 30
DIGITS = 6
ISSUER = 'TechChang'


def generate_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode('ascii')


def code_for_step(secret, step, *, digits=DIGITS):
    digest = hmac.digest(secret, struct.pack('>Q', step), 'sha1')
    offset = digest[-1] & 0x0F
    number = int.from_bytes(digest[offset:offset + 4], 'big') & 0x7FFFFFFF
    return str(number % (10 ** digits)).zfill(digits)


def matching_step(secret, code, *, timestamp=None):
    if len(code) != DIGITS or not code.isascii() or not code.isdigit():
        return None
    current = int(time.time() if timestamp is None else timestamp) // PERIOD
    for step in (current + 1, current, current - 1):
        if step >= 0 and hmac.compare_digest(code_for_step(secret, step), code):
            return step
    return None


def provisioning_uri(secret, username):
    account = quote(username, safe='')
    query = urlencode({'secret': secret, 'issuer': ISSUER, 'algorithm': 'SHA1', 'digits': DIGITS, 'period': PERIOD})
    return f'otpauth://totp/{ISSUER}:{account}?{query}'
