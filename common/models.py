from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
import random
import string

User = get_user_model()


class VisitObservation(models.Model):
    """일일 방문 세션의 분류 신호. 원본 IP·브라우저 정보·검색어는 저장하지 않아요."""

    id = models.CharField(primary_key=True, max_length=32)
    date = models.DateField(db_index=True)
    visible = models.BooleanField(default=False)
    # shortcut: 아래 map_* 는 더 이상 쓰지 않아요. 2026-12 방문 수 정정 여부를 정한 뒤 마이그레이션으로 지워요.
    map_agent = models.CharField(max_length=32, null=True)
    map_address = models.CharField(max_length=32, null=True)
    map_filters = models.CharField(max_length=32, null=True)


class AccessRecord(models.Model):
    class Action(models.TextChoices):
        USER_LIST = 'user_list', '회원 목록 조회'
        USER_VIEW = 'user_view', '회원 상세 조회'
        PROFILE_LIST = 'profile_list', '프로필 목록 조회'
        PROFILE_VIEW = 'profile_view', '프로필 상세 조회'
        USER_EDIT = 'user_edit', '회원 정보 변경'
        RANK_CHANGE = 'rank_change', '회원 등급 변경'
        ACTIVE_CHANGE = 'active_change', '계정 활성 상태 변경'
        PRIVILEGE_CHANGE = 'privilege_change', '관리자 권한 변경'
        IP_BLOCK = 'ip_block', 'IP 차단'
        IP_UNBLOCK = 'ip_unblock', 'IP 차단 해제'
        PORTFOLIO_APPROVE = 'portfolio_approve', '포트폴리오 승인'
        PORTFOLIO_REJECT = 'portfolio_reject', '포트폴리오 반려'
        ADMIN_OTP_SUCCESS = 'admin_otp_success', '관리자 인증 성공'
        ADMIN_OTP_FAILURE = 'admin_otp_failure', '관리자 인증 실패'
        PRIVATE_MEDIA_VIEW = 'private_media_view', '비공개 파일 열람'
        MEMBER_LOGIN = 'member_login', '일반 회원 로그인 성공'
        ADMIN_LOGIN = 'admin_login', '관리자 로그인 성공'
        LOGIN_FAILURE = 'login_failure', '로그인 실패'
        LOGIN_BLOCKED = 'login_blocked', '로그인 시도 제한'
        PASSWORD_CHANGE = 'password_change', '비밀번호 변경'
        PASSWORD_RESET = 'password_reset', '비밀번호 재설정'
        SOCIAL_CONNECT = 'social_connect', '소셜 계정 연결'
        SOCIAL_DISCONNECT = 'social_disconnect', '소셜 계정 연결 해제'
        ACCOUNT_WITHDRAW = 'account_withdraw', '회원 탈퇴'
        RECORDS_REVIEWED = 'records_reviewed', '접근 기록 점검 완료'
        FEEDBACK_VIEW = 'feedback_view', '이용 의견 조회'

    at = models.DateTimeField(default=timezone.now, db_index=True)
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    actor_name = models.CharField(max_length=150, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    action = models.CharField(max_length=32, choices=Action.choices, db_index=True)
    target_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    target_label = models.CharField(max_length=255, blank=True)
    path = models.CharField(max_length=2048, blank=True)
    detail = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-at', '-pk']
        verbose_name = '접근 기록'
        verbose_name_plural = '접근 기록'

    def __str__(self):
        return f'{self.get_action_display()} · {self.actor_name or "—"}'


class AdminTOTPDevice(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='admin_totp_device')
    secret_encrypted = models.TextField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_step = models.BigIntegerField(default=-1)


class MemberTOTPDevice(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='member_totp_device')
    secret_encrypted = models.TextField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_step = models.BigIntegerField(default=-1)
    created_at = models.DateTimeField(default=timezone.now)


class MemberRecoveryCode(models.Model):
    device = models.ForeignKey(MemberTOTPDevice, on_delete=models.CASCADE, related_name='recovery_codes')
    position = models.PositiveSmallIntegerField()
    code_hash = models.CharField(max_length=128)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['device', 'position'], name='member_recovery_position_unique'),
        ]


