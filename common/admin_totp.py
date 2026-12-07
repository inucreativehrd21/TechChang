import base64

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import login_throttle
from .audit import record
from .models import AccessRecord, AdminTOTPDevice
from .totp import generate_secret, matching_step, provisioning_uri
from .views import _complete_admin_otp, admin_required


@admin_required
@require_http_methods(['GET', 'HEAD', 'POST'])
@never_cache
def admin_totp_setup(request):
    template = 'common/admin_totp_setup.html'
    if not settings.ADMIN_TOTP_KEY:
        return render(request, template, {'state': 'unconfigured'})
    try:
        cipher = Fernet(settings.ADMIN_TOTP_KEY)
    except ValueError:
        return render(request, template, {'state': 'unavailable'}, status=503)

    device = AdminTOTPDevice.objects.filter(user=request.user).first()
    if device and device.confirmed_at:
        return render(request, template, {'state': 'confirmed'})

    # 기존 세션에는 방식 표시가 없지만 TOTP 도입 전에는 이메일로만 인증했어요.
    if request.session.get('admin_otp_method', 'email') != 'email':
        return render(request, template, {'state': 'email_required'}, status=403)

    action = request.POST.get('action') if request.method == 'POST' else None
    if action == 'start':
        if device is None:
            encrypted = cipher.encrypt(generate_secret().encode('ascii')).decode('ascii')
            AdminTOTPDevice.objects.get_or_create(user=request.user, defaults={'secret_encrypted': encrypted})
        return redirect('common:admin_totp_setup')
    if not device:
        return render(request, template, {'state': 'start'})

    try:
        secret = cipher.decrypt(device.secret_encrypted).decode('ascii')
        key = base64.b32decode(secret)
    except (InvalidToken, ValueError):
        return render(request, template, {'state': 'unavailable'}, status=503)

    error = ''
    if action == 'confirm':
        step = matching_step(key, request.POST.get('code', '').strip())
        if step is not None:
            if AdminTOTPDevice.objects.filter(
                pk=device.pk, confirmed_at__isnull=True, last_step__lt=step,
            ).update(confirmed_at=timezone.now(), last_step=step):
                messages.success(request, '관리자 인증 앱을 등록했어요.')
            return redirect('common:admin_totp_setup')
        error = '앱에 표시된 6자리 코드를 확인하고 다시 입력해 주세요.'

    return render(request, template, {
        'state': 'pending',
        'secret': secret,
        'provisioning_uri': provisioning_uri(secret, request.user.get_username()),
        'error': error,
    })


@require_http_methods(['GET', 'HEAD', 'POST'])
@never_cache
def totp_challenge(request, device, next_url, ip):
    template = 'common/admin_totp_challenge.html'
    if request.method != 'POST':
        return render(request, template)

    username = request.user.get_username()
    if login_throttle.blocked(request, username):
        record(request, AccessRecord.Action.ADMIN_OTP_FAILURE, method='totp', reason='attempt_limit')
        return render(request, template, {'error': login_throttle.MESSAGE}, status=429)

    try:
        cipher = Fernet(settings.ADMIN_TOTP_KEY)
        key = base64.b32decode(cipher.decrypt(device.secret_encrypted))
    except (InvalidToken, ValueError):
        record(request, AccessRecord.Action.ADMIN_OTP_FAILURE, method='totp', reason='unavailable')
        return render(request, template, {'unavailable': True}, status=503)

    step = matching_step(key, request.POST.get('code', '').strip())
    if step is not None and AdminTOTPDevice.objects.filter(
        pk=device.pk, confirmed_at__isnull=False, last_step__lt=step,
    ).update(last_step=step):
        login_throttle.succeeded(request, username)
        _complete_admin_otp(request, ip, method='totp')
        messages.success(request, '관리자 인증을 마쳤어요.')
        return redirect(next_url)

    login_throttle.failed(request, username)
    record(request, AccessRecord.Action.ADMIN_OTP_FAILURE, method='totp', reason='invalid_or_used_code')
    return render(request, template, {'error': '코드가 올바르지 않거나 이미 사용됐어요. 앱에 표시된 코드를 확인해 주세요.'})
