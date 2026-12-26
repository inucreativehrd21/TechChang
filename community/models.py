from django.db import models
from django.contrib.auth.models import User
from .validators import validate_image_file, validate_question_file
from .column_tracks import TRACK_CHOICES

class PortfolioUploadBudget(models.Model):
    user = models.OneToOneField(User, primary_key=True, on_delete=models.CASCADE)
    window_start = models.DateTimeField()
    requests = models.PositiveSmallIntegerField(default=0)


# Create your models here.
class Category(models.Model):
    name = models.CharField(max_length=25, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        db_table = 'pybo_category'

    def __str__(self):
        return self.name


class ColumnSeries(models.Model):
    """
    연속 기획 칼럼 시리즈.

    단편 칼럼(주기 발행)과 달리, 여러 회차가 하나의 주제로 이어지는 연재물.
    각 회차는 별도 모델이 아니라 기존 Question(episodes)으로 저장되고,
    이 모델은 시리즈 메타데이터 + 진행 상태만 관리한다.
    예) 'AI가 짜준 Django, 이제 알고 씁니다'
    """
    slug = models.SlugField(max_length=60, unique=True)
    title = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    audience = models.CharField(max_length=200, blank=True, help_text='대상 독자 (프롬프트에 사용)')
    category = models.ForeignKey('Category', on_delete=models.PROTECT, related_name='series')
    total_episodes = models.PositiveIntegerField(default=0, help_text='기획된 총 회차 수 (0편 포함)')
    is_active = models.BooleanField(default=True, help_text='자동 발행 대상 여부')
    create_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '칼럼 시리즈'
        verbose_name_plural = '칼럼 시리즈'
        ordering = ['-create_date']

    def __str__(self):
        return self.title

    @property
    def published_episodes(self):
        """발행된 회차 QuerySet (회차 순 정렬)."""
        return self.episodes.filter(is_deleted=False).order_by('episode_number')

    @property
    def published_count(self):
        return self.published_episodes.count()

    @property
    def next_episode_number(self):
        """다음에 발행할 회차 번호. 아직 없으면 0(오리엔테이션)부터."""
        last = self.published_episodes.values_list('episode_number', flat=True).last()
        return 0 if last is None else last + 1

    @property
    def is_complete(self):
        return bool(self.total_episodes) and self.published_count >= self.total_episodes


class Question(models.Model):
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='author_question')
    subject = models.CharField(max_length=200)
    content = models.TextField()
    create_date = models.DateTimeField(db_index=True)  # 인덱스 추가 (정렬에 자주 사용)
    modify_date = models.DateTimeField(null=True, blank=True)
    voter = models.ManyToManyField(User, related_name='voter_question')  # 추천인 추가
    view_count = models.PositiveIntegerField(default=0, db_index=True)  # 인덱스 추가 (인기순 정렬에 사용)
    category = models.ForeignKey(Category, on_delete=models.PROTECT)  # 카테고리 필수 (ForeignKey는 자동 인덱스)
    image = models.ImageField(upload_to='questions/', blank=True, null=True, validators=[validate_image_file])  # 보안: MIME 검증
    file = models.FileField(upload_to='question_files/', blank=True, null=True, validators=[validate_question_file])  # 보안: MIME 검증
    is_deleted = models.BooleanField(default=False, db_index=True)  # 인덱스 추가 (필터링에 자주 사용)
    deleted_date = models.DateTimeField(null=True, blank=True)
    is_locked = models.BooleanField(default=False, help_text="회원 전용 글 (로그인 필요)")  # 글 잠금 기능
    # 운영자 픽 — 관리자(superuser)가 직접 고른 글. 카드가 짙은 인디고로 돋보인다(home.css .is-op-pick)
    operator_pick = models.BooleanField(default=False, db_index=True, verbose_name='운영자 픽')
    operator_pick_at = models.DateTimeField(null=True, blank=True, verbose_name='운영자 픽 지정 시각')
    column_track = models.CharField(max_length=12, choices=TRACK_CHOICES, blank=True, default='',
                                    db_index=True, verbose_name='칼럼 유형')
    # 시리즈 연재 (단편 칼럼은 둘 다 NULL)
    series = models.ForeignKey(
        'ColumnSeries', on_delete=models.SET_NULL, null=True, blank=True, related_name='episodes'
    )
    episode_number = models.PositiveIntegerField(
        null=True, blank=True, db_index=True, help_text='시리즈 내 회차 (0=오리엔테이션)'
    )

    def __str__(self):
            return self.subject

    class Meta:
        db_table = 'pybo_question'

    @property
    def filename(self):
        """파일명만 반환"""
        if self.file:
            import os
            return os.path.basename(self.file.name)
        return None

    # 연구팀(AI 연구실) 계정 — 관리자가 대신 본문을 고칠 수 있는 글
    BOT_USERNAME = 'techchang연구팀'

    def can_edit(self, user) -> bool:
        """작성자 본인, 또는 관리자(스태프)가 연구팀 칼럼을 고칠 때."""
        if not getattr(user, 'is_authenticated', False):
            return False
        if user == self.author:
            return True
        return bool((user.is_staff or user.is_superuser)
                    and getattr(self.author, 'username', '') == self.BOT_USERNAME)

    # 이보다 짧은 회원 글은 검색엔진에 내놓지 않는다(noindex + 사이트맵 제외).
    # GSC '크롤링됨 - 현재 색인이 생성되지 않음' 25건 = 짧은 질문·테스트 글이 품질 신호를 깎는 자리(2026-10-09).
    INDEX_MIN_CHARS = 200

    @property
    def is_column(self) -> bool:
        return getattr(self.author, 'username', '') == self.BOT_USERNAME

    @property
    def is_indexable(self) -> bool:
        """검색엔진 색인 대상인가 — 연구팀 칼럼은 항상, 회원 글은 본문이 충분히 길 때만."""
        if self.is_deleted or self.is_locked:
            return False
        if self.is_column:
            return True
        import re
        body = re.sub(r'\s+', '', re.sub(r'!\[[^\]]*\]\([^)]*\)', '', self.content or ''))
        return len(body) >= self.INDEX_MIN_CHARS

    @property
    def lead_image_url(self) -> str:
        """대표 이미지 절대 주소 — 첨부 이미지, 없으면 본문 첫 그림(칼럼 차트). 없으면 ''."""
        import re
        if self.image:
            url = self.image.url
        else:
            m = re.search(r'!\[[^\]]*\]\(\s*([^)\s]+)', self.content or '')
            url = m.group(1) if m else ''
        if url.startswith('/'):
            url = 'https://techchang.com' + url
        return url if url.startswith('http') else ''

    @property
    def seo_description(self):
        """검색결과·SNS 미리보기용 요약 (본문 마크다운을 걷어낸 첫 문단, 155자).

        이게 없으면 모든 글이 base.html 의 사이트 기본 설명을 공유해서, 검색결과에
        같은 문구가 반복되고 CTR 이 떨어진다(2026-09 회의 안건). 제목과 겹치지 않게
        머리말(#) 줄은 건너뛰고 첫 본문 문단부터 쓴다.
        """
        import re

        text = self.content or ''
        text = re.sub(r'```.*?```', ' ', text, flags=re.DOTALL)      # 코드블록
        text = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', text)            # 이미지
        text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)         # 링크 → 글자만

        parts = []
        for line in text.splitlines():
            line = line.strip()
            # 머리말·표·구분선·인용부호는 요약에 넣지 않는다
            if not line or line.startswith(('#', '|', '>', '[//]:')) or re.fullmatch(r'[-=*_\s]{3,}', line):
                continue
            line = re.sub(r'^\s*(?:[-*+]|\d+\.)\s+', '', line)       # 목록 기호
            parts.append(line)
            if sum(len(p) for p in parts) >= 200:
                break

        summary = re.sub(r'[*_`~#]', '', ' '.join(parts))
        summary = re.sub(r'\s+', ' ', summary).strip()
        if len(summary) <= 155:
            return summary
        cut = summary[:155]
        # 가능하면 문장 끝에서 자른다
        end = max(cut.rfind('. '), cut.rfind('다. '), cut.rfind('! '), cut.rfind('? '))
        return (cut[:end + 1] if end > 80 else cut.rstrip()) + '…'

    @property
    def plain_text(self):
        """본문 전체를 평문으로 — 구조화 데이터(DiscussionForumPosting)의 'text'.

        구글은 토론 글에 text·image·video 중 하나를 요구한다. 예전엔 제목·요약만 넣어
        Search Console 에서 '심각한 문제'로 잡혔다(2026-10-11). 마크다운 기호만 걷어 내고 내용은 남긴다.
        """
        import re

        text = self.content or ''
        text = re.sub(r'```[^\n]*\n?', '', text)                       # 코드 울타리(코드 내용은 남긴다)
        text = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', text)              # 이미지
        text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)           # 링크 → 글자만
        text = re.sub(r'^\s*\[//\]:.*$', '', text, flags=re.M)         # 마크다운 주석(도판 표식)
        text = re.sub(r'^\s{0,3}(?:#{1,6}\s+|>\s?|[-*+]\s+|\d+\.\s+)', '', text, flags=re.M)
        text = re.sub(r'^\s*\|?[-:| ]{3,}\|?\s*$', '', text, flags=re.M)   # 표 구분선
        text = re.sub(r'[*_`~]{1,3}', '', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()[:5000]

    @property
    def author_public_url(self):
        """작성자를 가리키는 공개 페이지 주소(구조화 데이터 author.url) — 없으면 ''.

        회원 프로필(/profile/)은 로그인이 필요해 검색엔진이 볼 수 없다. 관리자 승인을 거쳐 공개된
        포트폴리오가 있는 회원만 그 주소를 쓴다.
        """
        from django.urls import reverse

        portfolio = Portfolio.objects.filter(user_id=self.author_id).first()
        if portfolio and portfolio.is_publicly_visible():
            return 'https://techchang.com' + reverse('community:portfolio_view', args=[self.author_id])
        return ''

    @property
    def all_images(self):
        """레거시 단일 image + 갤러리 image를 합쳐 반환 (표시용)"""
        images = []
        if self.image:
            images.append(self.image)
        images.extend(qi.image for qi in self.images.all())
        return images


class QuestionImage(models.Model):
    """질문에 첨부되는 다중 이미지 (1:N)"""
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='questions/', validators=[validate_image_file])  # 보안: MIME 검증
    create_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'pybo_question_image'
        ordering = ['id']

    def __str__(self):
        return f'{self.question_id} - {self.image.name}'


