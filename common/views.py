
# from django.shortcuts import render
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.views import PasswordChangeView, PasswordResetConfirmView
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.core.mail import send_mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
import json
import logging
from urllib.parse import urlencode
import secrets
import time
from datetime import timedelta
from django.contrib.auth.models import User
from common.forms import UserForm, ProfileForm
from . import legal
from .audit import record
from .models import AccessRecord, Profile, EmailVerification
from .navigation import auth_destination, safe_destination
from community.utils import award_points, deduct_points


logger = logging.getLogger(__name__)
AccessAction = AccessRecord.Action

EMAIL_SENDING_LIMIT_MESSAGE = (
    '메일 발송 한도에 도달해 지금은 인증 메일을 보낼 수 없어요. '
    '제한 해제까지 최대 24시간이 걸릴 수 있어요. 나중에 다시 요청해 주세요.'
)


def _email_sending_limit_reached(exc):
    reply = getattr(exc, 'smtp_error', b'')
    if isinstance(reply, bytes):
        reply = reply.decode('utf-8', errors='replace')
    return (getattr(exc, 'smtp_code', None) == 550
            and ('5.4.5' in reply or 'daily user sending limit' in reply.lower()))


@require_POST
def logout_view(request):
    logout(request)
    return redirect('community:index')

def signup(request):
    if request.method == "POST":
        form = UserForm(request.POST)
        if form.is_valid():
            user = form.save()
            # 닉네임 처리
            nickname = form.cleaned_data.get('nickname')
            if nickname:
                profile, created = Profile.objects.get_or_create(user=user)
                profile.nickname = nickname
                profile.save()
            
            username = form.cleaned_data.get('username')
            raw_password = form.cleaned_data.get('password1')
            user = authenticate(username=username, password=raw_password)  # 사용자 인증
            login(request, user)  # 로그인
            return redirect('community:index')
    else:
        form = UserForm()
    return render(request, 'common/signup.html', {'form': form})
# Create your views here.


@require_POST
def save_theme(request):
    """POST /common/theme/ : 사용자 테마 저장

    동작:
      - 파라미터: theme=light|dark|highcontrast
      - 로그인 사용자: Profile.theme 업데이트
      - 비로그인: 서버가 단순히 쿠키 설정으로 응답
      - 응답 JSON: {status: 'ok', theme: <theme>} 또는 오류
    """
    theme = request.POST.get('theme')
    valid = {'light', 'dark', 'highcontrast'}
    if theme not in valid:
        return JsonResponse({'status': 'error', 'error': 'invalid theme'}, status=400)

    if request.user.is_authenticated:
        profile, _ = Profile.objects.get_or_create(user=request.user)
        if profile.theme != theme:
            profile.theme = theme
            profile.save(update_fields=['theme', 'updated_at'])

    resp = JsonResponse({'status': 'ok', 'theme': theme})
    # 클라이언트 JS와 통일된 이름의 쿠키
    resp.set_cookie('site_theme', theme, max_age=3600*24*365, samesite='Lax')
    return resp


@login_required(login_url='common:login')
def profile_edit(request):
    """사용자 프로필 편집"""
    profile, created = Profile.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, '프로필이 성공적으로 업데이트되었습니다.')
            return redirect('common:profile_edit')
    else:
        form = ProfileForm(instance=profile)
    
    return render(request, 'common/profile_edit.html', {
        'form': form, 'profile': profile,
        'show_member_totp': bool(settings.MEMBER_TOTP_KEY),
    })

@login_required(login_url='common:login')
def account_delete(request):
    """회원 탈퇴 — 개인정보 즉시 파기(common.services.account.withdraw).

    사이트 비밀번호가 없는 소셜 회원은 확인 문구로 탈퇴해요.
    예전 카카오의 알 수 없는 무작위 비밀번호도 실제 연결을 확인해 호환해요.
    """
    legacy_kakao = request.user.username.startswith('kakao_') and request.user.social_identities.filter(
        provider='kakao', subject=request.user.username[6:]).exists()
    is_social = not request.user.has_usable_password() or legacy_kakao
    ctx = {'is_social': is_social}
    if request.method == 'POST':
        if not is_social:
            from . import login_throttle
            if login_throttle.blocked(request, request.user.username):
                messages.error(request, login_throttle.MESSAGE)
                return render(request, 'common/account_delete_confirm.html', ctx, status=429)
            if not request.user.check_password(request.POST.get('password', '')):
                login_throttle.failed(request, request.user.username)
                messages.error(request, '비밀번호가 일치하지 않습니다.')
                return render(request, 'common/account_delete_confirm.html', ctx)

        if request.POST.get('confirm_delete', '') != '회원탈퇴':
            messages.error(request, '확인 문구를 정확히 입력해주세요.')
            return render(request, 'common/account_delete_confirm.html', ctx)

        try:
            from .services.account import withdraw
            user = request.user
            logout(request)
            withdraw(user, request=request)
            messages.success(request, '회원 탈퇴가 완료되었습니다. 개인정보는 즉시 파기되었습니다. 그동안 테크창을 이용해주셔서 감사합니다.')
            return redirect('community:index')
        except Exception:
            logging.getLogger(__name__).exception('회원 탈퇴 처리 실패')
            messages.error(request, '회원 탈퇴 처리 중 오류가 발생했습니다. 관리자에게 문의해주세요.')
            return render(request, 'common/account_delete_confirm.html', ctx)

    return render(request, 'common/account_delete_confirm.html', ctx)

def send_verification_email(request):
    """이메일 인증 코드 발송 (AJAX)"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '잘못된 요청입니다.'}, status=405)

    try:
        data = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': '요청 형식이 올바르지 않습니다.'}, status=400)

    if not isinstance(data, dict):
        return JsonResponse({'success': False, 'message': '요청 형식이 올바르지 않습니다.'}, status=400)
    email_value = data.get('email', '')
    email = email_value.strip().lower() if isinstance(email_value, str) else ''
    if not email:
        return JsonResponse({'success': False, 'message': '이메일을 입력해주세요.'}, status=400)
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({'success': False, 'message': '올바른 이메일 주소를 입력해 주세요.'}, status=400)

    # 이메일/아이피별 간단한 요청 속도 제한 — 가입 여부를 보기 전에 걸어요(run-4 3번).
    cooldown_key = f"email_verification:cooldown:{email}"
    if cache.get(cooldown_key):
        return JsonResponse({'success': False, 'message': '인증 코드를 잠시 후 다시 요청해주세요.'}, status=429)

    ip_address = (request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[-1].strip()
                  or request.META.get('REMOTE_ADDR'))
    if ip_address:
        ip_cooldown_key = f"email_verification:cooldown_ip:{ip_address}"
        if cache.get(ip_cooldown_key):
            return JsonResponse({'success': False, 'message': '요청이 너무 빈번합니다. 잠시 후 다시 시도해주세요.'}, status=429)

    # 발송 실패에도 대기 시간을 적용해 반복 클릭으로 SMTP 요청이 쌓이지 않게 한다.
    cache.set(cooldown_key, True, timeout=EmailVerification.RESEND_COOLDOWN_SECONDS)
    if ip_address:
        cache.set(ip_cooldown_key, True, timeout=EmailVerification.RESEND_COOLDOWN_SECONDS)

    sent_message = f'인증 코드가 {email}로 발송되었습니다.'
    if User.objects.filter(email=email).exists():
        # 응답으로 가입 여부를 알 수 없게 같은 안내를 보내고, 주소 주인에게만 메일로 알려요.
        try:
            send_mail('[테크창] 이미 가입된 이메일이에요',
                      '이 주소로 가입된 테크창 계정이 있어요. 비밀번호가 기억나지 않으면 로그인 화면의 비밀번호 찾기를 이용해 주세요.\n'
                      '직접 요청하지 않았다면 이 메일은 무시해도 돼요.',
                      settings.DEFAULT_FROM_EMAIL, [email], fail_silently=True)
        except Exception:
            logger.warning('가입 중복 안내 메일 발송 실패')
        return JsonResponse({'success': True, 'message': sent_message})

    # 진행 중인 인증 레코드 정리
    EmailVerification.objects.filter(email=email, is_verified=False).delete()

    code = EmailVerification.generate_code()
    verification = EmailVerification.objects.create(email=email, code=code)

    message_body = f'''
안녕하세요! 테크창입니다.

회원가입을 위한 이메일 인증 코드는 다음과 같습니다:

인증코드: {code}

이 코드는 10분간 유효합니다.
인증 코드를 입력하여 회원가입을 완료해주세요.

감사합니다.
'''

    try:
        send_mail(
            subject='[테크창] 이메일 인증 코드',
            message=message_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
    except Exception as exc:
        logger.exception("Failed to send verification email to %s", email)
        verification.delete()
        if _email_sending_limit_reached(exc):
            return JsonResponse({'success': False, 'message': EMAIL_SENDING_LIMIT_MESSAGE,
                                 'error_code': 'email_sending_limit'}, status=503)
        if settings.DEBUG:
            return JsonResponse({'success': True, 'message': f'개발 모드: 인증코드는 {code}입니다.', 'code': code})
        # 에러 타입과 메시지를 더 자세히 반환 (프로덕션에서 디버깅용)
        logger.error(f"Email send error - Type: {type(exc).__name__}, Message: {exc}")
        return JsonResponse({
            'success': False,
            'message': '이메일 발송 중 문제가 발생했습니다. 관리자에게 문의해주세요.',
        }, status=500)

    return JsonResponse({'success': True, 'message': sent_message})

def verify_email_code(request):
    """이메일 인증 코드 확인 (AJAX)"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '잘못된 요청입니다.'}, status=405)

    try:
        data = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': '요청 형식이 올바르지 않습니다.'}, status=400)

    email = data.get('email', '').strip().lower()
    code = data.get('code', '').strip()

    if not email or not code:
        return JsonResponse({'success': False, 'message': '이메일과 인증코드를 모두 입력해주세요.'}, status=400)

    verification = EmailVerification.objects.filter(
        email=email,
        is_verified=False
    ).order_by('-created_at').first()

    if not verification:
        return JsonResponse({'success': False, 'message': '인증 요청을 찾을 수 없습니다. 코드를 다시 요청해주세요.'}, status=404)

    if verification.is_expired():
        verification.delete()
        return JsonResponse({'success': False, 'message': '인증 코드가 만료되었습니다. 새로운 코드를 요청해주세요.'}, status=400)

    if not verification.can_retry():
        verification.delete()
        return JsonResponse({'success': False, 'message': '인증 시도 횟수를 초과했습니다. 새로운 코드를 요청해주세요.'}, status=429)

    if not secrets.compare_digest(verification.code, code):
        remaining = verification.increment_attempts()
        if remaining <= 0:
            verification.delete()
            return JsonResponse({'success': False, 'message': '인증 시도 횟수를 초과했습니다. 새로운 코드를 요청해주세요.'}, status=429)
        return JsonResponse({'success': False, 'message': f'인증 코드가 틀렸습니다. (남은 시도: {remaining}회)'}, status=400)

    verification.mark_verified()
    return JsonResponse({'success': True, 'message': '이메일 인증이 완료되었습니다.'})

