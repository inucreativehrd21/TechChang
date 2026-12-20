import hashlib
import re
import secrets

from cryptography.fernet import InvalidToken
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from . import login_throttle, member_auth, social_views, totp
from .navigation import safe_destination
from .models import MemberAuthState, MemberLoginChallenge, MemberTOTPDevice

SETUP = 'common:member_totp_setup'
CHALLENGE = 'common:member_totp_challenge'
CHALLENGE_TEMPLATE = 'common/member_totp_challenge.html'
RECOVERY_CODE = re.compile(r'(0[1-9]|10)-[0-9A-F]{16}')


def _setup_page(request, error='', *, codes=None):
    reauthenticated = member_auth.recently_reauthenticated(request)
    device = MemberTOTPDevice.objects.filter(user=request.user).first()
    confirmed = bool(device and device.confirmed_at)
    identities = set(request.user.social_identities.values_list('provider', flat=True))
    context = {
        'available': bool(settings.MEMBER_TOTP_KEY),
        'confirmed': confirmed,
        'remaining': device.recovery_codes.count() if confirmed else 0,
        'reauthenticated': reauthenticated,
        'recovery_codes': codes,
        'providers': [(key, label) for key, label in social_views.PROVIDERS.items()
                      if key in identities and social_views.enabled(key)],
        'error': error,
    }
    if context['available'] and device and not confirmed and reauthenticated:
        try:
            context['secret'] = member_auth.read_secret(device)
            context['provisioning_uri'] = totp.provisioning_uri(context['secret'], request.user.get_username())
        except (InvalidToken, ValueError):
            context['error'] = '설정 키를 열 수 없어요. 등록을 다시 시작해 주세요.'
    return render(request, 'common/member_totp_setup.html', context)


@login_required(login_url='common:login')
@require_http_methods(['GET', 'HEAD', 'POST'])
@never_cache
@sensitive_post_parameters('password', 'code')
def setup(request):
    if request.method != 'POST':
        return _setup_page(request)
    action = request.POST.get('action')
    if not settings.MEMBER_TOTP_KEY and action != 'reauth':   # 계정 확인은 이메일 변경·소셜 연결에도 써서 키와 무관해요
        return _setup_page(request)
    username = request.user.get_username()
    if login_throttle.blocked(request, username):
        return _setup_page(request, login_throttle.MESSAGE)
    if action == 'reauth':
        if not request.user.check_password(request.POST.get('password', '')):
            login_throttle.failed(request, username)
            return _setup_page(request, '현재 비밀번호를 확인해 주세요.')
        login_throttle.succeeded(request, username)
        member_auth.mark_reauthenticated(request)
        # 이메일 변경 등 다른 화면에서 확인하러 왔으면 그 화면으로 돌려보내요
        return redirect(safe_destination(request, request.POST.get('next'), reverse(SETUP)))
    if not member_auth.recently_reauthenticated(request):
        return _setup_page(request, '계정 확인을 먼저 해 주세요.')

    with transaction.atomic():
        state, _ = MemberAuthState.objects.select_for_update().get_or_create(user=request.user)
        if state.generation != request.session.get(member_auth.GENERATION, 0):
            return redirect('common:login')
        device = MemberTOTPDevice.objects.filter(user=request.user).first()
        confirmed = bool(device and device.confirmed_at)
        if action == 'start' and not confirmed:
            try:
                secret_encrypted = member_auth.member_cipher().encrypt(totp.generate_secret().encode('ascii'))
            except ValueError:
                return _setup_page(request, '인증 앱을 설정할 수 없어요.')
            MemberTOTPDevice.objects.update_or_create(user=request.user, defaults={
                'secret_encrypted': secret_encrypted.decode('ascii'), 'created_at': timezone.now(),
            })
            return redirect(SETUP)
        if not device or (action == 'confirm' and confirmed) or (action != 'confirm' and not confirmed):
            return redirect(SETUP)
        if action not in ('confirm', 'reissue', 'disable'):
            return redirect(SETUP)
        if not _use_device_code(device, request.POST.get('code', '').strip()):
            login_throttle.failed(request, username)
            return _setup_page(request, '앱의 새 6자리 코드를 입력해 주세요.')

        codes = None
        if action == 'disable':
            device.delete()
            messages.success(request, '회원 2단계 인증을 해제했어요.')
        else:
            if action == 'confirm':
                device.confirmed_at = timezone.now()
                device.save(update_fields=['confirmed_at'])
            codes = member_auth.replace_recovery_codes(device)
        if action != 'reissue':
            request.session[member_auth.GENERATION] = member_auth.bump_generation(state)
        request.session.pop(member_auth.REAUTH, None)
    login_throttle.succeeded(request, username)
    return _setup_page(request, codes=codes) if codes else redirect(SETUP)


def _use_device_code(device, code):
    try:
        step = member_auth.device_step(device, code)
    except (InvalidToken, ValueError):
        return False
    return step is not None and bool(MemberTOTPDevice.objects.filter(
        pk=device.pk, last_step__lt=step,
    ).update(last_step=step))


def _use_recovery_code(device, code):
    match = RECOVERY_CODE.fullmatch(code.upper())
    if match is None:
        return False
    backup = device.recovery_codes.filter(position=int(match[1])).first()
    if not backup or not check_password(code.upper(), backup.code_hash):
        return False
    return bool(device.recovery_codes.filter(pk=backup.pk).delete()[0])


def _locked_pending(request, key=member_auth.PENDING):
    flow = request.session.get(key) or {}
    challenge_id = flow.get('id')
    user_id = MemberLoginChallenge.objects.filter(pk=challenge_id).values_list('user_id', flat=True).first()
    state = MemberAuthState.objects.select_for_update().filter(user_id=user_id).first()
    pending = MemberLoginChallenge.objects.select_for_update().filter(pk=challenge_id).first()
    if not (pending and state and member_auth.challenge_is_current(pending, state)):
        return flow, None, None
    return flow, pending, state