class Answer(models.Model):
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='author_answer')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    content = models.TextField()
    create_date = models.DateTimeField(db_index=True)  # 인덱스 추가 (정렬에 자주 사용)
    modify_date = models.DateTimeField(null=True, blank=True)
    voter = models.ManyToManyField(User, related_name='voter_answer')
    is_ai = models.BooleanField(default=False)  # AI가 생성한 답변인지 표시
    image = models.ImageField(upload_to='answers/', blank=True, null=True)  # 이미지 첨부
    is_deleted = models.BooleanField(default=False, db_index=True)  # 인덱스 추가 (필터링에 자주 사용)
    deleted_date = models.DateTimeField(null=True, blank=True)  # 삭제 날짜

    class Meta:
        db_table = 'pybo_answer'

class Comment(models.Model):
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField()
    create_date = models.DateTimeField(db_index=True)  # 인덱스 추가 (정렬에 자주 사용)
    modify_date = models.DateTimeField(null=True, blank=True)
    question = models.ForeignKey(Question, null=True, blank=True, on_delete=models.CASCADE)
    answer = models.ForeignKey(Answer, null=True, blank=True, on_delete=models.CASCADE)
    image = models.ImageField(upload_to='comments/', blank=True, null=True)  # 이미지 첨부

    class Meta:
        db_table = 'pybo_comment'
        ordering = ['create_date']  # 오래된 댓글부터 표시 (최신 댓글이 아래로)

    def clean(self):
        """데이터 무결성 검증: question 또는 answer 중 정확히 하나만 있어야 함"""
        from django.core.exceptions import ValidationError

        if not self.question and not self.answer:
            raise ValidationError('댓글은 질문 또는 답변 중 하나에 연결되어야 합니다.')

        if self.question and self.answer:
            raise ValidationError('댓글은 질문과 답변 둘 다에 연결될 수 없습니다.')


# 끝말잇기 게임 모델
class WordChainGame(models.Model):
    """끝말잇기 게임 세션"""
    STATUS_CHOICES = [
        ('waiting', '대기중'),
        ('active', '진행중'),
        ('finished', '종료됨'),
    ]

    title = models.CharField(max_length=100, default="끝말잇기 게임")
    creator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_games')
    participants = models.ManyToManyField(User, related_name='wordchain_games', blank=True)
    max_participants = models.IntegerField(default=4, help_text="최대 참가자 수")
    create_date = models.DateTimeField(auto_now_add=True)
    start_date = models.DateTimeField(null=True, blank=True, help_text="게임 시작 시간")
    end_date = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='waiting')
    current_turn = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='current_turn_games', help_text="현재 차례인 사용자")
    participant_count = models.IntegerField(default=0)
    
    class Meta:
        db_table = 'pybo_wordchaingame'
        ordering = ['-create_date']

    def __str__(self):
        return f"{self.title} - {self.get_status_display()}"
    
    @property
    def last_word(self):
        """마지막 단어 반환"""
        last_entry = self.entries.order_by('-create_date').first()
        return last_entry.word if last_entry else None
    
    @property
    def expected_first_char(self):
        """다음에 입력해야 할 첫 글자"""
        last_word = self.last_word
        return last_word[-1] if last_word else None

    def get_next_turn(self):
        """다음 차례 사용자 반환"""
        participants_list = list(self.participants.all().order_by('id'))
        if not participants_list:
            return None

        if not self.current_turn:
            # 첫 턴은 생성자
            return self.creator if self.creator in participants_list else participants_list[0]

        try:
            current_index = participants_list.index(self.current_turn)
            next_index = (current_index + 1) % len(participants_list)
            return participants_list[next_index]
        except ValueError:
            return participants_list[0]

    def advance_turn(self):
        """턴을 다음 사용자로 넘김"""
        self.current_turn = self.get_next_turn()
        self.save()

    def can_join(self, user):
        """사용자가 참가 가능한지 확인"""
        if self.status != 'waiting':
            return False, "이미 시작되었거나 종료된 게임입니다."
        if self.participants.count() >= self.max_participants:
            return False, "참가자가 꽉 찼습니다."
        if self.participants.filter(id=user.id).exists():
            return False, "이미 참가 중입니다."
        return True, "참가 가능"

    def can_start(self, user):
        """게임을 시작할 수 있는지 확인"""
        if user != self.creator:
            return False, "방장만 게임을 시작할 수 있습니다."
        if self.status != 'waiting':
            return False, "이미 시작되었거나 종료된 게임입니다."
        if self.participants.count() < 2:
            return False, "최소 2명 이상의 참가자가 필요합니다."
        return True, "시작 가능"


class WordChainEntry(models.Model):
    """끝말잇기 게임의 개별 단어 항목"""
    game = models.ForeignKey(WordChainGame, on_delete=models.CASCADE, related_name='entries')
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    word = models.CharField(max_length=50)
    create_date = models.DateTimeField(auto_now_add=True)
    is_valid = models.BooleanField(default=True)  # 단어의 유효성
    
    class Meta:
        db_table = 'pybo_wordchainentry'
        ordering = ['create_date']
        unique_together = ['game', 'word']  # 같은 게임에서 중복 단어 방지

    def __str__(self):
        return f"{self.game.title} - {self.word} ({self.author.username})"


class WordChainChatMessage(models.Model):
    """끝말잇기 게임 내 채팅 메시지"""
    game = models.ForeignKey(WordChainGame, on_delete=models.CASCADE, related_name='chat_messages')
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField()
    create_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'pybo_wordchainchatmessage'
        ordering = ['create_date']

    def __str__(self):
        return f"{self.game.title} - {self.author.username}: {self.message[:20]}"

# ========== 틱택토 게임 ==========
class TicTacToeGame(models.Model):
    """틱택토 게임 (3x3 오목)"""
    STATUS_CHOICES = [
        ('waiting', '대기중'),
        ('playing', '진행중'),
        ('finished', '종료'),
    ]
    
    title = models.CharField(max_length=200, verbose_name='게임 제목')
    creator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_tictactoe_games', verbose_name='생성자')
    player_x = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='tictactoe_x', verbose_name='플레이어 X')
    player_o = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='tictactoe_o', verbose_name='플레이어 O')
    current_turn = models.CharField(max_length=1, choices=[('X', 'X'), ('O', 'O')], default='X', verbose_name='현재 턴')
    board_state = models.JSONField(default=list, verbose_name='보드 상태')  # 3x3 배열
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='waiting', verbose_name='상태')
    winner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='won_tictactoe_games', verbose_name='승자')
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='생성일')
    start_date = models.DateTimeField(null=True, blank=True, verbose_name='시작일')
    end_date = models.DateTimeField(null=True, blank=True, verbose_name='종료일')
    
    def __str__(self):
        return f"{self.title} ({self.get_status_display()})"
    
    def save(self, *args, **kwargs):
        # 보드 초기화
        if not self.board_state:
            self.board_state = [['', '', ''], ['', '', ''], ['', '', '']]
        super().save(*args, **kwargs)
    
    class Meta:
        db_table = 'pybo_tictactoegame'
        verbose_name = '틱택토 게임'
        verbose_name_plural = '틱택토 게임 목록'
        ordering = ['-create_date']


# ========== 숫자야구 게임 ==========
class NumberBaseballGame(models.Model):
    """숫자야구 게임"""
    DIFFICULTY_CHOICES = [
        ('normal', '일반 (10회 시도, 시간 무제한)'),
        ('hard', '하드 (7회 시도, 5분 제한)'),
    ]

    STATUS_CHOICES = [
        ('playing', '진행중'),
        ('won', '성공'),
        ('giveup', '포기'),
        ('timeout', '시간초과'),
    ]

    player = models.ForeignKey(User, on_delete=models.CASCADE, related_name='baseball_games', verbose_name='플레이어')
    difficulty = models.CharField(max_length=10, choices=DIFFICULTY_CHOICES, default='normal', verbose_name='난이도')
    secret_number = models.CharField(max_length=4, verbose_name='정답 숫자')  # 4자리 숫자
    attempts = models.IntegerField(default=0, verbose_name='시도 횟수')
    max_attempts = models.IntegerField(default=10, verbose_name='최대 시도 횟수')
    time_limit = models.IntegerField(default=0, verbose_name='시간 제한 (초)')  # 0이면 무제한
    time_elapsed = models.IntegerField(default=0, verbose_name='경과 시간 (초)')
    consecutive_misses = models.IntegerField(default=0, verbose_name='연속 실패 횟수')  # 하드모드 페널티용
    inactivity_limit = models.IntegerField(default=0, verbose_name='비활동 제한 (초)')  # 0이면 무제한, 하드모드용
    last_activity_time = models.DateTimeField(null=True, blank=True, verbose_name='마지막 활동 시간')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='playing', verbose_name='상태', db_index=True)
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='생성일', db_index=True)
    end_date = models.DateTimeField(null=True, blank=True, verbose_name='종료일')

    def __str__(self):
        return f"{self.player.username}의 숫자야구 게임 ({self.attempts}회 시도)"

    class Meta:
        db_table = 'pybo_numberbaseballgame'
        verbose_name = '숫자야구 게임'
        verbose_name_plural = '숫자야구 게임 목록'
        ordering = ['-create_date']
        indexes = [
            models.Index(fields=['player', 'status'], name='bb_player_status_idx'),
            models.Index(fields=['player', '-create_date'], name='bb_player_date_idx'),
        ]