EMAIL_CHANGE_KEY = 'email_change_allowed'
EMAIL_CHANGE_TTL = 15 * 60


def _email_is_recovery(user):
    return bool(user.email and getattr(getattr(user, 'profile', None), 'is_email_verified', False))


@login_required
def send_profile_verification_email(request):
    """프로필 페이지에서 이메일 인증 코드 발송 (AJAX)"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '잘못된 요청입니다.'}, status=405)

    try:
        data = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': '요청 형식이 올바르지 않습니다.'}, status=400)

    if not isinstance(data, dict):
        return JsonResponse({'success': False, 'message': '요청 형식이 올바르지 않습니다.'}, status=400)
    email_value = data.get('email', '')
    email = email_value.strip().lower() if isinstance(email_value, str) else ''
    if not email:
        return JsonResponse({'success': False, 'message': '이메일을 입력해주세요.'}, status=400)
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({'success': False, 'message': '올바른 이메일 주소를 입력해 주세요.'}, status=400)

    # 이메일이 다른 사용자에게 사용 중인지 확인 (자신의 이메일은 허용)
    existing_user = User.objects.filter(email=email).exclude(id=request.user.id).first()
    if existing_user:
        return JsonResponse({'success': False, 'message': '이미 다른 사용자가 사용 중인 이메일입니다.'}, status=400)

    # 인증된 이메일은 비밀번호 재설정·2단계 인증 복구 수단이라, 바꾸려면 계정 확인을 먼저 받아요(run-4 1번).
    is_change = email != (request.user.email or '').lower()
    if is_change and _email_is_recovery(request.user):
        from . import member_auth
        if not member_auth.recently_reauthenticated(request):
            back = safe_destination(request, request.headers.get('Referer'), reverse('community:profile', args=[request.user.pk]))
            return JsonResponse({'success': False, 'message': '이메일을 바꾸려면 계정 확인을 먼저 해 주세요.',
                                 'reauth_url': reverse('common:member_totp_setup') + '?' + urlencode({'next': back})},
                                status=403)

    # 이메일/아이피별 간단한 요청 속도 제한
    cooldown_key = f"email_verification:cooldown:{email}"
    if cache.get(cooldown_key):
        return JsonResponse({'success': False, 'message': '인증 코드를 잠시 후 다시 요청해주세요.'}, status=429)

    ip_address = (request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[-1].strip()
                  or request.META.get('REMOTE_ADDR'))
    if ip_address:
        ip_cooldown_key = f"email_verification:cooldown_ip:{ip_address}"
        if cache.get(ip_cooldown_key):
            return JsonResponse({'success': False, 'message': '요청이 너무 빈번합니다. 잠시 후 다시 시도해주세요.'}, status=429)

    # 실패한 발송 시도도 대기 시간에 포함한다.
    cache.set(cooldown_key, True, timeout=EmailVerification.RESEND_COOLDOWN_SECONDS)
    if ip_address:
        cache.set(ip_cooldown_key, True, timeout=EmailVerification.RESEND_COOLDOWN_SECONDS)

    # 진행 중인 인증 레코드 정리
    EmailVerification.objects.filter(email=email, is_verified=False).delete()

    code = EmailVerification.generate_code()
    verification = EmailVerification.objects.create(email=email, code=code)
    # 코드는 회원에 묶이지 않아요(가입 화면 코드도 같은 표). 이 세션이 요청한 주소만 확인 단계에서 받아요.
    request.session[EMAIL_CHANGE_KEY] = {'email': email, 'until': time.time() + EMAIL_CHANGE_TTL}

    action_text = "이메일 변경" if is_change else "이메일 인증"

    message_body = f'''
안녕하세요, {request.user.username}님!

{action_text}을 위한 인증 코드는 다음과 같습니다:

인증코드: {code}

이 코드는 10분간 유효합니다.
인증 코드를 입력하여 {action_text}을 완료해주세요.

감사합니다.
- 테크창
'''

    try:
        send_mail(
            subject=f'[테크창] {action_text} 인증 코드',
            message=message_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
    except Exception as exc:
        logger.exception("Failed to send profile verification email to %s", email)
        verification.delete()
        if _email_sending_limit_reached(exc):
            return JsonResponse({'success': False, 'message': EMAIL_SENDING_LIMIT_MESSAGE,
                                 'error_code': 'email_sending_limit'}, status=503)
        if settings.DEBUG:
            return JsonResponse({'success': True, 'message': f'개발 모드: 인증코드는 {code}입니다.', 'code': code})
        error_type = type(exc).__name__
        error_msg = str(exc)
        logger.error(f"Email send error - Type: {error_type}, Message: {error_msg}")
        return JsonResponse({
            'success': False,
            'message': f'이메일 발송 중 문제가 발생했습니다. 관리자에게 문의해주세요. (Error: {error_type})',
            'debug_info': error_msg if settings.DEBUG else None
        }, status=500)

    return JsonResponse({'success': True, 'message': f'인증 코드가 {email}로 발송되었습니다.'})


@login_required
def verify_email_change(request):
    """프로필 페이지에서 이메일 인증/변경 (AJAX)"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '잘못된 요청입니다.'}, status=405)

    try:
        data = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': '요청 형식이 올바르지 않습니다.'}, status=400)

    email = data.get('email', '').strip().lower()
    code = data.get('code', '').strip()

    if not email or not code:
        return JsonResponse({'success': False, 'message': '이메일과 인증코드를 모두 입력해주세요.'}, status=400)

    allowed = request.session.get(EMAIL_CHANGE_KEY) or {}
    if allowed.get('email') != email or time.time() > allowed.get('until', 0):
        return JsonResponse({'success': False, 'message': '이 화면에서 인증 코드를 다시 요청해 주세요.'}, status=403)

    # 이메일 인증 확인
    verification = EmailVerification.objects.filter(
        email=email,
        is_verified=False
    ).order_by('-created_at').first()

    if not verification:
        return JsonResponse({'success': False, 'message': '인증 요청을 찾을 수 없습니다. 코드를 다시 요청해주세요.'}, status=404)

    if verification.is_expired():
        verification.delete()
        return JsonResponse({'success': False, 'message': '인증 코드가 만료되었습니다. 새로운 코드를 요청해주세요.'}, status=400)

    if not verification.can_retry():
        verification.delete()
        return JsonResponse({'success': False, 'message': '인증 시도 횟수를 초과했습니다. 새로운 코드를 요청해주세요.'}, status=429)

    if not secrets.compare_digest(verification.code, code):
        remaining = verification.increment_attempts()
        if remaining <= 0:
            verification.delete()
            return JsonResponse({'success': False, 'message': '인증 시도 횟수를 초과했습니다. 새로운 코드를 요청해주세요.'}, status=429)
        return JsonResponse({'success': False, 'message': f'인증 코드가 틀렸습니다. (남은 시도: {remaining}회)'}, status=400)

    # 인증 성공 - 사용자 이메일 업데이트
    verification.mark_verified()
    request.session.pop(EMAIL_CHANGE_KEY, None)
    user = request.user
    old_email = (user.email or '').strip()
    notify_old = old_email and old_email.lower() != email and _email_is_recovery(user)
    user.email = email
    user.save(update_fields=['email'])
    if notify_old:   # 탈취를 알아챌 수 있게 이전 주소로 알려요
        try:
            send_mail('[테크창] 계정 이메일이 바뀌었어요',
                      f'{user.username}님 계정의 이메일이 다른 주소로 바뀌었어요. 직접 바꾸지 않았다면 바로 비밀번호를 바꾸고 운영자에게 알려 주세요.',
                      settings.DEFAULT_FROM_EMAIL, [old_email], fail_silently=True)
        except Exception:
            logger.warning('이메일 변경 알림 발송 실패: user=%s', user.pk)

    # 프로필의 is_email_verified를 True로 설정
    profile = user.profile
    profile.is_email_verified = True
    profile.save(update_fields=['is_email_verified'])

    return JsonResponse({'success': True, 'message': '이메일 인증이 완료되었습니다.'})


