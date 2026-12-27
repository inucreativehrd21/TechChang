"""
테크창 보안 미들웨어
- Rate Limiting (요청 제한)
- DDoS 방지
- 비정상 행동 감지
- IP 차단
"""

from django.http import HttpResponse
from django.conf import settings
from django.utils import timezone
from common.admin_security import is_trusted_admin_request
from common import request_throttle
import logging
import re
logger = logging.getLogger(__name__)

class SecurityMiddleware:
    """종합 보안 미들웨어"""
    
    def __init__(self, get_response):
        self.get_response = get_response

        # 설정값들 (환경 설정 우선)
        self.RATE_LIMIT_REQUESTS = getattr(settings, 'RATE_LIMIT_REQUESTS', 300)  # 시간당 요청 수
        self.RATE_LIMIT_WINDOW = getattr(settings, 'RATE_LIMIT_WINDOW', 3600)  # 1시간 윈도우
        self.DDOS_THRESHOLD = getattr(settings, 'DDOS_THRESHOLD', 120)  # 1분에 120회 초과시 의심
        self.BLOCK_DURATION = getattr(settings, 'BLOCK_DURATION', 180)  # 3분간 차단
        self.SUSPICION_SCORE_THRESHOLD = getattr(settings, 'SUSPICION_SCORE_THRESHOLD', 10)
        # 스캐너 경로 1회 = 의심 점수 5점 (기본 임계 20점이면 4회 만에 차단)
        self.SCANNER_PROBE_WEIGHT = getattr(settings, 'SCANNER_PROBE_WEIGHT', 5)
        self.PROTECTED_PATH_ATTEMPTS_LIMIT = getattr(settings, 'PROTECTED_PATH_ATTEMPTS_LIMIT', 20)
        self.TRUSTED_PATHS = getattr(settings, 'TRUSTED_HEALTHCHECK_PATHS', ['/health', '/status'])

        # 완화 한도 경로 — 2048 은 키 입력마다, 연구실 화면은 주기적으로 요청한다.
        # 앱이 루트로 옮겨진 뒤에도 '/pybo/...' 만 남아 있어 게임에 완화가 전혀 걸리지 않았고,
        # 관리자 화면 폴링(activity.json)이 시간당 300회에 걸려 운영자 IP가 반복 차단됐다(2026-10-02, 49회).
        self.GAME_EXEMPT_PATHS = [
            '/rookie/', '/baseball/', '/2048/', '/minesweeper/',
            '/pybo/baseball/', '/pybo/2048/', '/pybo/minesweeper/', '/pybo/wordchain/',
            '/lab/live.json', '/lab/state.json', '/lab/admin/activity.json',
        ]
        # 요청 수 집계에서 빼는 경로 — 브라우저가 페이지마다 자동으로 보내는 CSP 위반 보고가
        # 시간당 한도를 갉아먹어 정상 사용자가 차단되지 않게 한다(수신 쪽 상한은 common/csp.py).
        self.RATE_LIMIT_EXEMPT_PATHS = frozenset(getattr(settings, 'RATE_LIMIT_EXEMPT_PATHS', ('/csp-report/',)))
        # 게임용 완화 한도
        self.GAME_DDOS_THRESHOLD = 200  # 1분에 200회까지 허용 (일반 120회의 1.67배)
        self.GAME_RATE_LIMIT_REQUESTS = 900  # 시간당 900회 (일반 300회의 3배). 빠르게 하는 사람은 한 시간에 600회를 넘겨요

        suspicious_patterns = getattr(settings, 'SUSPICIOUS_USER_AGENT_PATTERNS', [
            r'bot', r'crawler', r'spider', r'scraper'
        ])
        trusted_patterns = getattr(settings, 'TRUSTED_USER_AGENT_PATTERNS', [
            'curl', 'python-requests', 'wget', 'uptimerobot'
        ])
        scanner_patterns = getattr(settings, 'SCANNER_PATH_PATTERNS', [])
        self.SUSPICIOUS_AGENT_PATTERNS = [re.compile(pattern, re.IGNORECASE) for pattern in suspicious_patterns]
        self.TRUSTED_AGENT_PATTERNS = [re.compile(pattern, re.IGNORECASE) for pattern in trusted_patterns]
        self.SCANNER_PATH_PATTERNS = [re.compile(pattern, re.IGNORECASE) for pattern in scanner_patterns]
        
        # 보호할 경로들
        self.PROTECTED_PATHS = [
            '/common/signup/',
            '/common/send-verification-email/',
            '/pybo/question/create/',
            '/pybo/answer/create/',
        ]
        
        # 의심스러운 User-Agent 패턴은 설정으로 대체됨
    
    def __call__(self, request):
        # 보안 검사 실행
        security_response = self.check_security(request)
        if security_response:
            return security_response
        
        response = self.get_response(request)
        return response
    
    # 실제 플레이 화면과 액션만 게임 한도를 적용해요. UA 검사는 그대로 유지해요.
    SAMGUK_PLAY = {
        'GET': frozenset(('/samguk/', '/samguk/campaign/', '/samguk/campaign/chat/', '/samguk/tutorial/',
                          '/samguk/manor/', '/samguk/inn/', '/samguk/codex/')),
        'POST': frozenset(('/samguk/campaign/command/', '/samguk/campaign/chat/', '/samguk/act/', '/samguk/start/',
                           '/samguk/faction/', '/samguk/quest/recruit/', '/samguk/tutorial/choice/',
                           '/samguk/tutorial/act/', '/samguk/manor/do/', '/samguk/inn/pick/')),
    }

    def check_security(self, request):
        """종합 보안 검사"""
        client_ip = self.get_client_ip(request)
        is_game_path = self.is_game_path(request.path)

        # 1. IP 차단 확인 (모든 경로 적용)
        if self.is_ip_blocked(client_ip):
            logger.warning(f"Blocked IP attempted access: {client_ip}")
            return HttpResponse("Access Denied", status=403)

        if request.path in self.RATE_LIMIT_EXEMPT_PATHS:
            return None

        # 3초 폴링은 일반 요청 한도를 넘어요. OTP가 유효한 연구실 운영자의 읽기 요청만 제외해요.
        if request.method == 'GET' and request.path in (
                '/lab/admin/observatory/state.json', '/lab/admin/observatory/detail.json'):
            from office.security import is_operator
            from common.views import _admin_otp_session_ok
            if is_operator(getattr(request, 'user', None)) and _admin_otp_session_ok(request):
                return None

        samguk = (
            request.path in self.SAMGUK_PLAY.get(request.method, ())
            and getattr(getattr(request, 'user', None), 'is_authenticated', False)
        )
        game_limits = is_game_path or samguk
        # 로그인해야 하는 삼국지는 회원마다 세요. 같은 학교 망이나 공유기를 쓰는 다른 회원까지 막지 않아요.
        player = f'user-{request.user.pk}' if samguk else client_ip
        # 2. Rate Limiting 확인 (게임 경로는 더 관대한 제한)
        if game_limits:
            # 채팅 새 글 확인(5초마다)은 시간당 횟수에 넣지 않아요. 분당 한도는 아래에서 그대로 걸려요.
            polling = request.method == 'GET' and request.path == '/samguk/campaign/chat/'
            if not polling and self.is_game_rate_limited(player):
                if not samguk:
                    self.block_ip(client_ip, "Game rate limit exceeded")
                logger.warning(f"Game rate limit exceeded for IP: {client_ip}")
                return HttpResponse("너무 빠르게 플레이하고 있습니다. 잠시 후 다시 시도해주세요.", status=429)
        else:
            if self.is_rate_limited(client_ip):
                self.block_ip(client_ip, "Rate limit exceeded")
                logger.warning(f"Rate limit exceeded for IP: {client_ip}")
                return HttpResponse("Rate limit exceeded. Please try again later.", status=429)

        # 3. DDoS 패턴 감지 (게임 경로는 더 관대한 임계값)
        if game_limits:
            if self.detect_game_ddos_pattern(player):
                self.block_ip(client_ip, "Game DDoS pattern detected")
                logger.warning(f"Game DDoS pattern detected from IP: {client_ip}")
                return HttpResponse("비정상적인 게임 플레이가 감지되었습니다.", status=403)
        else:
            if self.detect_ddos_pattern(client_ip):
                self.block_ip(client_ip, "DDoS pattern detected")
                logger.warning(f"DDoS pattern detected from IP: {client_ip}")
                return HttpResponse("Suspicious activity detected", status=403)

        # 4. 설정/비밀정보 탐색 스캐너 — UA 와 무관하게 경로로 잡는다.
        #    정상 크롤러를 신뢰 목록에 넣은 만큼, 위조 UA 로 들어오는 스캐너는 여기서 막는다.
        if self.is_scanner_probe(request.path):
            self.increase_suspicion_score(client_ip, weight=self.SCANNER_PROBE_WEIGHT)
            logger.warning(f"Scanner probe from IP {client_ip}: {request.path[:120]}")
            return HttpResponse("Access Denied", status=403)

        # 5. 의심스러운 User-Agent 확인 (신뢰 경로·게임 경로·인증된 관리자 IP 제외)
        #    안심 IP 확인은 UA가 실제 의심될 때만 수행(불필요한 세션 조회 방지)
        if (not self.is_trusted_path(request.path) and not is_game_path
                and self.is_suspicious_user_agent(request)
                and not is_trusted_admin_request(request, client_ip)):
            self.increase_suspicion_score(client_ip)
            logger.info(f"Suspicious User-Agent from IP {client_ip}: {request.META.get('HTTP_USER_AGENT', '')}")

        # 6. 보호된 경로에 대한 추가 검사
        if self.is_protected_path(request.path):
            if not self.check_protected_path_access(request, client_ip):
                return HttpResponse("Access Denied", status=403)

        return None
    
    def get_client_ip(self, request):
        """클라이언트 IP 주소 확인 (프록시 고려)"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            # 보안: 마지막 IP 사용 (클라이언트에 가장 가까운 신뢰 프록시가 추가)
            # 첫 번째 IP는 공격자가 위조 가능
            ip = x_forwarded_for.split(',')[-1].strip()
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip if ip else '0.0.0.0'
    
    def is_ip_blocked(self, ip):
        """IP가 차단되어 있는지 확인"""
        return request_throttle.is_ip_blocked(ip)
    
    def block_ip(self, ip, reason="Security violation"):
        """IP를 일시적으로 차단"""
        request_throttle.block_ip_temporarily(ip, reason, self.BLOCK_DURATION)
        # 의도된 방어 동작이지 장애가 아니다. ERROR 로 남기면 로그 리포트가 실제 에러로 집계하고
        # AI 에러 분석까지 호출한다 (send_log_report 는 이 문구를 '보안 차단'으로 따로 센다).
        logger.warning(f"IP {ip} blocked for {self.BLOCK_DURATION} seconds. Reason: {reason}")
    
    def is_rate_limited(self, ip):
        """Rate Limiting 확인"""
        count = request_throttle.requested_count(
            'rate_limit', ip, self.RATE_LIMIT_WINDOW, ceiling=self.RATE_LIMIT_REQUESTS,
        )
        return count > self.RATE_LIMIT_REQUESTS

    def is_game_rate_limited(self, ip):
        """게임 경로용 Rate Limiting (더 관대한 제한)"""
        count = request_throttle.requested_count(
            'game_rate_limit', ip, self.RATE_LIMIT_WINDOW, ceiling=self.GAME_RATE_LIMIT_REQUESTS,
        )
        return count > self.GAME_RATE_LIMIT_REQUESTS

    def detect_ddos_pattern(self, ip):
        """DDoS 패턴 감지 (1분 윈도우)"""
        count = request_throttle.requested_count('ddos_detection', ip, 60, ceiling=self.DDOS_THRESHOLD)
        return count > self.DDOS_THRESHOLD

    def detect_game_ddos_pattern(self, ip):
        """게임 경로용 DDoS 패턴 감지 (더 관대한 임계값)"""
        count = request_throttle.requested_count('game_ddos_detection', ip, 60, ceiling=self.GAME_DDOS_THRESHOLD)
        return count > self.GAME_DDOS_THRESHOLD
    
    def is_suspicious_user_agent(self, request):
        """의심스러운 User-Agent 확인"""
        user_agent = request.META.get('HTTP_USER_AGENT', '')

        if not user_agent.strip():
            return True

        if any(pattern.search(user_agent) for pattern in self.TRUSTED_AGENT_PATTERNS):
            return False

        return any(pattern.search(user_agent) for pattern in self.SUSPICIOUS_AGENT_PATTERNS)
    
    def is_scanner_probe(self, path):
        """설정/비밀정보 탐색 스캐너가 긁는 경로인지 확인"""
        return any(pattern.search(path) for pattern in self.SCANNER_PATH_PATTERNS)

    def increase_suspicion_score(self, ip, weight=1):
        """IP의 의심 점수 증가 (weight 가 클수록 빨리 차단된다)"""
        new_score = request_throttle.requested_count('suspicion_score', ip, 3600, amount=weight)

        # 의심 점수가 높으면 차단
        if new_score >= self.SUSPICION_SCORE_THRESHOLD:
            self.block_ip(ip, "High suspicion score")

    def is_game_path(self, path):
        """게임 경로인지 확인"""
        return any(path.startswith(game_path) for game_path in self.GAME_EXEMPT_PATHS)

    def is_trusted_path(self, path):
        """신뢰된 경로(헬스체크 등)인지 확인"""
        return any(path.startswith(trusted) for trusted in self.TRUSTED_PATHS)

    def is_protected_path(self, path):
        """보호된 경로인지 확인"""
        return any(path.startswith(protected) for protected in self.PROTECTED_PATHS)
    
    def check_protected_path_access(self, request, ip):
        """보호된 경로 접근 검사"""
        # 로그인한 사용자는 통과
        if request.user.is_authenticated:
            return True
        
        # 보호된 경로에 대한 추가 제한
        attempts = request_throttle.requested_count(
            'protected_access', ip, 3600, ceiling=self.PROTECTED_PATH_ATTEMPTS_LIMIT,
        )
        
        if attempts > self.PROTECTED_PATH_ATTEMPTS_LIMIT:
            self.block_ip(ip, "Excessive protected path access")
            return False
        
        return True


class RequestLoggingMiddleware:
    """요청 로깅 미들웨어 (보안 모니터링용)"""
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        # 게임 플레이 경로는 로깅 제외 (성능 최적화)
        GAME_PATHS = ['/pybo/baseball/', '/pybo/2048/', '/pybo/minesweeper/']
        if any(request.path.startswith(game_path) for game_path in GAME_PATHS):
            return self.get_response(request)

        # 요청 시작 시간
        start_time = timezone.now()

        # 기본 정보 수집
        client_ip = self.get_client_ip(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '')

        response = self.get_response(request)
        
        # 응답 시간 계산
        end_time = timezone.now()
        response_time = (end_time - start_time).total_seconds()
        
        # 의심스러운 패턴 로깅 (인증된 관리자 IP는 제외 — 대시보드 폴링이
        # 빠른 응답(<0.1s)으로 매 요청 의심 분류되던 노이즈를 차단)
        #    안심 IP 확인은 의심 판정된 요청에 한해 수행(불필요한 세션 조회 방지)
        if (self.is_suspicious_request(request, response, response_time)
                and not is_trusted_admin_request(request, client_ip)):
            logger.warning(f"Suspicious request detected - IP: {client_ip}, "
                         f"Path: {request.path}, Status: {response.status_code}, "
                         f"Time: {response_time:.3f}s, Agent: {user_agent[:100]}")
        
        return response
    
    def get_client_ip(self, request):
        """클라이언트 IP 주소 확인"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            # 보안: 마지막 IP 사용 (클라이언트에 가까운 신뢰 프록시가 추가)
            ip = x_forwarded_for.split(',')[-1].strip()
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip if ip else '0.0.0.0'
    
    def is_suspicious_request(self, request, response, response_time):
        """의심스러운 요청 패턴 확인

        응답 속도만으로는 판정하지 않는다 — 정적/캐시 응답도 0.1초 미만으로
        끝나므로 빠른 응답 자체는 위협 지표가 아니라 정상 트래픽과 구분되지 않는다.
        """
        # 1. 404 오류가 많은 경우 (스캐닝 가능성)
        if response.status_code == 404:
            return True

        # 2. POST 요청에서 CSRF 오류
        if request.method == 'POST' and response.status_code == 403:
            return True

        # 3. Django 관리자 페이지(/admin/) 접근 시도 — startswith 로 좁혀
        #    /lab/admin/... 같은 앱 내부 경로(폴링 엔드포인트 포함)는 대상에서 제외
        if request.path.startswith('/admin') and not request.user.is_staff:
            return True

        return False