class NumberBaseballAttempt(models.Model):
    """숫자야구 시도 기록"""
    game = models.ForeignKey(NumberBaseballGame, on_delete=models.CASCADE, related_name='attempt_records', verbose_name='게임')
    guess_number = models.CharField(max_length=4, verbose_name='추측 숫자')
    strikes = models.IntegerField(verbose_name='스트라이크')
    balls = models.IntegerField(verbose_name='볼')
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='시도 시간')
    
    def __str__(self):
        return f"{self.guess_number} - {self.strikes}S {self.balls}B"
    
    class Meta:
        db_table = 'pybo_numberbaseballattempt'
        verbose_name = '숫자야구 시도'
        verbose_name_plural = '숫자야구 시도 기록'
        ordering = ['create_date']


# ========== 방명록 ==========
class GuestBook(models.Model):
    """포스트잇 스타일 방명록"""
    COLOR_CHOICES = [
        ('#fff475', '노란색'),
        ('#ff7eb9', '핑크색'),
        ('#7afcff', '하늘색'),
        ('#c7f0bd', '연두색'),
        ('#ffc891', '주황색'),
        ('#d9b3ff', '보라색'),
    ]

    FONT_CHOICES = [
        ('Gungsuh', '궁서체'),
        ('Nanum Gothic', '나눔고딕'),
        ('Nanum Myeongjo', '나눔명조'),
        ('Nanum Pen Script', '나눔손글씨'),
        ('Jua', '주아체'),
        ('Do Hyeon', '도현체'),
        ('Black Han Sans', '검은고딕'),
    ]

    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='guestbook_entries', verbose_name='작성자')
    content = models.TextField(max_length=200, verbose_name='내용')
    color = models.CharField(max_length=7, choices=COLOR_CHOICES, default='#fff475', verbose_name='색상')
    font_family = models.CharField(max_length=50, choices=FONT_CHOICES, default='Gungsuh', verbose_name='글꼴')
    position_x = models.IntegerField(default=0, verbose_name='X 위치')
    position_y = models.IntegerField(default=0, verbose_name='Y 위치')
    rotation = models.FloatField(default=0, verbose_name='회전 각도')  # -5 ~ 5 정도
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='작성일', db_index=True)
    modify_date = models.DateTimeField(auto_now=True, verbose_name='수정일')

    def __str__(self):
        return f"{self.author.username}의 방명록 ({self.create_date.strftime('%Y-%m-%d')})"

    class Meta:
        db_table = 'pybo_guestbook'
        verbose_name = '방명록'
        verbose_name_plural = '방명록 목록'
        ordering = ['-create_date']
        indexes = [
            models.Index(fields=['-create_date'], name='gb_create_date_idx'),
        ]


# ========== 2048 게임 ==========
class Game2048(models.Model):
    """2048 게임"""
    DIFFICULTY_CHOICES = [
        ('normal', '일반 (시간 무제한)'),
        ('hard', '하드 (비활동 시간 제한)'),
    ]

    STATUS_CHOICES = [
        ('playing', '진행중'),
        ('won', '승리'),
        ('lost', '패배'),
        ('timeout', '시간초과'),
    ]

    player = models.ForeignKey(User, on_delete=models.CASCADE, related_name='game2048_records', verbose_name='플레이어')
    difficulty = models.CharField(max_length=10, choices=DIFFICULTY_CHOICES, default='normal', verbose_name='난이도')
    board_state = models.JSONField(default=list, verbose_name='보드 상태')  # 4x4 배열
    score = models.IntegerField(default=0, verbose_name='점수')
    best_score = models.IntegerField(default=0, verbose_name='최고 점수', db_index=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='playing', verbose_name='상태', db_index=True)
    moves = models.IntegerField(default=0, verbose_name='이동 횟수')
    inactivity_limit = models.IntegerField(default=0, verbose_name='비활동 제한 (초)')  # 0이면 무제한
    last_activity_time = models.DateTimeField(null=True, blank=True, verbose_name='마지막 활동 시간')
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='생성일', db_index=True)
    end_date = models.DateTimeField(null=True, blank=True, verbose_name='종료일')

    def __str__(self):
        return f"{self.player.username}의 2048 게임 - {self.score}점"

    def save(self, *args, **kwargs):
        # 보드 초기화 (빈 4x4 배열)
        if not self.board_state:
            self.board_state = [[0]*4 for _ in range(4)]
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'pybo_game2048'
        verbose_name = '2048 게임'
        verbose_name_plural = '2048 게임 기록'
        ordering = ['-create_date']
        indexes = [
            models.Index(fields=['player', 'status'], name='g2048_player_status_idx'),
            models.Index(fields=['player', '-best_score'], name='g2048_player_best_idx'),
            models.Index(fields=['player', '-create_date'], name='g2048_player_date_idx'),
        ]


# ========== 지뢰찾기 게임 ==========
def get_default_board_state():
    """지뢰찾기 보드 상태 기본값"""
    return {
        'mines': [],  # 지뢰 위치 [[row, col], ...]
        'revealed': [],  # 공개된 칸 [[row, col], ...]
        'flagged': [],  # 깃발 꽂은 칸 [[row, col], ...]
    }

class MinesweeperGame(models.Model):
    """지뢰찾기 게임"""
    DIFFICULTY_CHOICES = [
        ('easy', '쉬움 (9x9, 10개)'),
        ('medium', '보통 (16x16, 40개)'),
        ('hard', '어려움 (16x30, 99개)'),
    ]

    STATUS_CHOICES = [
        ('playing', '진행중'),
        ('won', '승리'),
        ('lost', '패배'),
    ]

    player = models.ForeignKey(User, on_delete=models.CASCADE, related_name='minesweeper_games', verbose_name='플레이어')
    difficulty = models.CharField(max_length=10, choices=DIFFICULTY_CHOICES, default='easy', verbose_name='난이도')
    rows = models.IntegerField(default=9, verbose_name='행 수')
    cols = models.IntegerField(default=9, verbose_name='열 수')
    mines_count = models.IntegerField(default=10, verbose_name='지뢰 수')
    board_state = models.JSONField(default=get_default_board_state, verbose_name='보드 상태')  # mines, revealed, flagged
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='playing', verbose_name='상태', db_index=True)
    time_elapsed = models.IntegerField(default=0, verbose_name='소요 시간 (초)')
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='생성일', db_index=True)
    end_date = models.DateTimeField(null=True, blank=True, verbose_name='종료일')

    def __str__(self):
        return f"{self.player.username}의 지뢰찾기 ({self.difficulty})"

    def save(self, *args, **kwargs):
        # 보드 초기화 확인
        if not self.board_state or not isinstance(self.board_state, dict):
            self.board_state = get_default_board_state()
        # 키가 없으면 추가
        if 'mines' not in self.board_state:
            self.board_state['mines'] = []
        if 'revealed' not in self.board_state:
            self.board_state['revealed'] = []
        if 'flagged' not in self.board_state:
            self.board_state['flagged'] = []
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'pybo_minesweepergame'
        verbose_name = '지뢰찾기 게임'
        verbose_name_plural = '지뢰찾기 게임 기록'
        ordering = ['-create_date']
        indexes = [
            models.Index(fields=['player', 'status'], name='ms_player_status_idx'),
            models.Index(fields=['player', 'difficulty', '-time_elapsed'], name='ms_player_diff_time_idx'),
        ]