@login_required
def force_email_verification(request):
    """소셜 연결이 없는 미인증 사용자의 이메일 인증 페이지.

    이메일을 입력/수정한 뒤 인증하면 verify_email_change(AJAX)가 user.email과
    profile.is_email_verified를 갱신한다 — 과거 더미 이메일 사용자가 올바른
    이메일로 교체할 수 있도록 입력 필드를 편집 가능하게 둔다.
    이미 인증됐거나 소셜 계정이 연결돼 있으면 홈으로 보내요.
    """
    user = request.user
    profile = getattr(user, 'profile', None)
    if user.social_identities.exists() or (profile and profile.is_email_verified):
        return redirect('community:index')

    # 더미/플레이스홀더 이메일(빈 값·@kakao.user·@ 없음)이면 비워서 새 입력을 유도
    current = (user.email or '').strip()
    looks_dummy = (not current) or current.endswith('@kakao.user') or '@' not in current
    return render(request, 'common/force_email_verification.html', {
        'current_email': '' if looks_dummy else current,
        'looks_dummy': looks_dummy,
    })


def _signup_ctx(form, next_url='/'):
    """가입 화면 컨텍스트 — 약관 본문은 common.legal 의 최신 공고본."""
    return {'form': form, 'next': next_url,
            'verification_code_length': EmailVerification.CODE_LENGTH,
            'terms_template': legal.info('terms', legal.latest('terms'))['template']}


def signup_with_email_verification(request):
    """이메일 인증이 포함된 회원가입"""
    next_url = auth_destination(request)
    if request.method == "POST":
        form = UserForm(request.POST)
        # 필수 동의(만 14세 이상·이용약관·개인정보 수집·이용)는 화면 체크와 별개로 서버에서도 확인한다
        if not all(request.POST.get(k) for k in ('agree_age', 'agree_terms', 'agree_privacy')):
            messages.error(request, '만 14세 이상 확인, 이용약관, 개인정보 수집·이용에 모두 동의해야 가입할 수 있습니다.')
            return render(request, 'common/signup_with_verification.html', _signup_ctx(form, next_url))
        # 인증을 마친 주소인지 먼저 봐요. 양식의 '이미 사용 중' 검사가 가입 여부를 알려 주지 않게요(run-4 3번).
        posted_email = (request.POST.get('email') or '').strip().lower()
        if not EmailVerification.objects.filter(email=posted_email, is_verified=True).exists():
            messages.error(request, '이메일 인증을 먼저 완료해주세요.')
            # 입력값이 든 양식을 그리면 검증(중복 검사)이 돌아요. 값만 채운 양식으로 돌려보내요.
            refill = UserForm(initial={k: request.POST.get(k, '') for k in ('username', 'email', 'nickname')})
            return render(request, 'common/signup_with_verification.html', _signup_ctx(refill, next_url))
        if form.is_valid():
            email = form.cleaned_data.get('email')

            # 이메일 인증 확인
            verification = EmailVerification.objects.filter(
                email=email,
                is_verified=True
            ).order_by('-verified_at').first()

            if not verification:
                messages.error(request, '이메일 인증을 먼저 완료해주세요.')
                return render(request, 'common/signup_with_verification.html', _signup_ctx(form, next_url))

            # 인증 후 30분 이내인지 확인 (보안상)
            from datetime import timedelta
            if timezone.now() > verification.verified_at + timedelta(minutes=30):
                messages.error(request, '이메일 인증이 만료되었습니다. 다시 인증해주세요.')
                verification.delete()
                return render(request, 'common/signup_with_verification.html', _signup_ctx(form, next_url))

            # 사용자 생성
            user = form.save()

            # 프로필 생성 및 이메일 인증 상태 설정
            nickname = form.cleaned_data.get('nickname')
            profile, created = Profile.objects.get_or_create(user=user)
            if nickname:
                profile.nickname = nickname
            profile.is_email_verified = True  # 이메일 인증 완료
            profile.terms_agreed_at = timezone.now()      # 동의 사실 기록(입증용)
            profile.terms_version = legal.consent_version()
            profile.save()

            # 인증 기록 삭제
            verification.delete()

            # 자동 로그인
            username = form.cleaned_data.get('username')
            raw_password = form.cleaned_data.get('password1')
            user = authenticate(username=username, password=raw_password)
            login(request, user)

            messages.success(request, '회원가입이 완료되었습니다! 테크창에 오신 것을 환영합니다.')
            return redirect(next_url)
    else:
        form = UserForm()

    return render(request, 'common/signup_with_verification.html', _signup_ctx(form, next_url))


# ==================== 관리자 기능 ====================

from functools import wraps
from django.http import HttpResponseForbidden
from django.db.models import Q, Count


def admin_required(view_func):
    """관리자 권한 + 이메일 OTP 재인증을 요구하는 데코레이터.

    관리 화면은 모두 같은 경계다 — 전에는 대시보드·모니터·로그만 OTP 를 확인하고 회원·IP·포트폴리오
    관리는 로그인만 봐서, 인증 시간이 지나도 이 화면들로는 계속 다닐 수 있었다(2026-11-16 확인).
    """
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, '로그인이 필요합니다.')
            return redirect('common:login')
        if not request.user.is_staff and not request.user.is_superuser:
            messages.error(request, '관리자 권한이 필요합니다.')
            return redirect('community:index')
        expired = admin_otp_gate(request)
        if expired is not None:
            return expired
        return view_func(request, *args, **kwargs)
    return wrapper


# ====================================================================== #
#  관리자 대시보드 2차 인증 (이메일 OTP 또는 TOTP + IP 바인딩)
# ====================================================================== #
ADMIN_OTP_WINDOW_SECONDS   = 30 * 60   # 재인증 유지 시간 (이 안에서는 메일 재발송 없음)
ADMIN_OTP_CODE_TTL_SECONDS = 10 * 60   # 발송된 코드 유효 시간
ADMIN_OTP_RESEND_COOLDOWN  = 60        # 재발송 최소 간격
ADMIN_OTP_MAX_ATTEMPTS     = 5         # 코드 검증 시도 제한


def _client_ip(request):
    """클라이언트 IP. nginx 프록시 환경에서 보안 미들웨어와 동일 규칙(XFF 마지막 값)."""
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        ip = xff.split(',')[-1].strip()
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip or '0.0.0.0'


def _admin_otp_recipient():
    """OTP 수신 이메일 — .env DJANGO_ADMIN_EMAIL 고정 (없으면 settings.ADMINS)."""
    import os
    rcpt = os.environ.get('DJANGO_ADMIN_EMAIL', '').strip()
    if not rcpt and getattr(settings, 'ADMINS', None):
        rcpt = settings.ADMINS[0][1]
    return rcpt


def _generate_admin_otp(length=8):
    """영문 대소문자+숫자 혼합 8자리. 혼동 문자(O,I,l,0,1) 제외, 최소 1영문+1숫자 보장."""
    import secrets
    import string
    letters = ''.join(c for c in string.ascii_letters if c not in 'OIl')
    digits = ''.join(c for c in string.digits if c not in '01')
    alphabet = letters + digits
    while True:
        code = ''.join(secrets.choice(alphabet) for _ in range(length))
        if any(c in letters for c in code) and any(c in digits for c in code):
            return code


def _admin_otp_session_ok(request):
    """현재 세션이 OTP 인증 상태이고, 인증한 IP와 현재 접속 IP가 일치하는가.

    검증 로직은 보안 미들웨어와 공유한다(common.admin_security) — 인증된
    관리자 IP를 의심 분류에서 제외하는 데 동일 기준을 사용하기 위함.
    """
    from common.admin_security import admin_otp_session_valid
    return admin_otp_session_valid(request.session, _client_ip(request))


def _wants_json(request):
    accept = request.headers.get('Accept', '')
    return (request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            or ('application/json' in accept and 'text/html' not in accept))


def admin_otp_gate(request):
    """OTP 인증이 유효하면 None(남은 시간을 request.admin_otp_left 에 둔다), 아니면 재인증으로 보내는 응답.

    - 화면(GET): 인증 뒤 보던 주소로 돌아온다.
    - 버튼(POST 등): 만료된 요청은 처리하지 않는다. 인증 뒤 원래 화면으로 돌아와 다시 누르게 한다
      (POST 주소로 돌아가면 GET 이 되어 405 가 난다).
    - 폴링(JSON): 리다이렉트 대신 403 JSON — 화면 스크립트가 받아 재인증 화면으로 보낸다.
    """
    import time
    if _admin_otp_session_ok(request):
        # 마지막 사용 후 30분(2026-11-28): 화면을 열거나 버튼을 누르면 연장한다. 자동 갱신(JSON GET 폴링)은
        # 사용이 아니라 빼요 — 넣으면 탭만 열어 둬도 인증이 끝나지 않아요.
        session = getattr(request, 'session', None)
        if session is not None and not (request.method in ('GET', 'HEAD') and _wants_json(request)):
            session['admin_otp_until'] = time.time() + ADMIN_OTP_WINDOW_SECONDS
        request.admin_otp_left = max(int(getattr(request, 'session', {}).get('admin_otp_until', 0) - time.time()), 0)
        return None
    otp_url = reverse('common:admin_otp')
    if request.method in ('GET', 'HEAD') and not _wants_json(request):
        request.session['admin_otp_next'] = request.get_full_path()
        return redirect(otp_url)
    referer = request.headers.get('Referer', '')
    back = referer if referer and url_has_allowed_host_and_scheme(
        referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()) else ''
    if back:
        from urllib.parse import urlsplit
        parts = urlsplit(back)
        back = parts.path + (('?' + parts.query) if parts.query else '')
    request.session['admin_otp_next'] = back or reverse('common:admin_dashboard')
    if _wants_json(request):
        return JsonResponse({'available': False, 'lines': [], 'success': False, 'error': 'reauth_required',
                             'otp_required': True, 'redirect': otp_url,
                             'message': '관리자 인증 시간이 지났어요. 다시 인증해 주세요.'}, status=403)
    messages.warning(request, '관리자 인증 시간이 지나 요청을 처리하지 않았어요. 다시 인증한 뒤 한 번 더 진행해 주세요.')
    return redirect(otp_url)


