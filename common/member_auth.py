import base64
import secrets
from datetime import timedelta

from channels.db import database_sync_to_async
from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.hashers import make_password
from django.middleware.csrf import rotate_token
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.http import url_has_allowed_host_and_scheme

from . import login_throttle, totp
from .models import MemberAuthState, MemberLoginChallenge, MemberRecoveryCode, MemberTOTPDevice

PENDING = 'member_login_challenge'
RECOVERY_PENDING = 'member_recovery_challenge'
GENERATION = 'member_auth_generation'
REAUTH = 'member_totp_reauth'
LINK_PROMPT = 'account_link_prompt_user'
CHALLENGE_TTL = timedelta(minutes=5)
RECOVERY_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5


def has_device(user):
    return MemberTOTPDevice.objects.filter(user=user, confirmed_at__isnull=False).exists()


def generation_for(user):
    return MemberAuthState.objects.filter(user=user).values_list('generation', flat=True).first() or 0


class MemberSessionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated and request.session.get(GENERATION, 0) != generation_for(user):
            logout(request)
        return self.get_response(request)


@database_sync_to_async
def _websocket_session_current(user, session):
    return session.get(GENERATION, 0) == generation_for(user)


class MemberWebSocketSession:
    def __init__(self, application):
        self.application = application

    async def __call__(self, scope, receive, send):
        user = scope['user']
        if not user.is_authenticated:
            return await self.application(scope, receive, send)
        first = await receive()
        if not await _websocket_session_current(user, scope['session']):
            return await send({'type': 'websocket.close', 'code': 4401})

        async def guarded_receive():
            nonlocal first
            if first is not None:
                event, first = first, None
                return event
            event = await receive()
            if event['type'] == 'websocket.receive' and not await _websocket_session_current(
                user, scope['session'],
            ):
                await send({'type': 'websocket.close', 'code': 4401})
                return {'type': 'websocket.disconnect', 'code': 4401}
            return event

        return await self.application(scope, guarded_receive, send)


def stamp_primary_login(request, user):
    if request is not None:
        generation = generation_for(user)
        if generation and not has_device(user):
            request.session[GENERATION] = generation


def begin_challenge(request, user, backend, next_url, *, link_prompt=False):
    if not has_device(user):
        request.session.pop(PENDING, None)
        return None
    if not url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
        next_url = '/'
    challenge = MemberLoginChallenge.objects.create(
        user=user, generation=generation_for(user), primary_auth_hash=user.get_session_auth_hash(),
    )
    if request.user.is_authenticated:
        logout(request)
    request.session.cycle_key()
    rotate_token(request)
    request.session[PENDING] = {
        'id': challenge.pk, 'backend': backend, 'next': next_url,
        'link_prompt': link_prompt,
    }
    return redirect('common:member_totp_challenge')


def finish_challenge(request, challenge, flow, *, remember):
    request.session.pop(PENDING, None)
    login(request, challenge.user, backend=flow['backend'])
    request.session[GENERATION] = challenge.generation
    request.session.set_expiry(timezone.now() + timedelta(seconds=settings.SESSION_COOKIE_AGE) if remember else 0)
    login_throttle.succeeded(request, challenge.user.get_username())
    request.session.pop(LINK_PROMPT, None)
    if flow['link_prompt']:
        request.session[LINK_PROMPT] = challenge.user_id
    return redirect(flow['next'])


def challenge_is_current(challenge, state):
    return (
        challenge.user.is_active
        and challenge.generation == state.generation
        and constant_time_compare(challenge.primary_auth_hash, challenge.user.get_session_auth_hash())
    )


def mark_reauthenticated(request):
    request.session.cycle_key()
    rotate_token(request)
    request.session[REAUTH] = {
        'user': request.user.pk,
        'hash': request.user.get_session_auth_hash(),
        'until': (timezone.now() + CHALLENGE_TTL).timestamp(),
    }


def recently_reauthenticated(request):
    state = request.session.get(REAUTH) or {}
    return (
        state.get('user') == request.user.pk
        and timezone.now().timestamp() < state.get('until', 0)
        and constant_time_compare(state.get('hash', ''), request.user.get_session_auth_hash())
    )


def bump_generation(state):
    state.generation += 1
    state.save(update_fields=['generation'])
    return state.generation


def member_cipher():
    return Fernet(settings.MEMBER_TOTP_KEY.encode('ascii'))


def read_secret(device):
    return member_cipher().decrypt(device.secret_encrypted.encode('ascii')).decode('ascii')


def device_step(device, code):
    return totp.matching_step(base64.b32decode(read_secret(device)), code)


def replace_recovery_codes(device):
    issued = [f'{position:02d}-{secrets.token_hex(8).upper()}' for position in range(1, 11)]
    device.recovery_codes.all().delete()
    MemberRecoveryCode.objects.bulk_create([
        MemberRecoveryCode(device=device, position=position, code_hash=make_password(code))
        for position, code in enumerate(issued, start=1)
    ])
    return issued