# ========== 포트폴리오 ==========
class Portfolio(models.Model):
    """사용자 포트폴리오"""
    THEME_CHOICES = [
        ('light', '라이트 모드'),
        ('dark', '다크 모드'),
    ]

    # 게시 승인 상태 - 장난성 포트폴리오 방지를 위해 관리자 승인 후에만 공개
    APPROVAL_STATUS_CHOICES = [
        ('draft', '작성 중'),
        ('pending', '승인 대기'),
        ('approved', '승인됨'),
        ('rejected', '반려됨'),
    ]

    GRADIENT_CHOICES = [
        ('linear-gradient(135deg, #667eea 0%, #764ba2 100%)', '보라 그라데이션'),
        ('linear-gradient(135deg, #f093fb 0%, #f5576c 100%)', '핑크 그라데이션'),
        ('linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)', '파랑 그라데이션'),
        ('linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)', '초록 그라데이션'),
        ('linear-gradient(135deg, #fa709a 0%, #fee140 100%)', '노랑 그라데이션'),
        ('linear-gradient(135deg, #30cfd0 0%, #330867 100%)', '다크 블루 그라데이션'),
        ('linear-gradient(135deg, #a8edea 0%, #fed6e3 100%)', '파스텔 그라데이션'),
        ('linear-gradient(135deg, #ff9a9e 0%, #fecfef 100%)', '로즈 그라데이션'),
        ('linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%)', '복숭아 그라데이션'),
        ('linear-gradient(135deg, #ff6e7f 0%, #bfe9ff 100%)', '선셋 그라데이션'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='portfolio', verbose_name='사용자')
    display_name = models.CharField(max_length=100, default='', blank=True, verbose_name='표시 이름', help_text='포트폴리오에 표시될 이름 (비워두면 사용자명 사용)')
    title = models.CharField(max_length=100, default='', blank=True, verbose_name='직업/역할')
    bio = models.TextField(max_length=500, default='', blank=True, verbose_name='자기소개')
    location = models.CharField(max_length=100, default='', blank=True, verbose_name='위치')
    email = models.EmailField(max_length=100, default='', blank=True, verbose_name='이메일')

    # 소셜 링크
    github_url = models.URLField(max_length=200, default='', blank=True, verbose_name='GitHub URL')
    linkedin_url = models.URLField(max_length=200, default='', blank=True, verbose_name='LinkedIn URL')
    website_url = models.URLField(max_length=200, default='', blank=True, verbose_name='개인 웹사이트')

    # 기술 스택 (JSON 배열)
    skills = models.JSONField(default=list, blank=True, verbose_name='기술 스택')

    # 프로필 이미지
    profile_image = models.ImageField(upload_to='portfolio/profiles/', blank=True, null=True, verbose_name='프로필 이미지')

    # 배경 그라데이션
    hero_gradient = models.CharField(max_length=200, default='linear-gradient(135deg, #667eea 0%, #764ba2 100%)', verbose_name='히어로 배경')
    skills_gradient = models.CharField(max_length=200, default='linear-gradient(135deg, #f093fb 0%, #f5576c 100%)', verbose_name='스킬 배경')

    # 배경 타입 및 커스텀 색상 (고급 옵션)
    BACKGROUND_TYPE_CHOICES = [
        ('gradient', '그라데이션'),
        ('solid', '단색 (브랜드)'),
        ('white', '화이트'),
        ('custom', '커스텀 색상'),
        ('image', '배경 이미지'),
    ]

    hero_background_type = models.CharField(max_length=20, choices=BACKGROUND_TYPE_CHOICES, default='gradient', verbose_name='히어로 배경 타입')
    skills_background_type = models.CharField(max_length=20, choices=BACKGROUND_TYPE_CHOICES, default='gradient', verbose_name='스킬 배경 타입')

    hero_custom_color = models.CharField(max_length=7, blank=True, default='', verbose_name='히어로 커스텀 색상', help_text='HEX 색상 코드 (예: #667eea)')
    skills_custom_color = models.CharField(max_length=7, blank=True, default='', verbose_name='스킬 커스텀 색상', help_text='HEX 색상 코드 (예: #f093fb)')

    hero_solid_color = models.CharField(max_length=200, blank=True, default='', verbose_name='히어로 단색 배경', help_text='브랜드 색상 gradient 값')
    skills_solid_color = models.CharField(max_length=200, blank=True, default='', verbose_name='스킬 단색 배경', help_text='브랜드 색상 gradient 값')

    # 히어로 배경 이미지
    hero_background_image = models.ImageField(upload_to='portfolio/hero_backgrounds/', blank=True, null=True, verbose_name='히어로 배경 이미지')
    hero_image_position_x = models.PositiveSmallIntegerField(default=50, verbose_name='배경 X 위치 (%)')
    hero_image_position_y = models.PositiveSmallIntegerField(default=50, verbose_name='배경 Y 위치 (%)')
    hero_image_zoom = models.PositiveSmallIntegerField(default=100, verbose_name='배경 확대 비율 (%)')
    hero_image_overlay_opacity = models.PositiveSmallIntegerField(default=40, verbose_name='오버레이 투명도 (%)')

    # 비개발 직군 스킬 시스템
    skills_with_levels = models.JSONField(
        default=list,
        blank=True,
        verbose_name='레벨별 스킬',
        help_text='[{"name": "Excel", "level": "Expert"}, ...]'
    )

    categorized_skills = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='카테고리별 스킬',
        help_text='{"Office Skills": ["MS Word", "Excel"], "Languages": ["English", "Korean"], ...}'
    )

    free_text_skills = models.TextField(
        blank=True,
        default='',
        verbose_name='자유형 스킬 설명',
        help_text='역량에 대한 자유로운 서술'
    )

    skill_tags = models.JSONField(
        default=list,
        blank=True,
        verbose_name='스킬 태그',
        help_text='자유형 설명과 함께 사용할 키워드 태그'
    )

    # 스킬 표시 설정
    enabled_skill_types = models.JSONField(
        default=list,
        blank=True,
        verbose_name='활성화된 스킬 타입',
        help_text='["simple", "leveled", "categorized", "freetext"] 중 선택'
    )

    # 설정
    is_public = models.BooleanField(default=True, verbose_name='공개 여부')
    theme = models.CharField(max_length=10, choices=THEME_CHOICES, default='light', verbose_name='테마')
    show_experience = models.BooleanField(default=False, verbose_name='경력 사항 표시', help_text='포트폴리오에 경력 사항 섹션 표시 여부')

    # 게시 승인 워크플로우
    approval_status = models.CharField(max_length=10, choices=APPROVAL_STATUS_CHOICES, default='draft', verbose_name='승인 상태')
    approval_requested_at = models.DateTimeField(null=True, blank=True, verbose_name='게시 요청일')
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name='검토일')
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+', verbose_name='검토 관리자')
    rejection_reason = models.TextField(blank=True, default='', verbose_name='반려 사유')

    # 메타 정보
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='생성일')
    modify_date = models.DateTimeField(auto_now=True, verbose_name='수정일')
    view_count = models.PositiveIntegerField(default=0, verbose_name='조회수')

    def get_display_name(self):
        """포트폴리오 표시 이름 반환 (설정된 display_name이 있으면 사용, 없으면 사용자명)"""
        return self.display_name if self.display_name else self.user.username

    def get_absolute_url(self):
        from .portfolio_urls import portfolio_url
        return portfolio_url(self)

    def is_publicly_visible(self):
        """공개 노출 가능 여부 - 관리자 승인 + 공개 설정이 모두 충족되어야 함"""
        return self.approval_status == 'approved' and self.is_public

    def __str__(self):
        return f"{self.user.username}의 포트폴리오"

    class Meta:
        db_table = 'pybo_portfolio'
        verbose_name = '포트폴리오'
        verbose_name_plural = '포트폴리오 목록'
        ordering = ['-create_date']


class Project(models.Model):
    """프로젝트"""

    # 프로젝트 타입 선택지
    PROJECT_TYPE_CHOICES = [
        ('dev', '개발 프로젝트'),
        ('work', '업무 경력'),
        ('education', '교육'),
        ('certificate', '자격증'),
        ('award', '수상'),
        ('activity', '활동'),
        ('other', '기타'),
    ]

    GRADIENT_CHOICES = [
        ('linear-gradient(135deg, #667eea 0%, #764ba2 100%)', '보라 그라데이션'),
        ('linear-gradient(135deg, #f093fb 0%, #f5576c 100%)', '핑크 그라데이션'),
        ('linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)', '파랑 그라데이션'),
        ('linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)', '초록 그라데이션'),
        ('linear-gradient(135deg, #fa709a 0%, #fee140 100%)', '노랑 그라데이션'),
        ('linear-gradient(135deg, #30cfd0 0%, #330867 100%)', '다크 블루 그라데이션'),
        ('linear-gradient(135deg, #a8edea 0%, #fed6e3 100%)', '파스텔 그라데이션'),
        ('linear-gradient(135deg, #ff9a9e 0%, #fecfef 100%)', '로즈 그라데이션'),
        ('linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%)', '복숭아 그라데이션'),
        ('linear-gradient(135deg, #ff6e7f 0%, #bfe9ff 100%)', '선셋 그라데이션'),
    ]

    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name='projects', verbose_name='포트폴리오')
    title = models.CharField(max_length=200, verbose_name='프로젝트 제목')
    description = models.TextField(verbose_name='프로젝트 설명')

    # 프로젝트 타입
    project_type = models.CharField(max_length=20, choices=PROJECT_TYPE_CHOICES, default='dev', verbose_name='타입')

    # 프로젝트 이미지
    image = models.ImageField(upload_to='portfolio/projects/', blank=True, null=True, verbose_name='프로젝트 이미지')

    # 기술 스택 (JSON 배열)
    tech_stack = models.JSONField(default=list, blank=True, verbose_name='기술 스택')

    # 링크
    project_url = models.URLField(max_length=200, default='', blank=True, verbose_name='프로젝트 URL')
    github_url = models.URLField(max_length=200, default='', blank=True, verbose_name='GitHub URL')

    # 기간
    start_date = models.DateField(null=True, blank=True, verbose_name='시작일')
    end_date = models.DateField(null=True, blank=True, verbose_name='종료일')

    # 배경 그라데이션
    background_gradient = models.CharField(max_length=200, default='linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)', verbose_name='배경 그라데이션')

    # 정렬 및 표시
    order = models.IntegerField(default=0, verbose_name='순서')
    is_featured = models.BooleanField(default=False, verbose_name='추천 프로젝트')

    # 메타 정보
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='생성일')
    modify_date = models.DateTimeField(auto_now=True, verbose_name='수정일')

    def __str__(self):
        return f"{self.portfolio.user.username} - {self.title}"

    class Meta:
        db_table = 'pybo_project'
        verbose_name = '프로젝트'
        verbose_name_plural = '프로젝트 목록'
        ordering = ['order', '-create_date']


class Experience(models.Model):
    """경력 사항"""
    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name='experiences', verbose_name='포트폴리오')
    company = models.CharField(max_length=200, verbose_name='회사/기관명')
    position = models.CharField(max_length=100, verbose_name='직책/역할')
    location = models.CharField(max_length=100, blank=True, default='', verbose_name='근무지')

    # 기간
    start_date = models.DateField(verbose_name='시작일')
    end_date = models.DateField(null=True, blank=True, verbose_name='종료일', help_text='재직 중인 경우 비워두세요')
    is_current = models.BooleanField(default=False, verbose_name='현재 재직 중')

    # 상세 설명
    description = models.TextField(blank=True, default='', verbose_name='주요 업무', help_text='담당했던 주요 업무를 설명하세요')

    # 성과 (JSON 배열)
    achievements = models.JSONField(
        default=list,
        blank=True,
        verbose_name='주요 성과',
        help_text='["성과 1", "성과 2", ...] 형식으로 저장'
    )

    # 기술 스택 (선택사항)
    tech_stack = models.JSONField(default=list, blank=True, verbose_name='사용 기술')

    # 정렬
    order = models.IntegerField(default=0, verbose_name='순서', help_text='작은 숫자가 위에 표시됩니다')

    # 메타 정보
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='생성일')
    modify_date = models.DateTimeField(auto_now=True, verbose_name='수정일')

    def get_duration(self):
        """근무 기간을 문자열로 반환"""
        from datetime import date
        start = self.start_date
        end = self.end_date if self.end_date else date.today()

        years = (end.year - start.year)
        months = (end.month - start.month)

        if months < 0:
            years -= 1
            months += 12

        duration_parts = []
        if years > 0:
            duration_parts.append(f"{years}년")
        if months > 0:
            duration_parts.append(f"{months}개월")

        return " ".join(duration_parts) if duration_parts else "1개월 미만"

    def __str__(self):
        return f"{self.portfolio.user.username} - {self.company} ({self.position})"

    class Meta:
        db_table = 'pybo_experience'
        verbose_name = '경력 사항'
        verbose_name_plural = '경력 사항 목록'
        ordering = ['order', '-start_date']