@admin_required
@require_POST
def admin_otp_keepalive(request):
    """한 화면에서 입력·클릭이 이어질 때 화면 스크립트가 보내는 '사용 중' 신호 — 통과하면 admin_otp_gate 가 연장한다."""
    return JsonResponse({'success': True, 'left': request.admin_otp_left})


def admin_otp_required(view_func):
    """관리자 권한과 IP에 연결된 2차 인증을 요구해요."""
    return admin_required(view_func)


def _complete_admin_otp(request, ip, *, method):
    request.session['admin_otp_until'] = time.time() + ADMIN_OTP_WINDOW_SECONDS
    request.session['admin_otp_ip'] = ip
    request.session['admin_otp_method'] = method
    request.session.pop('admin_otp_next', None)
    request.session.pop('admin_otp_pending', None)
    details = {'method': method} if method == 'totp' else {}
    record(request, AccessAction.ADMIN_OTP_SUCCESS, **details)


def admin_otp(request):
    """관리자 대시보드 2차 인증 페이지 — 코드 발송 및 검증 (IP 바인딩)."""
    from django.urls import reverse

    if not request.user.is_authenticated:
        messages.error(request, '로그인이 필요합니다.')
        return redirect('common:login')
    if not request.user.is_staff and not request.user.is_superuser:
        messages.error(request, '관리자 권한이 필요합니다.')
        return redirect('community:index')

    ip = _client_ip(request)
    next_url = request.session.get('admin_otp_next') or reverse('common:admin_dashboard')
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = reverse('common:admin_dashboard')

    # 이미 인증된 상태(IP 일치 + 유효시간 내)면 바로 통과
    if _admin_otp_session_ok(request):
        return redirect(next_url)

    if settings.ADMIN_TOTP_KEY:
        from .admin_totp import totp_challenge
        from .models import AdminTOTPDevice

        device = AdminTOTPDevice.objects.filter(user=request.user, confirmed_at__isnull=False).first()
        if device:
            return totp_challenge(request, device, next_url, ip)

    recipient = _admin_otp_recipient()
    # 펜딩 코드/쿨다운은 세션(DB 백엔드, 워커 간 공유)에 저장한다.
    # CACHES가 LocMemCache(프로세스별)라 gunicorn 멀티워커에서는 발송 워커와
    # 검증 워커가 달라 캐시 기반 코드가 유실될 수 있으므로 세션을 사용한다.
    if request.session.get('admin_otp_sent_at') or request.session.get('admin_otp_pending'):
        request.session['admin_otp_auto_send_attempted'] = True

    def _send_code(force=False):
        # 실패한 첫 발송도 자동 재시도하지 않는다. 이후 발송은 재발송 POST로만 한다.
        request.session['admin_otp_auto_send_attempted'] = True
        if not recipient:
            messages.error(request, '관리자 수신 이메일(.env DJANGO_ADMIN_EMAIL)이 설정되지 않았습니다.')
            return 'nomail'
        last_attempt = max(request.session.get('admin_otp_sent_at', 0),
                           request.session.get('admin_otp_attempted_at', 0))
        if not force and (time.time() - last_attempt) < ADMIN_OTP_RESEND_COOLDOWN:
            return 'cooldown'  # 쿨다운 중 — 기존 코드 유지(새로고침 시 메일 폭주 방지)
        request.session['admin_otp_attempted_at'] = time.time()
        code = _generate_admin_otp()
        request.session['admin_otp_pending'] = {
            'code': code, 'ip': ip, 'attempts': 0,
            'exp': time.time() + ADMIN_OTP_CODE_TTL_SECONDS,
        }
        body = (
            '테크창 관리자 대시보드 접속 인증 코드입니다.\n\n'
            f'인증코드: {code}\n\n'
            f'요청 IP: {ip}\n'
            f'유효시간: {ADMIN_OTP_CODE_TTL_SECONDS // 60}분 · 마지막 사용 후 {ADMIN_OTP_WINDOW_SECONDS // 60}분간 유지\n\n'
            '본인이 요청하지 않았다면 코드를 입력하지 말고 즉시 비밀번호를 변경하세요.'
        )
        try:
            send_mail(
                subject='[테크창] 관리자 대시보드 인증 코드',
                message=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient],
                fail_silently=False,
            )
        except Exception as exc:
            logger.exception('관리자 OTP 이메일 발송 실패')
            request.session.pop('admin_otp_pending', None)
            message = (EMAIL_SENDING_LIMIT_MESSAGE if _email_sending_limit_reached(exc)
                       else '인증 코드 발송에 실패했습니다. 잠시 후 다시 시도해주세요.')
            messages.error(request, message)
            return 'error'
        request.session['admin_otp_sent_at'] = time.time()
        logger.warning('관리자 OTP 발송: user=%s ip=%s', request.user.username, ip)
        return 'sent'

    def _get_pending():
        p = request.session.get('admin_otp_pending')
        if not p:
            return None
        if time.time() >= p.get('exp', 0):  # 만료
            request.session.pop('admin_otp_pending', None)
            return None
        return p

    if request.method == 'POST':
        action = request.POST.get('action', 'verify')

        if action == 'resend':
            status = _send_code(force=False)
            if status == 'sent':
                messages.success(request, '인증 코드를 발송했습니다. 이메일을 확인해주세요.')
            elif status == 'cooldown':
                messages.info(request, '발송 요청 후 60초가 지나야 다시 요청할 수 있어요. 이메일을 확인하거나 잠시 후 다시 시도해 주세요.')
            return redirect('common:admin_otp')

        # 코드 검증
        submitted = (request.POST.get('code') or '').strip()
        pending = _get_pending()
        if not pending:
            record(request, AccessAction.ADMIN_OTP_FAILURE, reason='expired')
            messages.error(request, '인증 코드가 만료되었습니다. 코드를 다시 받아주세요.')
            return redirect('common:admin_otp')
        if pending.get('ip') != ip:
            # 코드를 요청한 IP와 다른 IP에서의 검증 시도 → 철저히 차단.
            # (코드는 삭제하지 않는다: 정당한 IP의 관리자가 계속 사용할 수 있어야 하고,
            #  코드 값 비교 자체를 하지 않으므로 타 IP에서의 무차별 대입은 무의미하다.)
            logger.warning('관리자 OTP IP 불일치 차단: user=%s req_ip=%s code_ip=%s',
                           request.user.username, ip, pending.get('ip'))
            record(request, AccessAction.ADMIN_OTP_FAILURE, reason='ip_mismatch')
            messages.error(request, '인증을 요청한 IP와 접속 IP가 일치하지 않아 차단되었습니다.')
            return redirect('common:admin_otp')
        if pending.get('attempts', 0) >= ADMIN_OTP_MAX_ATTEMPTS:
            request.session.pop('admin_otp_pending', None)
            record(request, AccessAction.ADMIN_OTP_FAILURE, reason='attempt_limit')
            messages.error(request, '시도 횟수를 초과했습니다. 코드를 다시 받아주세요.')
            return redirect('common:admin_otp')

        if submitted.isascii() and secrets.compare_digest(str(pending.get('code', '')), submitted):
            # 발송 이력은 로그아웃까지 유지해 인증 만료 후에도 자동 재발송하지 않는다.
            _complete_admin_otp(request, ip, method='email')
            messages.success(request, '인증되었습니다.')
            return redirect(next_url)

        pending['attempts'] = pending.get('attempts', 0) + 1
        remaining = max(ADMIN_OTP_MAX_ATTEMPTS - pending['attempts'], 0)
        request.session['admin_otp_pending'] = pending
        record(request, AccessAction.ADMIN_OTP_FAILURE, reason='bad_code')
        messages.error(request, f'인증 코드가 올바르지 않습니다. (남은 시도 {remaining}회)')
        return redirect('common:admin_otp')

    # 같은 로그인 세션에서 최초 진입 때만 자동 발송한다.
    # 기존 세션의 발송 이력도 존중하며, 만료·실패·새로고침은 재발송 사유가 아니다.
    if (request.method == 'GET'
            and not request.session.get('admin_otp_auto_send_attempted')
            and not request.session.get('admin_otp_sent_at')
            and not request.session.get('admin_otp_pending')):
        _send_code(force=False)

    masked = ''
    if recipient and '@' in recipient:
        name, domain = recipient.split('@', 1)
        masked = (name[:2] + '***') if len(name) > 2 else (name[:1] + '***')
        masked += '@' + domain

    return render(request, 'common/admin_otp.html', {
        'recipient_masked': masked,
        'window_minutes': ADMIN_OTP_WINDOW_SECONDS // 60,
        'code_ttl_minutes': ADMIN_OTP_CODE_TTL_SECONDS // 60,
        'client_ip': ip,
    })