def _has_social_identity(request, user):
    """이메일 인증·약관 동의 미들웨어가 같은 요청에서 둘 다 묻는다 — 요청당 한 번만 조회한다(요청 객체에만 보관)."""
    if not hasattr(request, '_tc_has_social_identity'):
        request._tc_has_social_identity = user.social_identities.exists()
    return request._tc_has_social_identity


class EmailVerificationRequiredMiddleware:
    """소셜 인증 수단이 없는 미인증 사용자에게 이메일 인증을 요구해요.

    인증을 마치기 전까지 모든 페이지를 강제 인증 페이지로 리다이렉트한다.
    - 제외: 실제 소셜 연결이 있는 회원, 스태프/슈퍼유저(잠금 방지)
    - 통과 허용 경로: 강제 인증 페이지·관련 인증 AJAX·로그아웃·정적/미디어
    인증 성공 시 verify_email_change가 profile.is_email_verified를 True로 바꾸므로
    이후 요청은 자연스럽게 통과한다.
    """

    def __init__(self, get_response):
        from django.urls import reverse
        self.get_response = get_response
        # 인증 전에도 접근해야 하는 예외 경로
        self.exempt_paths = {
            reverse('common:force_email_verification'),
            reverse('common:send_profile_verification_email'),
            reverse('common:verify_email_change'),
            reverse('common:logout'),
            reverse('common:kakao_logout'),
            reverse('common:login'),
            reverse('common:connections'),
            reverse('common:member_totp_setup'),   # 소셜 연결 전 계정 확인(비밀번호)
            reverse('common:google_callback'), reverse('common:kakao_callback'),
            reverse('common:social_connect', args=['google']),
            reverse('common:social_connect', args=['kakao']),
            reverse('csp_report'),       # 브라우저 자동 보고 — 리다이렉트할 대상이 아니다
        }
        self.exempt_prefixes = tuple(p for p in (
            getattr(settings, 'STATIC_URL', '') or '/static/',
            getattr(settings, 'MEDIA_URL', '') or '/media/',
        ) if p)

    def __call__(self, request):
        if self._needs_verification(request):
            from django.shortcuts import redirect
            return redirect('common:force_email_verification')
        return self.get_response(request)

    def _needs_verification(self, request):
        user = getattr(request, 'user', None)
        if not (user and user.is_authenticated):
            return False
        # 아이디 접두사를 인증 근거로 사용하지 않아요.
        if user.is_staff or user.is_superuser:
            return False
        if _has_social_identity(request, user):
            return False
        # 인증 흐름/정적 경로는 통과시켜 무한 리다이렉트 방지
        path = request.path
        if path in self.exempt_paths or (self.exempt_prefixes and path.startswith(self.exempt_prefixes)):
            return False
        profile = getattr(user, 'profile', None)
        if profile is None or profile.is_email_verified:
            return False
        return True