class MemberAuthState(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    generation = models.PositiveIntegerField(default=0)


class MemberLoginChallenge(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    generation = models.PositiveIntegerField()
    primary_auth_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    recovery_digest = models.CharField(max_length=64, blank=True)
    recovery_sent_at = models.DateTimeField(null=True, blank=True)


class GameControlState(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    overrides = models.JSONField(default=dict, blank=True)
    revision = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')

    class Meta:
        verbose_name = '게임 기능 설정'


class GameControlChange(models.Model):
    changes = models.JSONField(default=dict)
    revision = models.PositiveIntegerField()
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = '게임 설정 변경 이력'


class KakaoUser(models.Model):
	"""예전 카카오 정보의 호환용 보관함. 신규 인증·프로필은 User/Profile/SocialIdentity만 사용해요."""
	kakao_id = models.BigIntegerField(unique=True, verbose_name="카카오 ID")
	nickname = models.CharField(max_length=100, null=True, blank=True, verbose_name="닉네임")
	email = models.EmailField(null=True, blank=True, verbose_name="이메일")
	profile_image = models.URLField(null=True, blank=True, verbose_name="프로필 이미지")
	thumbnail_image = models.URLField(null=True, blank=True, verbose_name="썸네일 이미지")

	# 메타 정보
	created_at = models.DateTimeField(auto_now_add=True, verbose_name="가입일")
	last_login = models.DateTimeField(null=True, blank=True, verbose_name="최근 로그인")

	class Meta:
		verbose_name = "카카오 사용자"
		verbose_name_plural = "카카오 사용자들"
		db_table = 'kakao_users'

	def __str__(self):
		return f"카카오:{self.nickname or self.kakao_id}"


class SocialIdentity(models.Model):
    """로그인 식별자만 보관해요. 공급자 토큰은 저장하지 않아요."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='social_identities')
    provider = models.CharField(max_length=16, choices=[('kakao', '카카오'), ('google', 'Google')])
    subject = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['provider', 'subject'], name='social_provider_subject_unique'),
            models.UniqueConstraint(fields=['user', 'provider'], name='social_user_provider_unique'),
        ]


class Profile(models.Model):
	THEME_LIGHT = 'light'
	THEME_DARK = 'dark'
	THEME_HIGHCONTRAST = 'highcontrast'
	THEME_CHOICES = [
		(THEME_LIGHT, 'Light'),
		(THEME_DARK, 'Dark'),
		(THEME_HIGHCONTRAST, 'High Contrast'),
	]

	# 회원 등급
	RANK_REGULAR = 'regular'
	RANK_MEMBER = 'member'
	RANK_TECH_CHANG = 'tech_chang'
	RANK_CHOICES = [
		(RANK_REGULAR, '일반회원'),
		(RANK_MEMBER, '정회원'),
		(RANK_TECH_CHANG, '테크창'),
	]

	user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
	nickname = models.CharField(max_length=30, blank=True, null=True, help_text='닉네임을 설정하지 않으면 사용자명이 표시됩니다.')
	profile_image = models.ImageField(upload_to='profile_images/', blank=True, null=True, help_text='프로필 이미지를 업로드하세요.')
	theme = models.CharField(max_length=20, choices=THEME_CHOICES, default=THEME_LIGHT)
	rank = models.CharField(max_length=20, choices=RANK_CHOICES, default=RANK_REGULAR, verbose_name='회원 등급')
	points = models.IntegerField(default=0, verbose_name='포인트')
	selected_emoticon = models.ForeignKey('Emoticon', on_delete=models.SET_NULL, null=True, blank=True, verbose_name='선택한 이모티콘', related_name='selected_by')
	is_email_verified = models.BooleanField(default=False, verbose_name='이메일 인증 여부', help_text='이메일 인증을 완료한 사용자인지 여부')
	# 약관·개인정보 수집·이용 동의 기록 (common.legal.consent_version) — 동의 사실 입증용
	terms_agreed_at = models.DateTimeField(null=True, blank=True, verbose_name='약관 동의 일시')
	terms_version = models.CharField(max_length=60, blank=True, default='', verbose_name='동의한 약관 버전')
	updated_at = models.DateTimeField(auto_now=True)
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		verbose_name = 'Profile'
		verbose_name_plural = 'Profiles'

	@property
	def display_name(self):
		"""닉네임이 있으면 닉네임을, 없으면 사용자명을 반환"""
		return self.nickname if self.nickname else self.user.username

	@property
	def avatar_url(self):
		"""아바타 이미지 URL. 선택한 이모티콘이 있으면 프로필 사진 대신 이모티콘을 사용."""
		if self.selected_emoticon and self.selected_emoticon.image:
			return self.selected_emoticon.image.url
		if self.profile_image:
			return self.profile_image.url
		return None

	@property
	def rank_display(self):
		"""회원 등급을 한글로 반환"""
		return dict(self.RANK_CHOICES).get(self.rank, '일반회원')

	@property
	def rank_badge_class(self):
		"""회원 등급에 따른 뱃지 색상 클래스"""
		rank_classes = {
			self.RANK_REGULAR: 'bg-secondary',
			self.RANK_MEMBER: 'bg-primary',
			self.RANK_TECH_CHANG: 'bg-warning text-dark',
		}
		return rank_classes.get(self.rank, 'bg-secondary')

	def __str__(self):
		return f"Profile({self.user.username})"


class EmailVerification(models.Model):
    """이메일 인증 모델"""

    CODE_LENGTH = 8  # 보안 강화: 6자리 → 8자리 (1억 조합)
    CODE_EXPIRY_MINUTES = 10
    MAX_ATTEMPTS = 5
    RESEND_COOLDOWN_SECONDS = 60

    email = models.EmailField(verbose_name="이메일")
    code = models.CharField(max_length=10, verbose_name="인증코드")  # max_length 증가
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="생성일시", db_index=True)
    verified_at = models.DateTimeField(null=True, blank=True, verbose_name="인증일시")
    is_verified = models.BooleanField(default=False, verbose_name="인증완료")
    attempts = models.PositiveIntegerField(default=0, verbose_name="시도횟수")

    class Meta:
        verbose_name = "이메일 인증"
        verbose_name_plural = "이메일 인증"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['email', 'created_at']),  # Rate limiting 쿼리 최적화
        ]

    def __str__(self):
        return f"{self.email} - {self.code}"

    @classmethod
    def generate_code(cls):
        """암호학적으로 안전한 8자리 코드 생성"""
        import secrets
        return ''.join(secrets.choice(string.digits) for _ in range(cls.CODE_LENGTH))

    @classmethod
    def can_send_new_code(cls, email):
        """Rate limiting: 1분에 1회만 발송 가능"""
        one_minute_ago = timezone.now() - timedelta(minutes=1)
        recent_count = cls.objects.filter(
            email=email,
            created_at__gte=one_minute_ago
        ).count()
        return recent_count == 0
    
    def is_expired(self):
        """10분 후 만료 체크"""
        return timezone.now() > self.created_at + timedelta(minutes=self.CODE_EXPIRY_MINUTES)
    
    def can_retry(self):
        """재시도 가능 여부 (5회 제한)"""
        return self.attempts < self.MAX_ATTEMPTS

    def remaining_attempts(self):
        return max(0, self.MAX_ATTEMPTS - self.attempts)

    def increment_attempts(self):
        """실패 시도 카운터 증가"""
        self.attempts += 1
        self.save(update_fields=['attempts'])
        return self.remaining_attempts()

    def mark_verified(self):
        self.is_verified = True
        self.verified_at = timezone.now()
        self.save(update_fields=['is_verified', 'verified_at'])

    def can_resend(self):
        return timezone.now() >= self.created_at + timedelta(seconds=self.RESEND_COOLDOWN_SECONDS)


class Emoticon(models.Model):
    """이모티콘 모델"""
    name = models.CharField(max_length=50, verbose_name='이모티콘 이름')
    image = models.ImageField(upload_to='emoticons/', verbose_name='이모티콘 이미지')
    price = models.IntegerField(verbose_name='가격 (포인트)')
    is_available = models.BooleanField(default=True, verbose_name='판매 중')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='생성일')

    class Meta:
        verbose_name = '이모티콘'
        verbose_name_plural = '이모티콘 목록'
        ordering = ['price', '-created_at']

    def __str__(self):
        return f"{self.name} ({self.price}P)"


class UserEmoticon(models.Model):
    """사용자가 구매한 이모티콘"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='owned_emoticons', verbose_name='사용자')
    emoticon = models.ForeignKey(Emoticon, on_delete=models.CASCADE, verbose_name='이모티콘')
    purchased_at = models.DateTimeField(auto_now_add=True, verbose_name='구매일')

    class Meta:
        verbose_name = '구매한 이모티콘'
        verbose_name_plural = '구매한 이모티콘 목록'
        unique_together = ['user', 'emoticon']
        ordering = ['-purchased_at']

    def __str__(self):
        return f"{self.user.username} - {self.emoticon.name}"


class DailyCheckIn(models.Model):
    """일일 출석 체크"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='check_ins', verbose_name='사용자')
    check_in_date = models.DateField(auto_now_add=True, verbose_name='출석일')
    points_earned = models.IntegerField(default=5, verbose_name='획득 포인트')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='생성일시')

    class Meta:
        verbose_name = '출석 체크'
        verbose_name_plural = '출석 체크 목록'
        unique_together = ['user', 'check_in_date']
        ordering = ['-check_in_date']

    def __str__(self):
        return f"{self.user.username} - {self.check_in_date}"


class PointHistory(models.Model):
    """포인트 히스토리"""
    REASON_CHECKIN = 'checkin'
    REASON_PURCHASE = 'purchase'
    REASON_ADMIN = 'admin'
    REASON_GAME = 'game'

    REASON_CHOICES = [
        (REASON_CHECKIN, '출석 체크'),
        (REASON_PURCHASE, '이모티콘 구매'),
        (REASON_ADMIN, '관리자 지급'),
        (REASON_GAME, '게임 보상'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='point_history', verbose_name='사용자')
    amount = models.IntegerField(verbose_name='포인트 변동량')  # 양수: 획득, 음수: 사용
    reason = models.CharField(max_length=20, choices=REASON_CHOICES, verbose_name='사유')
    description = models.CharField(max_length=200, blank=True, verbose_name='상세 설명')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='생성일시')

    class Meta:
        verbose_name = '포인트 히스토리'
        verbose_name_plural = '포인트 히스토리 목록'
        ordering = ['-created_at']

    def __str__(self):
        sign = '+' if self.amount > 0 else ''
        return f"{self.user.username} {sign}{self.amount}P - {self.get_reason_display()}"


class BlockedIP(models.Model):
    """차단된 IP 주소"""
    ip_address = models.GenericIPAddressField(unique=True, verbose_name='IP 주소')
    reason = models.CharField(max_length=200, blank=True, verbose_name='차단 사유')
    blocked_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='차단한 관리자', related_name='blocked_ips')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='차단일시')
    is_active = models.BooleanField(default=True, verbose_name='활성 상태')

    class Meta:
        verbose_name = '차단된 IP'
        verbose_name_plural = '차단된 IP 목록'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.ip_address} ({self.reason})"


class LogAnalysisReport(models.Model):
    """이메일 로그 리포트에서 기간별로 가장 최근에 생성한 분석."""

    hours = models.PositiveIntegerField(primary_key=True)
    period_end = models.DateTimeField()
    metrics = models.JSONField(default=dict)
    analysis = models.JSONField(default=dict)


class LogFinding(models.Model):
    """AI 로그 분석관(send_log_report/대시보드)이 도출한 지적사항.

    관리자가 승인하면 office.Task 정비 백로그로 전달한다. 작업 카드에서
    별도로 패치 실행을 승인한다. fingerprint 로 같은 지적의 재생성을 막고,
    한 번 결정(승인/거부)된 항목은 다시 pending 으로 되살리지 않는다.
    """
    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_DISPATCHED = 'dispatched'   # 승인 후 정비 작업으로 전달됨
    STATUS_CHOICES = [
        (STATUS_PENDING, '대기'),
        (STATUS_APPROVED, '승인'),
        (STATUS_REJECTED, '거부'),
        (STATUS_DISPATCHED, '작업 전달됨'),
    ]

    fingerprint = models.CharField(max_length=64, unique=True, db_index=True, verbose_name='지문(중복 방지)')
    title = models.CharField(max_length=300, verbose_name='문제 제목')
    cause = models.TextField(blank=True, verbose_name='추정 원인')
    action = models.TextField(blank=True, verbose_name='권장 조치')
    severity = models.CharField(max_length=20, blank=True, verbose_name='심각도')
    overview = models.TextField(blank=True, verbose_name='총평')

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True, verbose_name='상태')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='최초 감지일시')
    decided_at = models.DateTimeField(null=True, blank=True, verbose_name='결정일시')
    decided_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='decided_findings', verbose_name='결정한 관리자')
    pr_url = models.URLField(blank=True, verbose_name='생성된 PR URL')
    note = models.CharField(max_length=300, blank=True, verbose_name='비고')

    class Meta:
        verbose_name = 'AI 로그 지적사항'
        verbose_name_plural = 'AI 로그 지적사항 목록'
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.get_status_display()}] {self.title}"

    @staticmethod
    def make_fingerprint(title: str, cause: str = '') -> str:
        """오류 '종류' 기반 안정 시그니처. AI가 문구를 바꿔 써도 같은 종류는 같은 지문.

        제목을 우선순위로 분류해 하나의 버킷에 매핑한다(502~504/500/4xx/Warning/스캔/기타).
        500 은 경로(숫자→:id 정규화)까지 포함해 서로 다른 깨진 URL 을 구분한다.
        502~504 는 업스트림 상태별로 묶어 AI 제목·경로 표현이 달라도 중복 등록하지 않는다.
        """
        import hashlib
        import re

        t = (title or '').lower()
        blob = f"{title or ''} {cause or ''}"

        upstream_code = re.search(r'(?<!\d)(502|503|504)(?!\d)', t)
        if upstream_code or 'bad gateway' in t:
            sig = f'error{upstream_code.group(1) if upstream_code else "502"}'
        elif '500' in t or 'internal server' in t:
            m = re.search(r'/\S*\d\S*/?', blob)               # 예: /32/
            path = re.sub(r'\d+', ':id', m.group(0).rstrip('/')) if m else ''
            sig = f'error500|{path}'
        elif '4xx' in t or '404' in t or 'not found' in t:
            sig = '4xx-flood'
        elif 'warning' in t or '경고' in t:
            sig = 'warning-flood'
        elif any(k in t for k in ('스캔', '스캐닝', '취약점', '탐색', 'scan')):
            sig = 'vuln-scan'
        else:
            sig = 'misc|' + re.sub(r'\d+', '', t).strip()[:60]

        return hashlib.sha256(sig.encode('utf-8')).hexdigest()

    @classmethod
    def record(cls, finding: dict, severity: str = '', overview: str = ''):
        """분석 결과 finding({title,cause,action}) 1건을 저장(upsert)한다.

        - 같은 fingerprint 가 이미 있으면 새로 만들지 않는다(이미 결정된 건도 보존).
        - 신규일 때만 (obj, True) 를 반환, 기존이면 (obj, False).
        제목이 없으면 저장하지 않고 (None, False).
        """
        title = (finding.get('title') or '').strip()
        if not title:
            return None, False
        cause = (finding.get('cause') or '').strip()
        fp = cls.make_fingerprint(title, cause)
        obj, created = cls.objects.get_or_create(
            fingerprint=fp,
            defaults={
                'title': title[:300],
                'cause': cause,
                'action': (finding.get('action') or '').strip(),
                'severity': (severity or '').strip()[:20],
                'overview': (overview or '').strip(),
            },
        )
        return obj, created


class SiteFeedback(models.Model):
    """로그인 직후·게임 화면의 의견 창에서 받은 사이트 이용 의견. 처리방침: 1년 보관, 탈퇴 시 즉시 삭제."""
    class Source(models.TextChoices):
        LOGIN = 'login', '로그인 직후'
        GAME = 'game', '게임 화면'

    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='+')
    source = models.CharField(max_length=10, choices=Source.choices)
    page = models.CharField(max_length=40, blank=True)   # 게임 화면이면 URL 이름(common.feedback.GAME_PAGES)
    text = models.TextField()
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    is_read = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = '이용 의견'
        verbose_name_plural = '이용 의견'