@admin_otp_required
def admin_dashboard(request):
    """관리자 대시보드"""
    # 통계 정보
    total_users = User.objects.count()
    active_users = User.objects.filter(is_active=True).count()

    # 회원 등급별 통계
    from common.models import Profile
    rank_stats = Profile.objects.values('rank').annotate(count=Count('rank'))

    # 이메일 인증 통계
    email_verified_users = Profile.objects.filter(is_email_verified=True).count()

    # 최근 가입 사용자
    recent_users = User.objects.select_related('profile').prefetch_related('social_identities').order_by('-date_joined')[:10]

    # 칼럼 자동 작성 내역 (테크창 연구팀 봇)
    from community.models import Question
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    bot_cols = Question.objects.filter(
        is_deleted=False, author__username='techchang연구팀'
    ).select_related('category')
    column_total = bot_cols.count()
    column_week = bot_cols.filter(create_date__date__gte=week_ago).count()
    column_today = bot_cols.filter(create_date__date=today).count()
    recent_columns = bot_cols.order_by('-create_date')[:10]

    # 포트폴리오 게시 승인 대기 건수
    from community.models import Portfolio, PortfolioCollection
    portfolio_pending_count = (
        PortfolioCollection.objects.filter(approval_status='pending').count()
        + Portfolio.objects.filter(approval_status='pending').count()
    )

    # 연구실: 결정 대기 안건 + 검수 대기 칼럼
    from office.models import ColumnDraft, Decision
    office_pending_count = (
        Decision.objects.filter(chosen_key='').count()
        + ColumnDraft.objects.filter(status=ColumnDraft.STATUS_HOLD).count()
    )

    from common.models import SiteFeedback

    context = {
        'feedback_unread_count': SiteFeedback.objects.filter(is_read=False).count(),
        'office_pending_count': office_pending_count,
        'total_users': total_users,
        'active_users': active_users,
        'inactive_users': total_users - active_users,
        'email_verified_users': email_verified_users,
        'rank_stats': rank_stats,
        'recent_users': recent_users,
        'column_total': column_total,
        'column_week': column_week,
        'column_today': column_today,
        'recent_columns': recent_columns,
        'portfolio_pending_count': portfolio_pending_count,
    }

    return render(request, 'common/admin_dashboard.html', context)


# ====================================================================== #
#  포트폴리오 게시 승인 - 장난성 포트폴리오 방지
#  구성원이 게시 요청한 포트폴리오를 관리자가 내용 검토 후 승인/반려한다.
#  승인되어야만 구성원 목록 및 상세 페이지에 공개된다.
# ====================================================================== #
def _get_portfolio_for_review(kind, obj_id):
    """kind('collection' | 'legacy')에 따라 승인 대상 객체를 반환."""
    from community.models import Portfolio, PortfolioCollection
    if kind == 'collection':
        return get_object_or_404(PortfolioCollection, id=obj_id)
    elif kind == 'legacy':
        return get_object_or_404(Portfolio, id=obj_id)
    return None


@admin_required
def admin_portfolio_approval(request):
    """포트폴리오 게시 승인 대기 목록"""
    from community.models import Portfolio, PortfolioCollection
    from community.portfolio_security import with_html_summary

    pending_collections = with_html_summary(PortfolioCollection.objects.filter(
        approval_status='pending'
    )).select_related('user').order_by('approval_requested_at')

    pending_legacy = Portfolio.objects.filter(
        approval_status='pending'
    ).select_related('user').order_by('approval_requested_at')

    # 현재 승인되어 공개 중인 포트폴리오 (사유와 함께 회수 가능)
    approved_collections = with_html_summary(PortfolioCollection.objects.filter(
        approval_status='approved'
    )).select_related('user', 'reviewed_by').order_by('-reviewed_at')

    approved_legacy = Portfolio.objects.filter(
        approval_status='approved'
    ).select_related('user', 'reviewed_by').order_by('-reviewed_at')

    # 최근 처리 내역 (승인/반려) - 신규 컬렉션 + 레거시 포트폴리오 통합
    recent_collections = PortfolioCollection.objects.filter(
        approval_status__in=['approved', 'rejected']
    ).select_related('user', 'reviewed_by').defer('html_content').order_by('-reviewed_at')

    recent_legacy = Portfolio.objects.filter(
        approval_status__in=['approved', 'rejected']
    ).select_related('user', 'reviewed_by').order_by('-reviewed_at')

    recent_items = []
    for c in recent_collections:
        recent_items.append({
            'name': c.portfolio_name,
            'is_legacy': False,
            'username': c.user.username,
            'approval_status': c.approval_status,
            'rejection_reason': c.rejection_reason,
            'reviewed_by': c.reviewed_by,
            'reviewed_at': c.reviewed_at,
        })
    for p in recent_legacy:
        recent_items.append({
            'name': '%s의 포트폴리오' % p.get_display_name(),
            'is_legacy': True,
            'username': p.user.username,
            'approval_status': p.approval_status,
            'rejection_reason': p.rejection_reason,
            'reviewed_by': p.reviewed_by,
            'reviewed_at': p.reviewed_at,
        })

    # 검토일 기준 최신순 정렬 (검토일 없는 항목은 뒤로)
    from datetime import datetime, timezone as _tz
    recent_items.sort(
        key=lambda x: x['reviewed_at'] or datetime.min.replace(tzinfo=_tz.utc),
        reverse=True,
    )
    recent_items = recent_items[:20]

    context = {
        'pending_collections': pending_collections,
        'pending_legacy': pending_legacy,
        'pending_count': pending_collections.count() + pending_legacy.count(),
        'approved_collections': approved_collections,
        'approved_legacy': approved_legacy,
        'approved_count': approved_collections.count() + approved_legacy.count(),
        'recent_items': recent_items,
    }
    return render(request, 'common/admin_portfolio_approval.html', context)


@admin_required
@require_POST
def admin_portfolio_approve(request, kind, obj_id):
    """포트폴리오 게시 승인"""
    obj = _get_portfolio_for_review(kind, obj_id)
    if obj is None:
        messages.error(request, '유효하지 않은 요청입니다.')
        return redirect('common:admin_portfolio_approval')

    obj.approval_status = 'approved'
    obj.reviewed_at = timezone.now()
    obj.reviewed_by = request.user
    obj.rejection_reason = ''
    if kind == 'collection':
        obj.is_published = True
        obj.save(update_fields=['approval_status', 'reviewed_at', 'reviewed_by', 'rejection_reason', 'is_published'])
        name = obj.portfolio_name
    else:
        obj.is_public = True
        obj.save(update_fields=['approval_status', 'reviewed_at', 'reviewed_by', 'rejection_reason', 'is_public'])
        name = f'{obj.user.username}의 포트폴리오'

    record(request, AccessAction.PORTFOLIO_APPROVE, target=obj.user, kind=kind, object_id=obj.pk)
    messages.success(request, f'"{name}"을(를) 승인하여 공개했습니다.')
    return redirect('common:admin_portfolio_approval')


@admin_required
@require_POST
def admin_portfolio_reject(request, kind, obj_id):
    """포트폴리오 게시 반려"""
    obj = _get_portfolio_for_review(kind, obj_id)
    if obj is None:
        messages.error(request, '유효하지 않은 요청입니다.')
        return redirect('common:admin_portfolio_approval')

    reason = request.POST.get('reason', '').strip()
    was_approved = obj.approval_status == 'approved'

    obj.approval_status = 'rejected'
    obj.reviewed_at = timezone.now()
    obj.reviewed_by = request.user
    obj.rejection_reason = reason
    if kind == 'collection':
        obj.is_published = False
        obj.save(update_fields=['approval_status', 'reviewed_at', 'reviewed_by', 'rejection_reason', 'is_published'])
        name = obj.portfolio_name
    else:
        obj.is_public = False
        obj.save(update_fields=['approval_status', 'reviewed_at', 'reviewed_by', 'rejection_reason', 'is_public'])
        name = f'{obj.user.username}의 포트폴리오'

    record(request, AccessAction.PORTFOLIO_REJECT, target=obj.user, kind=kind, object_id=obj.pk)
    if was_approved:
        messages.success(request, f'"{name}"의 게시를 회수하여 비공개로 전환했습니다. 작성자는 수정 후 다시 게시 요청을 해야 합니다.')
    else:
        messages.success(request, f'"{name}"을(를) 반려했습니다.')
    return redirect('common:admin_portfolio_approval')


@admin_required
@require_POST
def finding_approve(request, finding_id):
    """AI 지적사항을 정비 작업으로 등록한다."""
    from .models import LogFinding

    finding = LogFinding.objects.filter(pk=finding_id).first()
    if finding is None:
        messages.error(request, '존재하지 않는 지적사항입니다.')
        return redirect(reverse('office:admin') + '#crew')

    if finding.status != LogFinding.STATUS_PENDING:
        messages.info(request, '이미 처리한 지적사항입니다.')
        return redirect(reverse('office:admin') + '#crew')

    finding.status = LogFinding.STATUS_APPROVED
    finding.decided_at = timezone.now()
    finding.decided_by = request.user

    # 정비반(office.Task)으로 넘긴다 — 서버에서 패치를 만들고 PR 까지 간다.
    # (구 방식인 GitHub Actions repository_dispatch 는 턴 제한으로 중간에 끊겨 폐지)
    from office.models import Task, WorkLog
    task = Task.objects.filter(finding=finding).first()
    if task is None:
        task = Task.objects.create(
            source=Task.SRC_FINDING, finding=finding, kind=Task.KIND_BUG,
            priority='P1' if (finding.severity or '').strip() == '심각' else 'P2',
            title=finding.title[:300],
            body=f'추정 원인: {finding.cause}\n권장 조치: {finding.action}\n심각도: {finding.severity}',
        )
        WorkLog.objects.create(agent='coding', action='crew',
                               text=f'정비 백로그 등록 #{task.id} (로그 지적 #{finding.id}): {task.title}')
    finding.status = LogFinding.STATUS_DISPATCHED
    finding.note = f'정비반 작업 카드 #{task.id} 등록'
    finding.pr_url = ''
    finding.save(update_fields=['status', 'decided_at', 'decided_by', 'note', 'pr_url'])
    messages.success(request, f'"{finding.title}"을(를) 정비 작업 #{task.id}로 등록했습니다.')
    return redirect(reverse('office:admin') + '#crew')