def _verified_email(user):
    return bool(user.email and getattr(getattr(user, 'profile', None), 'is_email_verified', False))


def _expired(request):
    request.session.pop(member_auth.PENDING, None)
    messages.info(request, '인증 대기가 끝났어요. 다시 로그인해 주세요.')
    return redirect('common:login')


@require_http_methods(['GET', 'HEAD', 'POST'])
@never_cache
@sensitive_post_parameters('code')
def challenge(request):
    if request.user.is_authenticated:
        return redirect('/')
    with transaction.atomic():
        flow, pending, _ = _locked_pending(request)
        if not pending or timezone.now() >= pending.created_at + member_auth.CHALLENGE_TTL:
            return _expired(request)
        username = pending.user.get_username()
        if login_throttle.blocked(request, username):
            pending.delete()
            return _expired(request)
        can_recover = _verified_email(pending.user)
        if request.method != 'POST':
            return render(request, CHALLENGE_TEMPLATE, {'can_recover': can_recover})
        code = request.POST.get('code', '').strip()
        device = MemberTOTPDevice.objects.filter(user=pending.user, confirmed_at__isnull=False).first()
        if not device:
            return _expired(request)
        if not (_use_recovery_code(device, code) if '-' in code else _use_device_code(device, code)):
            login_throttle.failed(request, username)
            pending.attempts += 1
            if pending.attempts >= member_auth.MAX_ATTEMPTS:
                pending.delete()
                return _expired(request)
            pending.save(update_fields=['attempts'])
            return render(request, CHALLENGE_TEMPLATE, {
                'can_recover': can_recover, 'error': '인증 코드가 올바르지 않거나 이미 사용됐어요.',
                'remember': request.POST.get('remember') == '1',
            })
        pending.delete()
    return member_auth.finish_challenge(request, pending, flow, remember=request.POST.get('remember') == '1')


@require_POST
@never_cache
def send_recovery(request):
    if request.user.is_authenticated:
        return redirect('/')
    now = timezone.now()
    with transaction.atomic():
        _, pending, _ = _locked_pending(request)
        if not pending or now >= pending.created_at + member_auth.CHALLENGE_TTL:
            return _expired(request)
        user = pending.user
        if not _verified_email(user) or not member_auth.has_device(user):
            return redirect(CHALLENGE)
        if MemberLoginChallenge.objects.filter(user=user, recovery_sent_at__gt=now - member_auth.RECOVERY_TTL).exists():
            messages.info(request, '최근에 복구 링크를 요청했어요. 확인한 이메일을 다시 살펴봐 주세요.')
            return redirect(CHALLENGE)
        token = secrets.token_urlsafe(32)
        digest = _recovery_digest(user.email, token)
        pending.recovery_digest = digest
        pending.recovery_sent_at = now
        pending.save(update_fields=['recovery_digest', 'recovery_sent_at'])
    link = settings.SITE_BASE_URL.rstrip('/') + reverse('common:member_totp_recover') + '#' + token
    try:
        sent = send_mail(
            '[TechChang] 회원 2단계 인증 복구',
            f'요청한 브라우저에서 10분 안에 다음 링크를 열어 주세요.\n\n{link}',
            settings.DEFAULT_FROM_EMAIL, [user.email],
        )
        if not sent:
            raise OSError('The email backend did not send the recovery message')
    except (OSError, ValueError):
        MemberLoginChallenge.objects.filter(pk=pending.pk, recovery_digest=digest).update(
            recovery_digest='', recovery_sent_at=None,
        )
        messages.error(request, '복구 메일을 보내지 못했어요. 잠시 뒤 다시 시도해 주세요.')
    else:
        request.session[member_auth.RECOVERY_PENDING] = {'id': pending.pk}
        messages.success(request, '인증된 이메일로 복구 링크를 보냈어요.')
    return redirect(CHALLENGE)


@require_http_methods(['GET', 'HEAD', 'POST'])
@never_cache
@sensitive_post_parameters('token')
def recover(request):
    template = 'common/member_totp_recover.html'
    if request.user.is_authenticated:
        return redirect(SETUP)
    if request.method != 'POST':
        response = render(request, template)
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response
    token = request.POST.get('token', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        return render(request, template, {'invalid': True}, status=400)
    with transaction.atomic():
        _, pending, state = _locked_pending(request, member_auth.RECOVERY_PENDING)
        if not (pending and pending.recovery_sent_at and _verified_email(pending.user)
                and timezone.now() < pending.recovery_sent_at + member_auth.RECOVERY_TTL
                and constant_time_compare(_recovery_digest(pending.user.email, token), pending.recovery_digest)):
            return render(request, template, {'invalid': True}, status=400)
        user = pending.user
        MemberTOTPDevice.objects.filter(user=user).delete()
        MemberLoginChallenge.objects.filter(user=user).delete()
        member_auth.bump_generation(state)
    request.session.flush()
    try:
        send_mail(
            '[TechChang] 회원 2단계 인증 재설정 완료',
            '인증 앱과 복구 코드가 해제됐고 로그인 세션을 종료했어요. 다시 로그인한 뒤 새 인증 앱을 등록해 주세요.',
            settings.DEFAULT_FROM_EMAIL, [user.email],
        )
    except (OSError, ValueError):
        pass
    messages.success(request, '2단계 인증을 초기화했어요. 다시 로그인해 주세요.')
    return redirect('common:login')


def _recovery_digest(email, token):
    return hashlib.sha256(email.encode('utf-8') + bytes(1) + token.encode('ascii')).hexdigest()