class PortfolioCollection(models.Model):
    """다중 포트폴리오 지원 모델 - 한 사용자가 여러 포트폴리오를 관리"""

    # 표현 방식 - 빌더(구성형) 또는 완성된 HTML 직접 업로드
    CONTENT_MODE_CHOICES = [
        ('builder', '빌더 (구성형)'),
        ('html', 'HTML 직접 업로드'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='portfolio_collections', verbose_name='사용자')
    portfolio_name = models.CharField(max_length=100, verbose_name='포트폴리오 이름')
    slug = models.SlugField(max_length=200, unique=True, verbose_name='URL 슬러그', allow_unicode=True)
    is_published = models.BooleanField(default=False, verbose_name='게시 여부')
    is_main = models.BooleanField(default=False, verbose_name='대표 포트폴리오')
    display_order = models.PositiveIntegerField(default=0, verbose_name='정렬 순서')

    # 표현 방식 이원화 - builder: 아래 구성 필드로 렌더링 / html: 업로드한 HTML을 샌드박스 iframe으로 렌더링
    content_mode = models.CharField(max_length=10, choices=CONTENT_MODE_CHOICES, default='builder', verbose_name='표현 방식')
    html_content = models.TextField(blank=True, default='', verbose_name='업로드 HTML 원본')
    html_filename = models.CharField(max_length=255, blank=True, default='', verbose_name='업로드 파일명')

    # 기본 정보 (Portfolio 모델과 동일)
    display_name = models.CharField(max_length=100, default='', blank=True, verbose_name='표시 이름')
    title = models.CharField(max_length=100, default='', blank=True, verbose_name='직업/역할')
    bio = models.TextField(max_length=500, default='', blank=True, verbose_name='자기소개')
    location = models.CharField(max_length=100, default='', blank=True, verbose_name='위치')
    email = models.EmailField(max_length=100, default='', blank=True, verbose_name='이메일')

    # 소셜 링크
    github_url = models.URLField(max_length=200, default='', blank=True, verbose_name='GitHub URL')
    linkedin_url = models.URLField(max_length=200, default='', blank=True, verbose_name='LinkedIn URL')
    website_url = models.URLField(max_length=200, default='', blank=True, verbose_name='개인 웹사이트')

    # 기술 스택
    skills = models.JSONField(default=list, blank=True, verbose_name='기술 스택')
    profile_image = models.ImageField(upload_to='portfolio/profiles/', blank=True, null=True, verbose_name='프로필 이미지')

    # 배경 그라데이션
    hero_gradient = models.CharField(max_length=200, default='linear-gradient(135deg, #667eea 0%, #764ba2 100%)', verbose_name='히어로 배경')
    skills_gradient = models.CharField(max_length=200, default='linear-gradient(135deg, #f093fb 0%, #f5576c 100%)', verbose_name='스킬 배경')
    hero_background_type = models.CharField(max_length=20, choices=Portfolio.BACKGROUND_TYPE_CHOICES, default='gradient', verbose_name='히어로 배경 타입')
    skills_background_type = models.CharField(max_length=20, choices=Portfolio.BACKGROUND_TYPE_CHOICES, default='gradient', verbose_name='스킬 배경 타입')
    hero_custom_color = models.CharField(max_length=7, blank=True, default='', verbose_name='히어로 커스텀 색상')
    skills_custom_color = models.CharField(max_length=7, blank=True, default='', verbose_name='스킬 커스텀 색상')
    hero_solid_color = models.CharField(max_length=200, blank=True, default='', verbose_name='히어로 단색 배경')
    skills_solid_color = models.CharField(max_length=200, blank=True, default='', verbose_name='스킬 단색 배경')

    # 히어로 배경 이미지
    hero_background_image = models.ImageField(upload_to='portfolio/hero_backgrounds/', blank=True, null=True, verbose_name='히어로 배경 이미지')
    hero_image_position_x = models.PositiveSmallIntegerField(default=50, verbose_name='배경 X 위치 (%)')
    hero_image_position_y = models.PositiveSmallIntegerField(default=50, verbose_name='배경 Y 위치 (%)')
    hero_image_zoom = models.PositiveSmallIntegerField(default=100, verbose_name='배경 확대 비율 (%)')
    hero_image_overlay_opacity = models.PositiveSmallIntegerField(default=40, verbose_name='오버레이 투명도 (%)')

    # 스킬 시스템
    skills_with_levels = models.JSONField(default=list, blank=True, verbose_name='레벨별 스킬')
    categorized_skills = models.JSONField(default=dict, blank=True, verbose_name='카테고리별 스킬')
    free_text_skills = models.TextField(blank=True, default='', verbose_name='자유형 스킬 설명')
    skill_tags = models.JSONField(default=list, blank=True, verbose_name='스킬 태그')
    enabled_skill_types = models.JSONField(default=list, blank=True, verbose_name='활성화된 스킬 타입')

    # 설정
    theme = models.CharField(max_length=10, choices=Portfolio.THEME_CHOICES, default='light', verbose_name='테마')
    show_experience = models.BooleanField(default=False, verbose_name='경력 사항 표시')

    # 게시 승인 워크플로우 - 장난성 포트폴리오 방지를 위해 관리자 승인 후에만 공개
    approval_status = models.CharField(max_length=10, choices=Portfolio.APPROVAL_STATUS_CHOICES, default='draft', verbose_name='승인 상태')
    approval_requested_at = models.DateTimeField(null=True, blank=True, verbose_name='게시 요청일')
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name='검토일')
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+', verbose_name='검토 관리자')
    rejection_reason = models.TextField(blank=True, default='', verbose_name='반려 사유')

    # 메타 정보
    view_count = models.PositiveIntegerField(default=0, verbose_name='조회수')
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='생성일')
    modify_date = models.DateTimeField(auto_now=True, verbose_name='수정일')

    def get_display_name(self):
        return self.display_name if self.display_name else self.user.username

    def get_absolute_url(self):
        from .portfolio_urls import portfolio_url
        return portfolio_url(self)

    def is_publicly_visible(self):
        """공개 노출 가능 여부 - 관리자 승인 + 게시 설정이 모두 충족되어야 함"""
        return self.approval_status == 'approved' and self.is_published

    def is_html_mode(self):
        """완성된 HTML을 직접 업로드해 표현하는 방식인지 여부"""
        return self.content_mode == 'html'

    def __str__(self):
        return f"{self.user.username} - {self.portfolio_name}"

    class Meta:
        db_table = 'community_portfolio_collection'
        verbose_name = '포트폴리오 컬렉션'
        verbose_name_plural = '포트폴리오 컬렉션 목록'
        ordering = ['display_order', '-create_date']
        unique_together = [['user', 'portfolio_name']]
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['user', 'is_published']),
        ]


class PortfolioAsset(models.Model):
    """HTML 업로드 포트폴리오와 함께 쓰는 이미지 에셋.

    업로드한 HTML이 참조하는 사진을 저장한다. raw 뷰에서 HTML 내
    <img src="파일명"> / url(파일명) 참조를 이 에셋의 서빙 URL로 치환한다.
    """
    collection = models.ForeignKey(PortfolioCollection, on_delete=models.CASCADE, related_name='html_assets', verbose_name='포트폴리오')
    image = models.ImageField(upload_to='portfolio/html_assets/', verbose_name='이미지')
    original_name = models.CharField(max_length=255, verbose_name='원본 파일명')
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='업로드일')

    def __str__(self):
        return f"{self.collection.portfolio_name} - {self.original_name}"

    class Meta:
        db_table = 'community_portfolio_asset'
        verbose_name = 'HTML 포트폴리오 이미지'
        verbose_name_plural = 'HTML 포트폴리오 이미지 목록'
        ordering = ['create_date']


class CollectionProject(models.Model):
    """포트폴리오 컬렉션의 프로젝트"""

    portfolio_collection = models.ForeignKey(PortfolioCollection, on_delete=models.CASCADE, related_name='projects', verbose_name='포트폴리오')
    title = models.CharField(max_length=200, verbose_name='프로젝트 제목')
    description = models.TextField(verbose_name='프로젝트 설명')
    project_type = models.CharField(max_length=20, choices=Project.PROJECT_TYPE_CHOICES, default='dev', verbose_name='타입')
    image = models.ImageField(upload_to='portfolio/projects/', blank=True, null=True, verbose_name='프로젝트 이미지')
    tech_stack = models.JSONField(default=list, blank=True, verbose_name='기술 스택')
    project_url = models.URLField(max_length=200, default='', blank=True, verbose_name='프로젝트 URL')
    github_url = models.URLField(max_length=200, default='', blank=True, verbose_name='GitHub URL')
    start_date = models.DateField(null=True, blank=True, verbose_name='시작일')
    end_date = models.DateField(null=True, blank=True, verbose_name='종료일')
    background_gradient = models.CharField(max_length=200, default='linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)', verbose_name='배경 그라데이션')
    order = models.IntegerField(default=0, verbose_name='순서')
    is_featured = models.BooleanField(default=False, verbose_name='추천 프로젝트')
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='생성일')
    modify_date = models.DateTimeField(auto_now=True, verbose_name='수정일')

    def __str__(self):
        return f"{self.portfolio_collection.portfolio_name} - {self.title}"

    class Meta:
        db_table = 'community_collection_project'
        verbose_name = '컬렉션 프로젝트'
        verbose_name_plural = '컬렉션 프로젝트 목록'
        ordering = ['order', '-create_date']