@admin_required
@require_POST
def finding_reject(request, finding_id):
    """AI 지적사항 거부."""
    from .models import LogFinding

    finding = LogFinding.objects.filter(pk=finding_id).first()
    if finding is None:
        messages.error(request, '존재하지 않는 지적사항입니다.')
        return redirect(reverse('office:admin') + '#crew')

    if finding.status != LogFinding.STATUS_PENDING:
        messages.info(request, '이미 처리한 지적사항입니다.')
        return redirect(reverse('office:admin') + '#crew')

    finding.status = LogFinding.STATUS_REJECTED
    finding.decided_at = timezone.now()
    finding.decided_by = request.user
    finding.note = request.POST.get('reason', '').strip()[:300]
    finding.save(update_fields=['status', 'decided_at', 'decided_by', 'note'])
    messages.success(request, f'"{finding.title}"을(를) 거부했습니다.')
    return redirect(reverse('office:admin') + '#crew')


@admin_required
def admin_user_list(request):
    """사용자 목록 관리"""
    # 검색 및 필터링
    search_query = request.GET.get('search', '')
    rank_filter = request.GET.get('rank', '')
    status_filter = request.GET.get('status', '')

    users = User.objects.select_related('profile').prefetch_related('social_identities').order_by('-date_joined')

    # 검색
    if search_query:
        users = users.filter(
            Q(username__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(profile__nickname__icontains=search_query)
        )

    # 회원 등급 필터
    if rank_filter:
        users = users.filter(profile__rank=rank_filter)

    # 활성화 상태 필터
    if status_filter == 'active':
        users = users.filter(is_active=True)
    elif status_filter == 'inactive':
        users = users.filter(is_active=False)

    # 페이지네이션
    from django.core.paginator import Paginator
    paginator = Paginator(users, 20)  # 페이지당 20명
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'search_query': search_query,
        'rank_filter': rank_filter,
        'status_filter': status_filter,
        'rank_choices': Profile.RANK_CHOICES,
    }

    record(request, AccessAction.USER_LIST, has_query=bool(search_query), result_count=paginator.count)
    return render(request, 'common/admin_user_list.html', context)


def _outranked(request, user):
    """staff 는 최고 관리자(superuser) 계정을 바꿀 수 없어요.
    2026-11-24 2차 점검: staff 가 superuser 비밀번호·이메일을 바꿔 최고 관리자 권한(OTP 메일 포함)을 가질 수 있었어요."""
    return user.is_superuser and not request.user.is_superuser


@admin_required
@require_POST
def admin_change_rank(request, user_id):
    """사용자 등급 변경"""
    user = get_object_or_404(User, id=user_id)
    if _outranked(request, user):
        return JsonResponse({'success': False, 'message': '최고 관리자 계정은 최고 관리자만 바꿀 수 있어요.'}, status=403)
    new_rank = request.POST.get('rank')

    if new_rank not in dict(Profile.RANK_CHOICES).keys():
        return JsonResponse({'success': False, 'message': '유효하지 않은 등급입니다.'})

    profile, created = Profile.objects.get_or_create(user=user)
    previous_rank = profile.rank
    old_rank = profile.rank_display
    profile.rank = new_rank
    profile.save()

    record(request, AccessAction.RANK_CHANGE, target=user, before=previous_rank, after=profile.rank)
    messages.success(request, f'{user.username}님의 등급이 {old_rank}에서 {profile.rank_display}(으)로 변경되었습니다.')

    return JsonResponse({
        'success': True,
        'message': '등급이 변경되었습니다.',
        'new_rank': profile.rank_display,
        'new_rank_class': profile.rank_badge_class
    })


@admin_required
@require_POST
def admin_toggle_active(request, user_id):
    """사용자 활성화/비활성화"""
    user = get_object_or_404(User, id=user_id)

    # 자기 자신은 비활성화할 수 없음
    if user.id == request.user.id:
        return JsonResponse({'success': False, 'message': '자기 자신은 비활성화할 수 없습니다.'})

    # 슈퍼유저는 비활성화할 수 없음
    if user.is_superuser:
        return JsonResponse({'success': False, 'message': '슈퍼유저는 비활성화할 수 없습니다.'})

    user.is_active = not user.is_active
    user.save()

    record(request, AccessAction.ACTIVE_CHANGE, target=user, active=user.is_active)
    status = '활성화' if user.is_active else '비활성화'
    messages.success(request, f'{user.username}님이 {status}되었습니다.')

    return JsonResponse({
        'success': True,
        'message': f'사용자가 {status}되었습니다.',
        'is_active': user.is_active
    })


@admin_required
def admin_user_detail(request, user_id):
    """사용자 상세 정보 및 수정"""
    user = get_object_or_404(User, id=user_id)
    profile, created = Profile.objects.get_or_create(user=user)

    blocked = request.method == 'POST' and _outranked(request, user)
    if blocked:
        messages.error(request, '최고 관리자 계정은 최고 관리자만 바꿀 수 있어요.')

    if request.method == 'POST' and not blocked:
        # 비밀번호 재설정 (선택적)
        pwd1 = request.POST.get('new_password', '').strip()
        pwd2 = request.POST.get('new_password_confirm', '').strip()

        if request.POST.get('action') == 'password' and not (pwd1 and pwd2):
            messages.error(request, '새 비밀번호와 확인 값을 모두 입력해 주세요.')
            return redirect('common:admin_user_detail', user_id=user.id)

        if pwd1 or pwd2:
            if pwd1 != pwd2:
                messages.error(request, '새 비밀번호가 일치하지 않습니다.')
                return redirect('common:admin_user_detail', user_id=user.id)
            if len(pwd1) < 8:
                messages.error(request, '비밀번호는 8자 이상이어야 합니다.')
                return redirect('common:admin_user_detail', user_id=user.id)
            user.set_password(pwd1)
            user.save(update_fields=['password'])
            record(request, AccessAction.PASSWORD_RESET, target=user, fields=['password'])
            if user.pk == request.user.pk:
                from django.contrib.auth import update_session_auth_hash
                update_session_auth_hash(request, user)
            messages.success(request, f'{user.username}님의 비밀번호가 재설정되었습니다.')
            return redirect('common:admin_user_detail', user_id=user.id)

        previous = {'nickname': profile.nickname, 'email': user.email, 'rank': profile.rank, 'is_staff': user.is_staff}
        # 닉네임 수정
        nickname = request.POST.get('nickname', '').strip()
        profile.nickname = nickname

        # 이메일 수정
        email = request.POST.get('email', '').strip()
        if email:
            user.email = email

        # 등급 수정
        rank = request.POST.get('rank')
        if rank in dict(Profile.RANK_CHOICES).keys():
            profile.rank = rank

        # staff 권한 수정
        if request.user.is_superuser:
            is_staff = request.POST.get('is_staff') == 'on'
            user.is_staff = is_staff

        user.save()
        profile.save()

        current = {'nickname': profile.nickname, 'email': user.email, 'rank': profile.rank, 'is_staff': user.is_staff}
        changed = [field for field in previous if previous[field] != current[field]]
        if changed:
            action = AccessAction.USER_EDIT
            detail = {'fields': changed}
            if 'rank' in changed:
                action = AccessAction.RANK_CHANGE
                detail.update(rank_before=previous['rank'], rank_after=current['rank'])
            if 'is_staff' in changed:
                action = AccessAction.PRIVILEGE_CHANGE
                detail.update(staff_before=previous['is_staff'], staff_after=current['is_staff'])
            record(request, action, target=user, **detail)

        messages.success(request, f'{user.username}님의 정보가 수정되었습니다.')
        return redirect('common:admin_user_detail', user_id=user.id)

    # 사용자 활동 통계
    from community.models import Question, Answer, Comment
    question_count = Question.objects.filter(author=user).count()
    answer_count = Answer.objects.filter(author=user).count()
    comment_count = Comment.objects.filter(author=user).count()

    context = {
        'target_user': user,
        'profile': profile,
        'rank_choices': Profile.RANK_CHOICES,
        'can_edit': not _outranked(request, user),
        'question_count': question_count,
        'answer_count': answer_count,
        'comment_count': comment_count,
    }

    if request.method == 'GET':
        record(request, AccessAction.USER_VIEW, target=user)
    return render(request, 'common/admin_user_detail.html', context, status=403 if blocked else 200)


@login_required
@require_POST
def daily_checkin(request):
    """일일 출석 체크"""
    from .models import DailyCheckIn, PointHistory, Profile
    from datetime import date
    from django.http import JsonResponse
    from django.db import transaction

    # AJAX 요청인지 확인
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.content_type == 'application/json'

    today = date.today()
    user = request.user

    # 프로필 확인 및 생성
    profile, _ = Profile.objects.get_or_create(user=user)

    # atomic + get_or_create로 동시 요청 중복 지급 방지
    with transaction.atomic():
        checkin, created = DailyCheckIn.objects.get_or_create(
            user=user,
            check_in_date=today,
            defaults={'points_earned': 5}
        )

    if not created:
        if is_ajax:
            return JsonResponse({
                'success': False,
                'message': '오늘 이미 출석체크를 완료했습니다!'
            })
        messages.warning(request, '오늘 이미 출석체크를 완료했습니다!')
    else:
        points_earned = checkin.points_earned
        award_points(
            user=user,
            amount=points_earned,
            description='일일 출석 체크',
            reason='checkin'
        )

        if is_ajax:
            return JsonResponse({
                'success': True,
                'message': '출석 체크 완료!',
                'points': points_earned
            })
        messages.success(request, f'출석 체크 완료! {points_earned} 포인트를 획득했습니다!')

    return redirect('community:index')