class TermsConsentRequiredMiddleware:
    """약관 동의 기록이 없는 소셜 로그인 회원을 동의 화면으로 보낸다.

    일반 가입은 가입 화면에서 동의하지만, 카카오 로그인은 동의 절차 없이 계정이 만들어졌다(2026-10-09 이전).
    첫 이용 전에 이용약관·개인정보 수집·이용·만 14세 이상 확인을 받는다. 관리자는 잠금 방지로 제외.
    """

    def __init__(self, get_response):
        from django.urls import reverse
        self.get_response = get_response
        self.exempt_paths = {
            reverse('common:consent'), reverse('common:logout'), reverse('common:kakao_logout'),
            reverse('terms'), reverse('privacy'), '/robots.txt', '/favicon.ico',
            reverse('csp_report'),
        }
        self.exempt_prefixes = tuple(p for p in (
            getattr(settings, 'STATIC_URL', '') or '/static/',
            getattr(settings, 'MEDIA_URL', '') or '/media/',
            '/terms/', '/privacy/',
        ) if p)

    def __call__(self, request):
        if self._needs_consent(request):
            from urllib.parse import urlencode
            from django.shortcuts import redirect
            from django.urls import reverse
            return redirect(f"{reverse('common:consent')}?{urlencode({'next': request.get_full_path()})}")
        return self.get_response(request)

    def _needs_consent(self, request):
        user = getattr(request, 'user', None)
        if not (user and user.is_authenticated) or user.is_staff or user.is_superuser:
            return False
        if not _has_social_identity(request, user):
            return False
        path = request.path
        if path in self.exempt_paths or path.startswith(self.exempt_prefixes):
            return False
        profile = getattr(user, 'profile', None)
        return profile is not None and profile.terms_agreed_at is None