class CollectionExperience(models.Model):
    """포트폴리오 컬렉션의 경력 사항"""

    portfolio_collection = models.ForeignKey(PortfolioCollection, on_delete=models.CASCADE, related_name='experiences', verbose_name='포트폴리오')
    company = models.CharField(max_length=200, verbose_name='회사/기관명')
    position = models.CharField(max_length=100, verbose_name='직책/역할')
    location = models.CharField(max_length=100, blank=True, default='', verbose_name='근무지')
    start_date = models.DateField(verbose_name='시작일')
    end_date = models.DateField(null=True, blank=True, verbose_name='종료일')
    is_current = models.BooleanField(default=False, verbose_name='현재 재직 중')
    description = models.TextField(blank=True, default='', verbose_name='주요 업무')
    achievements = models.JSONField(default=list, blank=True, verbose_name='주요 성과')
    tech_stack = models.JSONField(default=list, blank=True, verbose_name='사용 기술')
    order = models.IntegerField(default=0, verbose_name='순서')
    create_date = models.DateTimeField(auto_now_add=True, verbose_name='생성일')
    modify_date = models.DateTimeField(auto_now=True, verbose_name='수정일')

    def get_duration(self):
        from datetime import date
        start = self.start_date
        end = self.end_date if self.end_date else date.today()
        years = (end.year - start.year)
        months = (end.month - start.month)
        if months < 0:
            years -= 1
            months += 12
        duration_parts = []
        if years > 0:
            duration_parts.append(f"{years}년")
        if months > 0:
            duration_parts.append(f"{months}개월")
        return " ".join(duration_parts) if duration_parts else "1개월 미만"

    def __str__(self):
        return f"{self.portfolio_collection.portfolio_name} - {self.company} ({self.position})"

    class Meta:
        db_table = 'community_collection_experience'
        verbose_name = '컬렉션 경력 사항'
        verbose_name_plural = '컬렉션 경력 사항 목록'
        ordering = ['order', '-start_date']


class DailyVisitor(models.Model):
    """일일 방문자 통계"""
    date = models.DateField(unique=True, verbose_name='날짜')
    visitor_count = models.PositiveIntegerField(default=0, verbose_name='방문자 수')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='생성일시')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='수정일시')

    def __str__(self):
        return f"{self.date} - {self.visitor_count}명"

    class Meta:
        db_table = 'pybo_daily_visitor'
        verbose_name = '일일 방문자'
        verbose_name_plural = '일일 방문자 통계'
        ordering = ['-date']


class RookiePlayer(models.Model):
    """야구선수 키우기 — 회원의 선수. 현역은 한 명, 은퇴한 선수는 기록으로 남는다(retired_at).
    성장 규칙 community/rookie.py, 리그·구단·학교 community/rookie_world.py."""
    ROLE_CHOICES = [('pitcher', '투수'), ('batter', '타자')]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='rookies')
    name = models.CharField(max_length=12, verbose_name='선수 이름')
    number = models.PositiveSmallIntegerField(default=0, verbose_name='등번호')
    role = models.CharField(max_length=8, choices=ROLE_CHOICES, verbose_name='포지션')
    team = models.CharField(max_length=10, verbose_name='희망 구단')  # KBO 구단 코드 — 드래프트 때 이 팀 지명 확률이 오른다
    league = models.CharField(max_length=10, default='little', db_index=True, verbose_name='리그')   # rookie_world.LEAGUES
    club = models.CharField(max_length=30, blank=True, verbose_name='소속')   # 학교·리틀야구단 이름 또는 프로 구단 코드
    region = models.CharField(max_length=4, blank=True, verbose_name='지역')
    age = models.PositiveSmallIntegerField(default=12, verbose_name='나이')
    grade = models.PositiveSmallIntegerField(default=6, verbose_name='학년')      # 아마추어만(프로는 0)
    grade_since = models.DateField(null=True, blank=True, verbose_name='지금 학년이 된 날')
    potential = models.PositiveSmallIntegerField(default=80, verbose_name='잠재력')   # 능력치가 오를 수 있는 상한(숨김)
    traits = models.JSONField(default=list, blank=True, verbose_name='숨은 성장 특성')
    traits_seen = models.JSONField(default=list, blank=True, verbose_name='드러난 특성')
    pending = models.JSONField(default=dict, blank=True, verbose_name='진로 결정 대기')  # 진학 지원·드래프트 제안
    career = models.JSONField(default=dict, blank=True, verbose_name='경력')   # 거쳐 온 학교·드래프트·해외 진출(rookie_career)
    age_season = models.PositiveSmallIntegerField(default=0, verbose_name='나이를 먹은 시즌')   # 프로는 시즌 개막마다 한 살
    league_since = models.DateField(null=True, blank=True, verbose_name='지금 리그에 온 날')   # 승격 최소 체류(rookie_career.MIN_STAY)
    retired_at = models.DateTimeField(null=True, blank=True, db_index=True, verbose_name='은퇴')
    stats = models.JSONField(default=dict, verbose_name='능력치')     # {능력 키: 실수}
    focus = models.CharField(max_length=10, blank=True, verbose_name='주특기')   # 성장 ×1.25 인 능력 키
    position = models.CharField(max_length=3, blank=True, verbose_name='수비 위치')  # SP(투수) / C 1B 2B 3B SS OF DH
    # 타순·보직(매일 밤 경기 전 rookie_sim 이 한 계단씩 정한다). 타자: bench lower table contact slugger five,
    # 투수: mop chase win setup closer sp. slot = 타순(1~9, 백업 0) 또는 선발 순번(1~5, 불펜 0)
    lineup = models.CharField(max_length=8, blank=True, verbose_name='타순·보직')
    slot = models.PositiveSmallIntegerField(default=0, verbose_name='타순·선발 순번')
    role_since = models.DateField(null=True, blank=True, verbose_name='지금 타순·보직을 맡은 날')
    ovr = models.FloatField(default=25, db_index=True, verbose_name='종합(OVR)')
    best_ovr = models.FloatField(default=25, verbose_name='최고 OVR')
    tp = models.PositiveIntegerField(default=0, verbose_name='보유 훈련 포인트')
    tp_earned = models.PositiveIntegerField(default=0, verbose_name='누적 획득 TP')
    last_active = models.DateField(verbose_name='마지막 활동일')          # TP 를 번 마지막 날
    settled_through = models.DateField(verbose_name='감쇠 정산일')        # 이날까지 감쇠 반영
    test_on = models.DateField(null=True, blank=True, verbose_name='마지막 승격 심사일')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '야구선수 키우기 선수'
        verbose_name_plural = '야구선수 키우기 선수'
        ordering = ['-ovr']

    def __str__(self):
        return f'{self.name}({self.user.username})'

    @property
    def hand_label(self):
        from .rookie_handedness import label
        return label(self)


class RookieCheer(models.Model):
    """정식 판 응원(4시즌 개편, community/rookie_cheer.py) — 정해진 문구만 고른다.
    보낸 선수·받은 선수가 지워지면 함께 지워진다(탈퇴 때 RookiePlayer 를 지우므로 따로 파기할 것이 없다)."""
    from_player = models.ForeignKey('RookiePlayer', on_delete=models.CASCADE, related_name='cheers_sent')
    to_player = models.ForeignKey('RookiePlayer', on_delete=models.CASCADE, related_name='cheers_got')
    phrase = models.PositiveSmallIntegerField()
    day = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '야구선수 키우기 응원'
        verbose_name_plural = '야구선수 키우기 응원'
        constraints = [models.UniqueConstraint(fields=['from_player', 'to_player', 'day'], name='rk_cheer_once_a_day')]
        indexes = [models.Index(fields=['to_player', 'day'])]


class RookieLog(models.Model):
    """선수 기록 — TP 획득(일일 한도·중복 지급 방지 근거), 훈련, 감쇠, 승격·강등."""
    KIND_CHOICES = [('start', '입단'), ('earn', '획득'), ('train', '훈련'), ('decay', '감쇠'),
                    ('test', '승격 심사'), ('promote', '승격'), ('demote', '강등'), ('award', '수상'),
                    ('role', '타순·보직'), ('career', '진로'), ('mile', '이정표'), ('retire', '은퇴'),
                    ('trait', '특성'), ('cheer', '받은 응원')]

    player = models.ForeignKey(RookiePlayer, on_delete=models.CASCADE, related_name='logs')
    kind = models.CharField(max_length=8, choices=KIND_CHOICES)
    source = models.CharField(max_length=10, blank=True)      # earn: checkin / column / comment
    ref = models.CharField(max_length=40, blank=True)         # earn: 칼럼 id·댓글 id 등(같은 것으로 두 번 못 번다)
    tp = models.IntegerField(default=0)
    text = models.CharField(max_length=200)
    day = models.DateField(db_index=True)                     # 로컬 날짜 — 일일 한도 집계
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '야구선수 키우기 기록'
        verbose_name_plural = '야구선수 키우기 기록'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['player', 'kind', 'day']), models.Index(fields=['player', 'source', 'ref'])]


class RookieSeason(models.Model):
    """야구선수 키우기 시즌 — 4주 144경기. 규칙·시뮬레이션은 community/rookie_league.py."""
    number = models.PositiveIntegerField(unique=True, verbose_name='시즌')
    start = models.DateField()
    end = models.DateField()
    simulated_through = models.DateField(null=True, blank=True, verbose_name='경기 진행일')   # 이날 경기까지 끝남
    slot_through = models.DateTimeField(null=True, blank=True, verbose_name='경기 진행 시각')  # 시간대 진행(rookie_clock): 이 시각 경기까지 끝남
    closed = models.BooleanField(default=False, verbose_name='시상 완료')
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = '야구선수 키우기 시즌'
        verbose_name_plural = '야구선수 키우기 시즌'
        ordering = ['-number']

    def __str__(self):
        return f'시즌 {self.number}'