@login_required
def emoticon_shop(request):
    """이모티콘 상점"""
    from .models import Emoticon, UserEmoticon, Profile

    # 프로필 확인 및 생성
    profile, _ = Profile.objects.get_or_create(user=request.user)

    # 판매 중인 이모티콘 목록
    emoticons = Emoticon.objects.filter(is_available=True).order_by('price')

    # 사용자가 구매한 이모티콘 목록
    owned_emoticon_ids = UserEmoticon.objects.filter(
        user=request.user
    ).values_list('emoticon_id', flat=True)

    context = {
        'emoticons': emoticons,
        'owned_emoticon_ids': list(owned_emoticon_ids),
        'user_points': profile.points,
    }

    return render(request, 'common/emoticon_shop.html', context)


@login_required
@require_POST
def purchase_emoticon(request, emoticon_id):
    """이모티콘 구매"""
    from .models import Emoticon, UserEmoticon, PointHistory, Profile
    from django.db import transaction

    emoticon = get_object_or_404(Emoticon, id=emoticon_id, is_available=True)
    user = request.user

    Profile.objects.get_or_create(user=user)

    # 잔액 확인·차감·구매 기록을 한 잠금 안에서 — 2026-11-24 2차 점검: 확인이 잠금 밖이라 동시 구매 두 건이
    # 같은 잔액으로 통과했고, deduct_points 는 모자란 만큼을 0 으로 깎고 넘어가 공짜 구매가 됐다
    with transaction.atomic():
        profile = Profile.objects.select_for_update().get(user=user)

        # 이미 구매했는지 확인
        if UserEmoticon.objects.filter(user=user, emoticon=emoticon).exists():
            messages.warning(request, '이미 구매한 이모티콘입니다!')
            return redirect('common:emoticon_shop')

        # 포인트가 충분한지 확인
        if profile.points < emoticon.price:
            messages.error(request, f'포인트가 부족합니다! (필요: {emoticon.price}P, 보유: {profile.points}P)')
            return redirect('common:emoticon_shop')

        # 포인트 차감 - 유틸리티 함수 사용(잠금 안이라 잔액이 확인한 값 그대로예요)
        deduct_points(
            user=user,
            amount=emoticon.price,
            description=f'이모티콘 구매: {emoticon.name}',
            reason='purchase'
        )

        # 이모티콘 구매 기록
        UserEmoticon.objects.create(user=user, emoticon=emoticon)

    messages.success(request, f'{emoticon.name} 이모티콘을 구매했습니다!')
    return redirect('common:emoticon_shop')


@login_required
@require_POST
def select_emoticon(request, emoticon_id):
    """이모티콘 선택 (닉네임 옆에 표시)"""
    from .models import Emoticon, UserEmoticon, Profile

    user = request.user

    # 프로필 확인 및 생성
    profile, _ = Profile.objects.get_or_create(user=user)

    if emoticon_id == 0:
        # 이모티콘 해제
        profile.selected_emoticon = None
        profile.save()
        messages.success(request, '이모티콘을 해제했습니다.')
    else:
        emoticon = get_object_or_404(Emoticon, id=emoticon_id)

        # 구매한 이모티콘인지 확인
        if not UserEmoticon.objects.filter(user=user, emoticon=emoticon).exists():
            messages.error(request, '구매하지 않은 이모티콘입니다!')
            return redirect('common:emoticon_shop')

        # 이모티콘 선택
        profile.selected_emoticon = emoticon
        profile.save()
        messages.success(request, f'{emoticon.name} 이모티콘을 선택했습니다!')

    return redirect('common:emoticon_shop')


@login_required
def point_history(request):
    """포인트 히스토리"""
    from .models import PointHistory, Profile
    from django.core.paginator import Paginator

    # 프로필 확인 및 생성
    profile, _ = Profile.objects.get_or_create(user=request.user)

    history_list = PointHistory.objects.filter(user=request.user).order_by('-created_at')

    paginator = Paginator(history_list, 20)
    page = request.GET.get('page', 1)
    page_obj = paginator.get_page(page)

    context = {
        'page_obj': page_obj,
        'user_points': profile.points,
    }

    return render(request, 'common/point_history.html', context)


# ==================== IP 차단 관리 ====================

@admin_required
def admin_blocked_ip_list(request):
    """차단된 IP 목록"""
    from .models import BlockedIP
    from django.core.paginator import Paginator

    # 활성 상태 필터
    status_filter = request.GET.get('status', 'active')
    search_query = request.GET.get('search', '')

    ip_list = BlockedIP.objects.select_related('blocked_by').order_by('-created_at')

    # 상태 필터
    if status_filter == 'active':
        ip_list = ip_list.filter(is_active=True)
    elif status_filter == 'inactive':
        ip_list = ip_list.filter(is_active=False)

    # 검색
    if search_query:
        ip_list = ip_list.filter(
            Q(ip_address__icontains=search_query) |
            Q(reason__icontains=search_query)
        )

    paginator = Paginator(ip_list, 50)
    page = request.GET.get('page', 1)
    page_obj = paginator.get_page(page)

    context = {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'search_query': search_query,
    }

    return render(request, 'common/admin_blocked_ip_list.html', context)


@admin_required
@require_POST
def admin_block_ip(request):
    """IP 차단"""
    from .models import BlockedIP

    ip_address = request.POST.get('ip_address', '').strip()
    reason = request.POST.get('reason', '').strip()

    if not ip_address:
        messages.error(request, 'IP 주소를 입력해주세요.')
        return redirect('common:admin_dashboard')

    # 이미 차단된 IP인지 확인
    existing = BlockedIP.objects.filter(ip_address=ip_address).first()
    if existing:
        if existing.is_active:
            messages.warning(request, f'{ip_address}는 이미 차단된 IP입니다.')
        else:
            # 비활성화된 IP를 다시 활성화
            existing.is_active = True
            existing.reason = reason or '관리자에 의한 재차단'
            existing.blocked_by = request.user
            existing.save()
            record(request, AccessAction.IP_BLOCK, target=ip_address)
            messages.success(request, f'{ip_address}를 다시 차단했습니다.')
        return redirect('common:admin_blocked_ip_list')

    # 새 IP 차단
    BlockedIP.objects.create(
        ip_address=ip_address,
        reason=reason or '관리자에 의한 차단',
        blocked_by=request.user,
        is_active=True
    )

    record(request, AccessAction.IP_BLOCK, target=ip_address)
    messages.success(request, f'{ip_address}를 차단했습니다.')
    return redirect(request.META.get('HTTP_REFERER', 'common:admin_blocked_ip_list'))


@admin_required
@require_POST
def admin_unblock_ip(request, ip_id):
    """IP 차단 해제"""
    from .models import BlockedIP

    blocked_ip = get_object_or_404(BlockedIP, id=ip_id)
    ip_address = blocked_ip.ip_address
    blocked_ip.is_active = False
    blocked_ip.save()

    record(request, AccessAction.IP_UNBLOCK, target=ip_address)
    messages.success(request, f'{ip_address}의 차단을 해제했습니다.')
    return redirect(request.META.get('HTTP_REFERER', 'common:admin_blocked_ip_list'))


# ==================== 비밀번호 찾기 ====================
RESET_SENT_MESSAGE = ('입력한 정보와 일치하는 인증된 계정이 있으면 비밀번호 재설정 링크를 보냈어요. '
                      '메일이 오지 않으면 스팸함을 확인하거나 잠시 뒤 다시 시도해 주세요.')
RESET_ACCOUNT_PER_HOUR = 3
RESET_IP_PER_HOUR = 10


def _reset_quota(request, username):
    """재설정 메일 발송 한도(계정 시간당 3통·IP 시간당 10통). 넘으면 False."""
    import hashlib
    from django.core.cache import caches
    from .login_throttle import client_ip
    store = caches['throttle']
    ident = hashlib.sha256(username.lower().encode('utf-8')).hexdigest()[:32]
    keys = [(f'reset:acct:{ident}', RESET_ACCOUNT_PER_HOUR), (f'reset:ip:{client_ip(request)}', RESET_IP_PER_HOUR)]
    if any((store.get(k) or 0) >= limit for k, limit in keys):
        return False
    for k, _ in keys:
        store.set(k, (store.get(k) or 0) + 1, 3600)
    return True