class MobileDetectionMiddleware:
    """모바일 기기 감지 미들웨어 - User-Agent 기반 + 쿠키 수동 전환"""

    MOBILE_KEYWORDS = [
        'mobile', 'android', 'iphone', 'ipad', 'ipod',
        'windows phone', 'blackberry', 'opera mini', 'iemobile',
    ]

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from common.mobile_loader import set_mobile_request, clear_mobile_request

        user_agent = request.META.get('HTTP_USER_AGENT', '').lower()
        is_mobile_device = any(kw in user_agent for kw in self.MOBILE_KEYWORDS)

        # 쿠키로 사용자 수동 전환 확인 (우선)
        user_preference = request.COOKIES.get('force_version')  # 'mobile' or 'desktop'

        if user_preference in ('mobile', 'desktop'):
            request.is_mobile = (user_preference == 'mobile')
            request.is_forced = True
        else:
            request.is_mobile = is_mobile_device
            request.is_forced = False

        # thread-local에 모바일 여부 설정 (템플릿 로더에서 사용)
        set_mobile_request(request)
        try:
            response = self.get_response(request)
        finally:
            clear_mobile_request()
        # 같은 주소가 기기에 따라 다른 HTML 을 내는 '동적 서빙'임을 캐시·크롤러에 알린다
        # (구글 권장. 없으면 PC/모바일 응답이 섞여 캐시되거나 색인될 수 있다)
        from django.utils.cache import patch_vary_headers
        patch_vary_headers(response, ('User-Agent',))
        return response


# 안전한 설정 검사
def validate_security_settings():
    """보안 설정 유효성 검사"""
    warnings = []
    
    # DEBUG 모드 체크
    if getattr(settings, 'DEBUG', False):
        warnings.append("DEBUG mode is enabled - should be False in production")
    
    # SECRET_KEY 체크
    secret_key = getattr(settings, 'SECRET_KEY', '')
    if not secret_key or len(secret_key) < 50:
        warnings.append("SECRET_KEY is too short or missing")
    
    # ALLOWED_HOSTS 체크
    allowed_hosts = getattr(settings, 'ALLOWED_HOSTS', [])
    if '*' in allowed_hosts:
        warnings.append("ALLOWED_HOSTS contains '*' - security risk")
    
    # CSRF 설정 체크
    csrf_cookie_secure = getattr(settings, 'CSRF_COOKIE_SECURE', False)
    if not csrf_cookie_secure:
        warnings.append("CSRF_COOKIE_SECURE should be True in production")
    
    if warnings:
        logger.warning("Security configuration warnings: " + "; ".join(warnings))
    
    return warnings