class RookieSeasonStat(models.Model):
    """선수 한 명의 한 시즌·한 리그 누적 기록. 은퇴해도 기록실에 남도록 이름 등은 따로 적어 둔다."""
    season = models.ForeignKey(RookieSeason, on_delete=models.CASCADE, related_name='stats')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='rookie_stats')
    player = models.ForeignKey(RookiePlayer, null=True, blank=True, on_delete=models.SET_NULL, related_name='season_stats')
    league = models.CharField(max_length=10, db_index=True)           # rookie_world.LEAGUES 코드
    name = models.CharField(max_length=12)
    number = models.PositiveSmallIntegerField(default=0)
    team = models.CharField(max_length=30)                            # 그 시즌 소속(학교 이름 또는 프로 구단 코드)
    role = models.CharField(max_length=8)
    position = models.CharField(max_length=3, blank=True)
    totals = models.JSONField(default=dict)                           # 누적 기록(키는 rookie_league.BAT_KEYS·PIT_KEYS)
    war = models.FloatField(default=0, db_index=True)
    best_ovr = models.FloatField(default=0)                           # 이 시즌·이 리그에서 뛴 날의 최고 OVR(명예의 전당)
    age = models.PositiveSmallIntegerField(default=0)                 # 이 시즌의 나이
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '야구선수 키우기 시즌 기록'
        verbose_name_plural = '야구선수 키우기 시즌 기록'
        unique_together = [('season', 'player', 'league')]


class RookieGame(models.Model):
    """경기 한 판의 내 기록(박스스코어 한 줄)."""
    season = models.ForeignKey(RookieSeason, on_delete=models.CASCADE, related_name='games')
    player = models.ForeignKey(RookiePlayer, on_delete=models.CASCADE, related_name='games')
    league = models.CharField(max_length=10)
    day = models.DateField(db_index=True)
    no = models.PositiveSmallIntegerField(verbose_name='시즌 경기 번호')
    opponent = models.CharField(max_length=30)
    home = models.BooleanField(default=True)
    team_runs = models.PositiveSmallIntegerField(default=0)
    opp_runs = models.PositiveSmallIntegerField(default=0)
    line = models.JSONField(default=dict)
    summary = models.CharField(max_length=80)

    class Meta:
        verbose_name = '야구선수 키우기 경기'
        verbose_name_plural = '야구선수 키우기 경기'
        ordering = ['-day', '-no']
        indexes = [models.Index(fields=['player', 'day'])]


class RookieAward(models.Model):
    """시즌 시상 — MVP·신인왕·골든글러브·타이틀·퓨처스 MVP."""
    season = models.ForeignKey(RookieSeason, on_delete=models.CASCADE, related_name='awards')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='rookie_awards')
    player = models.ForeignKey(RookiePlayer, null=True, blank=True, on_delete=models.SET_NULL, related_name='awards')
    stat = models.ForeignKey(RookieSeasonStat, null=True, blank=True, on_delete=models.SET_NULL, related_name='awards')
    league = models.CharField(max_length=10, default='kbo1', db_index=True)
    kind = models.CharField(max_length=12)          # mvp / rookie / gg / ace / title / minor(하위·아마추어 리그 MVP)
    label = models.CharField(max_length=30)         # '골든글러브 유격수', '홈런왕' …
    position = models.CharField(max_length=3, blank=True)
    name = models.CharField(max_length=12)
    team = models.CharField(max_length=30)
    role = models.CharField(max_length=8)
    value = models.CharField(max_length=80)         # '38홈런', 'WAR 6.2 · .341/.420/.612'
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = '야구선수 키우기 시상'
        verbose_name_plural = '야구선수 키우기 시상'
        ordering = ['season', 'order', 'id']


class LiteCareer(models.Model):
    """야구선수 키우기 라이트 — 한 판 30분, 고1부터 은퇴까지 분기점을 골라 가며 진행하는 커리어(community/rookie_lite.py).
    정식 판(RookiePlayer)과 따로 — 사이트 활동 TP 와 상관없다."""
    mode = models.CharField(max_length=12, choices=[('lite', '라이트 모드'), ('extreme', '익스트림 모드')], default='lite', db_default='lite', db_index=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='lite_careers')
    guest = models.CharField(max_length=32, blank=True, db_index=True)   # 로그인 없이 하는 판 — 세션 표식(로그인하면 계정으로)
    name = models.CharField(max_length=12)
    number = models.PositiveSmallIntegerField(default=0)
    role = models.CharField(max_length=8)                        # pitcher / batter
    position = models.CharField(max_length=3)                    # SP RP / C 1B 2B 3B SS OF DH
    style = models.CharField(max_length=10)                      # rookie_lite.STYLES
    region = models.CharField(max_length=4)
    team = models.CharField(max_length=10)                       # 희망 KBO 구단
    potential = models.PositiveSmallIntegerField(default=70)     # 숨김
    traits = models.JSONField(default=list, blank=True)
    traits_seen = models.JSONField(default=list, blank=True)
    stats = models.JSONField(default=dict)
    ovr = models.FloatField(default=25)
    best_ovr = models.FloatField(default=25)
    age = models.PositiveSmallIntegerField(default=16)
    year = models.PositiveSmallIntegerField(default=1)           # 몇 번째 시즌을 앞두고 있나
    league = models.CharField(max_length=10, default='hs')
    club = models.CharField(max_length=30, blank=True)
    grade = models.PositiveSmallIntegerField(default=1)          # 학생 학년(프로 0)
    pending = models.JSONField(default=dict, blank=True)         # 지금 단계(plan·review·decision·retired)
    flags = models.JSONField(default=dict, blank=True)           # 병역·포스팅·FA·부상·KBO 연차 등
    salary = models.PositiveIntegerField(default=0)              # 만원
    earnings = models.BigIntegerField(default=0)                 # 만원
    mvp = models.PositiveSmallIntegerField(default=0)
    awards = models.PositiveSmallIntegerField(default=0)
    rings = models.PositiveSmallIntegerField(default=0)
    war = models.FloatField(default=0)                           # 프로 통산 WAR
    peak = models.CharField(max_length=10, blank=True)           # 가장 높이 오른 리그
    retired_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '야구선수 키우기 라이트 커리어'
        verbose_name_plural = '야구선수 키우기 라이트 커리어'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name}({self.user.username if self.user_id else '손님'})"

    @property
    def hand_label(self):
        from .rookie_handedness import label
        return label(self)


class LiteSeason(models.Model):
    """라이트 커리어의 한 시즌 — 성적·시상·팀 순위·월별 전광판·성장."""
    career = models.ForeignKey(LiteCareer, on_delete=models.CASCADE, related_name='seasons')
    year = models.PositiveSmallIntegerField()
    age = models.PositiveSmallIntegerField()
    league = models.CharField(max_length=10, db_index=True)
    club = models.CharField(max_length=30)
    duty = models.CharField(max_length=20, blank=True)           # 타순·보직
    games = models.PositiveSmallIntegerField(default=0)          # 팀 경기 수
    totals = models.JSONField(default=dict)
    war = models.FloatField(default=0)
    team_w = models.PositiveSmallIntegerField(default=0)
    team_l = models.PositiveSmallIntegerField(default=0)
    team_rank = models.PositiveSmallIntegerField(default=0)
    team_of = models.PositiveSmallIntegerField(default=0)
    champion = models.BooleanField(default=False)
    awards = models.JSONField(default=list, blank=True)          # [{'kind','label'}]
    months = models.JSONField(default=list, blank=True)          # 전광판 — 달마다 줄
    news = models.JSONField(default=list, blank=True)
    ovr_start = models.FloatField(default=0)
    ovr_end = models.FloatField(default=0)
    deltas = models.JSONField(default=dict, blank=True)
    salary = models.PositiveIntegerField(default=0)              # 만원
    splits = models.JSONField(default=list, blank=True)          # 리그·보직별 몫(시즌 중 콜업·강등이면 둘)
    press = models.JSONField(default=list, blank=True)           # 기사 제목 [{'tag','title','sub'}]
    series = models.JSONField(default=list, blank=True)          # 가을야구·국제대회·아마 결승의 경기 단위 기록(rookie_series)
    env = models.JSONField(default=dict, blank=True)             # 경기 환경 — 시즌 루틴과 조건별 성적(rookie_env)

    @property
    def team_draws(self):
        return max(0, self.games - self.team_w - self.team_l) if self.team_of else 0

    class Meta:
        verbose_name = '야구선수 키우기 라이트 시즌'
        verbose_name_plural = '야구선수 키우기 라이트 시즌'
        ordering = ['career', 'year']
        unique_together = [('career', 'year')]


# ── 테크창 삼국지(docs/samguk/samguk-design.md 9장, 규칙 community/samguk_rules.py) ─────────────
class SamgukDay(models.Model):
    """하루 한 판 — 06:00 에 열리는 그날의 천하. board 는 처음 만든 그대로 둔다(카탈로그를 고쳐도 지난 판은 그대로)."""
    date = models.DateField(unique=True)
    rules_version = models.PositiveSmallIntegerField(default=1)
    board = models.JSONField(default=dict)
    status = models.CharField(max_length=8, default='open')               # open / closed
    winner = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    faction_scores = models.JSONField(default=dict, blank=True)          # {'wei': 점수, ...} 상위 3명 합 ÷ 3
    closed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '테크창 삼국지 하루'
        verbose_name_plural = '테크창 삼국지 하루'
        ordering = ['-date']


class SamgukRun(models.Model):
    """한 사람의 그날 판. state 는 samguk_rules 의 dict 그대로."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='samguk_runs')
    day = models.ForeignKey(SamgukDay, on_delete=models.CASCADE, related_name='runs')
    faction = models.CharField(max_length=8)
    start_city = models.CharField(max_length=16)
    state = models.JSONField(default=dict)
    ap_spent = models.PositiveSmallIntegerField(default=0)
    ap_bonus = models.PositiveSmallIntegerField(default=0)
    score = models.IntegerField(default=0)
    rank = models.PositiveIntegerField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '테크창 삼국지 판'
        verbose_name_plural = '테크창 삼국지 판'
        unique_together = [('user', 'day')]
        indexes = [models.Index(fields=['day', '-score'], name='samguk_run_day_score')]


class SamgukAction(models.Model):
    """행동 기록 — 기보 재생과 부정 검증. seq 로 같은 요청이 두 번 들어와도 한 번만 처리한다."""
    run = models.ForeignKey(SamgukRun, on_delete=models.CASCADE, related_name='actions')
    seq = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=12)
    payload = models.JSONField(default=dict)
    result = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '테크창 삼국지 행동'
        verbose_name_plural = '테크창 삼국지 행동'
        ordering = ['run', 'seq']
        unique_together = [('run', 'seq')]


class SamgukCodex(models.Model):
    """장수 도감 한 칸 — 발견(first_seen) → 등용(first_recruited)."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='samguk_codex')
    general = models.CharField(max_length=32)
    first_seen = models.DateField(null=True, blank=True)
    first_recruited = models.DateField(null=True, blank=True)
    times_recruited = models.PositiveIntegerField(default=0)
    unified_with = models.PositiveIntegerField(default=0)                  # 함께 천하를 통일한 횟수

    class Meta:
        verbose_name = '테크창 삼국지 도감'
        verbose_name_plural = '테크창 삼국지 도감'
        unique_together = [('user', 'general')]