def password_reset(request):
    """비밀번호 찾기 — 재설정 링크를 메일로 보내요. 비밀번호는 링크를 연 사람이 새로 정할 때만 바뀌어요.

    2026-11-24 점검: 예전엔 아이디·이메일만 맞으면 그 자리에서 임시 비밀번호로 바꿔 메일로 보냈어요. 아이디는
    사이트에 공개되므로 남이 계속 요청해 회원을 로그아웃·잠금시킬 수 있었고(횟수 제한 없음), 성공·실패 문구가 달라
    아이디·이메일 짝이 맞는지도 알려 줬어요. 이제는 결과와 상관없이 같은 안내를 보여 주고, 발송 횟수를 제한해요.
    """
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()[:150]
        email = request.POST.get('email', '').strip().lower()[:254]

        if not username or not email:
            messages.error(request, '사용자명과 이메일을 모두 입력해주세요.')
            return render(request, 'common/password_reset.html')

        if not _reset_quota(request, username):
            messages.error(request, '재설정 요청이 너무 많아요. 1시간 뒤 다시 시도해 주세요.')
            return render(request, 'common/password_reset.html', status=429)

        user = User.objects.filter(username=username, email__iexact=email, is_active=True).first()
        verified = bool(user) and Profile.objects.filter(user=user, is_email_verified=True).exists()
        if verified and user.has_usable_password():
            from django.contrib.auth.tokens import default_token_generator
            from django.utils.encoding import force_bytes
            from django.utils.http import urlsafe_base64_encode
            path = reverse('common:password_reset_confirm', kwargs={
                'uidb64': urlsafe_base64_encode(force_bytes(user.pk)),
                'token': default_token_generator.make_token(user)})
            # 링크 주소는 요청의 Host 가 아니라 고정 주소로 만들어요(Host 헤더로 링크를 바꿔치는 재설정 포이즈닝 방지)
            link = getattr(settings, 'SITE_BASE_URL', 'https://techchang.com').rstrip('/') + path
            hours = max(1, settings.PASSWORD_RESET_TIMEOUT // 3600)
            try:
                send_mail(
                    subject='[테크창] 비밀번호 재설정 안내',
                    message=(f'안녕하세요, {user.username}님.\n\n'
                             f'아래 링크에서 새 비밀번호를 정해 주세요. 링크는 {hours}시간 동안 한 번만 쓸 수 있어요.\n\n'
                             f'{link}\n\n'
                             '직접 요청하지 않았다면 이 메일은 무시해도 돼요. 비밀번호는 바뀌지 않아요.\n\n'
                             '- 테크창 운영팀'),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )
            except Exception:
                logger.exception('비밀번호 재설정 메일 발송 실패: user=%s', user.pk)
        messages.success(request, RESET_SENT_MESSAGE)
        return redirect('common:login')

    return render(request, 'common/password_reset.html')


class PasswordResetConfirm(PasswordResetConfirmView):
    """메일 링크로 새 비밀번호를 정해요. 토큰은 비밀번호가 바뀌면 무효가 돼요(한 번만 쓸 수 있어요)."""
    template_name = 'common/password_reset_confirm.html'
    post_reset_login = False

    def get_success_url(self):
        return reverse('common:login')

    def form_valid(self, form):
        response = super().form_valid(form)
        record(self.request, AccessAction.PASSWORD_RESET, actor=self.user, target=self.user)
        messages.success(self.request, '새 비밀번호로 바꿨어요. 다시 로그인해 주세요.')
        return response


class PasswordChange(PasswordChangeView):
    def form_valid(self, form):
        response = super().form_valid(form)
        record(self.request, AccessAction.PASSWORD_CHANGE, target=self.request.user)
        return response


# ==================== 포인트 랭킹 ====================
def point_ranking(request):
    """포인트 랭킹 페이지 (N+1 쿼리 최적화)"""
    from .models import Profile

    # N+1 방지: select_related로 user, selected_emoticon 조인
    # only()로 필요한 필드만 가져와 성능 향상
    top_users = Profile.objects.select_related('user', 'selected_emoticon').filter(
        points__gt=0
    ).exclude(
        user__is_staff=True
    ).exclude(
        user__is_superuser=True
    ).only(
        'user__username', 'user__email',
        'nickname', 'points', 'profile_image',
        'selected_emoticon__name', 'selected_emoticon__image'
    ).order_by('-points')[:100]

    # 현재 로그인한 사용자의 순위 (있는 경우)
    current_user_rank = None
    current_user_profile = None
    if request.user.is_authenticated and not request.user.is_staff and not request.user.is_superuser:
        try:
            current_user_profile = Profile.objects.select_related('user').only(
                'user__username', 'nickname', 'points', 'profile_image'
            ).get(user=request.user)
            # 현재 사용자보다 포인트가 높은 사용자 수 + 1 (0포인트 및 스태프 제외)
            current_user_rank = Profile.objects.filter(
                points__gt=current_user_profile.points
            ).exclude(user__is_staff=True).exclude(user__is_superuser=True).count() + 1
        except Profile.DoesNotExist:
            pass

    context = {
        'top_users': top_users,
        'current_user_rank': current_user_rank,
        'current_user_profile': current_user_profile,
    }

    return render(request, 'common/point_ranking.html', context)


@admin_otp_required
def server_monitor(request):
    """서버 모니터링 대시보드 (관리자 전용 + 이메일 OTP 2차 인증)"""
    from common.management.commands.send_log_report import Command as ReportCmd
    from common.visitor_tracking import recent_visit_counts
    from community.models import Question

    hours = int(request.GET.get('hours', 24))
    cmd = ReportCmd()

    db_stats       = cmd._collect_db_stats()
    journal_stats  = cmd._collect_journal(hours)
    security_stats = cmd._collect_security_logs(hours)
    sys_stats      = cmd._collect_system_stats()

    # AI 에러 분석관 — 대시보드는 60초마다 자동 새로고침되므로 Claude 호출을 캐시한다.
    # (성공/스킵 30분, 호출 실패 5분 캐시) → 새 에러는 최대 30분 내 반영되며 API 비용을 제한.
    from django.core.cache import cache
    ai_key = f'monitor_ai_analysis_{hours}'
    ai_analysis = cache.get(ai_key)
    if ai_analysis is None:
        ai_analysis = cmd._analyze_errors(hours, journal_stats)
        cache.set(ai_key, ai_analysis, 1800 if ai_analysis.get('available') else 300)

    # 분석된 findings 를 DB에 저장(중복 지문은 무시) → 승인 대기 목록으로 노출
    from .models import LogFinding
    if ai_analysis.get('available') and not ai_analysis.get('skipped'):
        for f in ai_analysis.get('findings', []):
            if isinstance(f, dict):
                LogFinding.record(f, ai_analysis.get('severity', ''), ai_analysis.get('overview', ''))
    pending_finding_count = LogFinding.objects.filter(status=LogFinding.STATUS_PENDING).count()

    # 최근 7일 방문자 추이
    today = timezone.localdate()
    visitor_trend = recent_visit_counts(today)

    # 최근 7일 질문 추이
    question_trend = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        cnt = Question.objects.filter(is_deleted=False, create_date__date=d).count()
        question_trend.append({'date': d.strftime('%m/%d'), 'count': cnt})

    context = {
        'hours': hours,
        'db': db_stats,
        'journal': journal_stats,
        'security': security_stats,
        'sys': sys_stats,
        'ai': ai_analysis,
        'visitor_trend': visitor_trend,
        'question_trend': question_trend,
        'pending_finding_count': pending_finding_count,
    }
    return render(request, 'common/server_monitor.html', context)


@admin_otp_required
def server_logs(request):
    """실시간 로그 전용 뷰어 페이지 (대시보드에서 분리, 관리자 + OTP)."""
    return render(request, 'common/server_logs.html', {})


@admin_required
def server_live_logs(request):
    """
    실시간 로그 조회 (관리자 전용, 읽기 전용 JSON).
    대시보드 라이브 로그 뷰어가 폴링한다. 어떤 입력도 받지 않고 조회만 수행한다.
    OTP 미인증/IP 불일치 시에는 로그를 노출하지 않고 403으로 차단한다 (AJAX이므로 리다이렉트 대신 JSON).
    """
    from django.http import JsonResponse
    from common.management.commands.send_log_report import Command as ReportCmd
    from datetime import datetime as _dt

    if not _admin_otp_session_ok(request):
        return JsonResponse(
            {'available': False, 'lines': [], 'error': 'reauth_required',
             'message': '재인증이 필요합니다. 페이지를 새로고침하세요.'},
            status=403,
        )

    lines = request.GET.get('lines', 120)
    data = ReportCmd()._tail_logs(lines)
    data['server_time'] = _dt.now().strftime('%H:%M:%S')
    return JsonResponse(data)


@require_POST
@admin_otp_required
def send_monitor_email(request):
    """모니터 대시보드에서 즉시 이메일 발송"""
    import os
    from common.management.commands.send_log_report import Command as ReportCmd
    from datetime import datetime as dt
    from django.core.mail import send_mail as _send_mail

    hours = int(request.POST.get('hours', 24))
    recipient = os.environ.get('DJANGO_ADMIN_EMAIL', '')
    if not recipient and settings.ADMINS:
        recipient = settings.ADMINS[0][1]

    if not recipient:
        messages.error(request, '수신자 이메일 미설정 (.env DJANGO_ADMIN_EMAIL 확인)')
        return redirect('common:server_monitor')

    try:
        report = ReportCmd()._build_report(hours, save_analysis=True)
        _send_mail(
            subject=f'[테크창] 서버 리포트 {dt.now():%Y-%m-%d %H:%M} ({hours}h)',
            message=report['text'],
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            html_message=report['html'],
            fail_silently=False,
        )
        messages.success(request, f'리포트를 {recipient}로 발송했습니다.')
    except Exception as e:
        messages.error(request, f'발송 실패: {e}')

    return redirect(f'/common/admin/monitor/?hours={hours}')


def toggle_version(request):
    """PC/모바일 버전 전환"""
    current = request.COOKIES.get('force_version', '')

    if current == 'mobile':
        new_version = 'desktop'
    elif current == 'desktop':
        new_version = 'mobile'
    else:
        new_version = 'desktop' if getattr(request, 'is_mobile', False) else 'mobile'

    referer = request.META.get('HTTP_REFERER', '/')
    if not url_has_allowed_host_and_scheme(referer, allowed_hosts={request.get_host()}):
        referer = '/'
    response = redirect(referer)
    response.set_cookie('force_version', new_version, max_age=365 * 24 * 3600, samesite='Lax')
    return response


def reset_version(request):
    """자동 감지 모드로 되돌리기"""
    referer = request.META.get('HTTP_REFERER', '/')
    if not url_has_allowed_host_and_scheme(referer, allowed_hosts={request.get_host()}):
        referer = '/'
    response = redirect(referer)
    response.delete_cookie('force_version')
    return response