class SamgukMember(models.Model):
    """사람마다 하나 — 세력·기록·튜토리얼(장원·명성은 6단계에서 채운다)."""
    TUTORIAL = [('none', '아직'), ('done', '함'), ('skipped', '건너뜀')]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='samguk')
    faction = models.CharField(max_length=8, blank=True)
    faction_since = models.DateField(null=True, blank=True)
    wins = models.PositiveIntegerField(default=0)
    streak = models.PositiveIntegerField(default=0)
    best_score = models.IntegerField(default=0)
    titles = models.JSONField(default=list, blank=True)
    fame = models.PositiveIntegerField(default=0)
    manor = models.JSONField(default=dict, blank=True)
    beggar = models.JSONField(default=dict, blank=True)
    hide_from_beggar = models.BooleanField(default=False)
    tutorial = models.CharField(max_length=8, choices=TUTORIAL, default='none')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '테크창 삼국지 회원'
        verbose_name_plural = '테크창 삼국지 회원'


class SamgukCampaign(models.Model):
    """계정별 황건의 난 진행 정보. 매일 초기화하는 천하 판과 분리해요."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='samguk_campaign')
    revision = models.PositiveBigIntegerField(default=0)
    state = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)


class SamgukFort(models.Model):
    """A permanent map slot. The primary key determines region and position."""
    campaign = models.OneToOneField(SamgukCampaign, on_delete=models.CASCADE, related_name='fort')
    name_index = models.PositiveSmallIntegerField(default=0)
    custom_name = models.CharField(max_length=8, blank=True, default='')
    defense = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=0)
    power = models.PositiveIntegerField(default=0)
    level = models.PositiveSmallIntegerField(default=1)
    shield = models.DateTimeField(null=True)
    ceasefire = models.DateTimeField(null=True)
    last_attack = models.DateField(null=True)
    last_defense = models.DateTimeField(null=True)
    pending = models.BooleanField(default=False)
    honor = models.JSONField(default=dict)
    muted = models.DateTimeField(null=True)                               # 이때까지 채팅과 방명록을 쓸 수 없어요


class SamgukChat(models.Model):
    """천하도 통합 채팅. 7일 뒤 지우고, 신고된 글만 90일 남겨요(samguk_plaza.purge)."""
    fort = models.ForeignKey(SamgukFort, on_delete=models.CASCADE, related_name='chats')
    text = models.CharField(max_length=100)
    created = models.DateTimeField(db_index=True)
    reporters = models.JSONField(default=list, blank=True)                # 신고한 성 번호
    hidden = models.BooleanField(default=False)

    class Meta:
        verbose_name = '테크창 삼국지 채팅'
        verbose_name_plural = '테크창 삼국지 채팅'


class SamgukSiege(models.Model):
    """One immutable encounter and at most one rematch, visible only to participants."""
    attacker = models.ForeignKey(SamgukFort, on_delete=models.SET_NULL, null=True, related_name='outgoing')
    defender = models.ForeignKey(SamgukFort, on_delete=models.SET_NULL, null=True, related_name='incoming')
    created = models.DateTimeField(db_index=True)
    nonce = models.CharField(max_length=64)
    victory = models.BooleanField()
    letter = models.PositiveSmallIntegerField()
    opened = models.DateTimeField(null=True)
    hidden = models.BooleanField(default=False)
    reported = models.BooleanField(default=False)
    reply = models.PositiveSmallIntegerField(null=True)
    plans = models.JSONField()
    battle = models.JSONField()
    revenge = models.JSONField(default=dict)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['attacker', 'nonce'], name='sg_siege_retry')]


class SamgukGateRun(models.Model):
    fort = models.ForeignKey(SamgukFort, on_delete=models.CASCADE)
    day = models.DateField()
    region = models.PositiveIntegerField()
    army = models.PositiveSmallIntegerField()
    score = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['fort', 'day'], name='sg_gate_daily')]


class SamgukArena(models.Model):
    """결투장 사다리. 성마다 방식별로 한 줄(0 전투 결투, 1 대장전)."""
    fort = models.ForeignKey(SamgukFort, on_delete=models.CASCADE, related_name='arenas')
    mode = models.PositiveSmallIntegerField()
    season = models.CharField(max_length=7, default='pre')
    rating = models.IntegerField(default=1000)
    defense = models.JSONField(null=True)
    version = models.PositiveIntegerField(default=0)
    wins = models.PositiveIntegerField(default=0)
    losses = models.PositiveIntegerField(default=0)
    day = models.DateField(null=True)
    used = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['fort', 'mode'], name='sg_arena_mode')]
        indexes = [models.Index(fields=['mode', 'season', 'rating'], name='sg_arena_ladder')]


class SamgukArenaMatch(models.Model):
    """결투 한 판. 기록은 두 당사자만 다시 볼 수 있어요."""
    attacker = models.ForeignKey(SamgukArena, on_delete=models.SET_NULL, null=True, related_name='outgoing')
    defender = models.ForeignKey(SamgukArena, on_delete=models.SET_NULL, null=True, related_name='incoming')
    day = models.DateField()
    created = models.DateTimeField(db_index=True)
    nonce = models.CharField(max_length=64)
    win = models.BooleanField()
    delta = models.SmallIntegerField()
    battle = models.JSONField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['attacker', 'nonce'], name='sg_arena_retry')]


class SamgukCampaignEntry(models.Model):
    """각 처리 번호에 영입점 증감과 정산 결과를 한 번씩 기록해요."""
    campaign = models.ForeignKey(SamgukCampaign, on_delete=models.CASCADE, related_name='entries')
    revision = models.PositiveBigIntegerField()
    action = models.CharField(max_length=16)
    delta = models.IntegerField()
    balance = models.PositiveIntegerField()
    result = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['campaign', 'revision'], name='sg_campaign_seq')]


class SamgukActivity(models.Model):
    """추가 군령의 근거 — 게임일마다 출석·칼럼 읽기·댓글/답변을 한 줄씩(같은 ref 는 한 번)."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='samguk_activity')
    day = models.DateField()
    source = models.CharField(max_length=10)                              # checkin / column / comment
    ref = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '테크창 삼국지 활동'
        verbose_name_plural = '테크창 삼국지 활동'
        unique_together = [('user', 'day', 'source', 'ref')]


class SamgukInn(models.Model):
    """객잔 — 게임일마다 손님 3명 중 하나를 영입(설계 7.3). offers 는 그날 처음 열 때 정한다."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='samguk_inn')
    day = models.DateField()
    offers = models.JSONField(default=list)
    picked = models.CharField(max_length=32, blank=True)
    reunion = models.BooleanField(default=False)                           # 이미 등록한 장수를 다시 만남(명성 +3)
    traveler_rumor = models.CharField(max_length=40, blank=True)          # 나그네가 남긴 소문(7단계)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '테크창 삼국지 객잔'
        verbose_name_plural = '테크창 삼국지 객잔'
        unique_together = [('user', 'day')]


class SamgukGuestbook(models.Model):
    """남의 장원 방명록(설계 7.2) — 100자, 장원마다 하루 1개. 주인이 숨기거나 지우고, 누구나 신고한다."""
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='samguk_guestbook')
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='samguk_guestbook_written')
    text = models.CharField(max_length=100)
    day = models.DateField()
    hidden = models.BooleanField(default=False)
    reported = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '테크창 삼국지 방명록'
        verbose_name_plural = '테크창 삼국지 방명록'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['owner', '-created_at'], name='samguk_gb_owner')]


class SamgukFriend(models.Model):
    """친구(양방향) — 신청은 A→B pending, 수락하면 A→B·B→A 둘 다 accepted. 차단은 blocked 한 줄."""
    STATUS = [('pending', '신청'), ('accepted', '친구'), ('blocked', '차단')]
    from_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='samguk_friends_out')
    to_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='samguk_friends_in')
    status = models.CharField(max_length=8, choices=STATUS, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '테크창 삼국지 친구'
        verbose_name_plural = '테크창 삼국지 친구'
        unique_together = [('from_user', 'to_user')]


class SamgukLegend(models.Model):
    """외전·기연 시리즈 진행도(설계 8장) — 사람마다 시리즈 하나에 한 줄. progress: {'count', 'days', 'last_day', ...}"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='samguk_legends')
    series = models.CharField(max_length=24)
    step = models.PositiveSmallIntegerField(default=0)
    progress = models.JSONField(default=dict, blank=True)
    completed_at = models.DateField(null=True, blank=True)          # 단계를 다 마침 → 영입 시도 가능
    recruited_at = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '테크창 삼국지 전설 진행'
        verbose_name_plural = '테크창 삼국지 전설 진행'
        unique_together = [('user', 'series')]


class SamgukRumor(models.Model):
    """플레이 중 발견하거나 사람에게 들은 소문. level이 오를수록 구체적인 소문."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='samguk_rumors')
    series = models.CharField(max_length=24)
    level = models.PositiveSmallIntegerField(default=1)
    text = models.CharField(max_length=200)
    source = models.CharField(max_length=8)                          # beggar / inn / board
    heard_on = models.DateField()

    class Meta:
        verbose_name = '테크창 삼국지 소문'
        verbose_name_plural = '테크창 삼국지 소문'
        unique_together = [('user', 'series', 'level')]
