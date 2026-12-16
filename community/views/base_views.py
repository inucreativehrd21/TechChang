
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q, Count, F, Sum
from django.http import Http404, FileResponse, HttpResponse
from django.core.cache import cache
from django.utils import timezone
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.template.response import TemplateResponse
from django.utils.http import urlencode
import logging
import time
import os
import mimetypes
from datetime import timedelta, timezone as datetime_timezone
from urllib.parse import urlsplit

from django.views.decorators.http import require_safe


from ..models import Question, Answer, Comment, Category

DEFAULT_CATEGORIES = ['HRD', '데이터분석', '프로그래밍', '자유게시판', '앨범', '공지사항', '문의']


ROBOTS_PATH = settings.BASE_DIR / 'static' / 'robots.txt'


def robots_txt(request):
    """검색엔진 크롤러용 robots.txt.

    **운영에서는 nginx 가 static/robots.txt 를 직접 서빙하므로 이 뷰를 타지 않는다**
    (`location /robots.txt { alias .../static/robots.txt; }`). 예전에는 이 뷰가 내용을
    따로 만들어 두 벌이 갈라졌고, 뷰만 고치면 운영에 반영되지 않았다. 그래서 같은
    파일을 읽어 내보낸다 — 내용을 바꿀 곳은 static/robots.txt 한 곳뿐이다.
    """
    try:
        body = ROBOTS_PATH.read_text(encoding='utf-8')
    except OSError:
        body = 'User-agent: *\nAllow: /\n\nSitemap: https://techchang.com/sitemap.xml\n'
    return HttpResponse(body, content_type='text/plain; charset=utf-8')


@require_safe
def security_txt(request):
    contact = settings.SECURITY_CONTACT
    if not contact.isascii() or not contact.isprintable() or any(char.isspace() for char in contact):
        raise Http404
    try:
        uri = urlsplit(contact)
        if uri.scheme == 'https':
            valid_contact = uri.hostname and not uri.username and not uri.password
        else:
            valid_contact = uri.scheme in ('mailto', 'tel') and bool(uri.path)
    except ValueError:
        raise Http404 from None
    if not valid_contact:
        raise Http404

    expires = (timezone.now() + timedelta(days=180)).astimezone(datetime_timezone.utc)
    body = f'Contact: {contact}\nExpires: {expires:%Y-%m-%dT%H:%M:%SZ}\nPreferred-Languages: ko, en\n'
    return HttpResponse(body, content_type='text/plain; charset=utf-8')


def indexnow_key(request, key):
    """IndexNow 소유 확인 파일 — /<INDEXNOW_KEY>.txt 가 키를 그대로 돌려준다."""
    if not settings.INDEXNOW_KEY or key != settings.INDEXNOW_KEY:
        raise Http404
    return HttpResponse(key, content_type='text/plain; charset=utf-8')


def sitemap_page(request):
    """사람이 보는 사이트맵 — sitemap.xml 과 같은 범위를 카테고리별로 묶어 보여준다.

    크롤러용 XML 에 XSL 을 붙이는 방법도 있으나 Chrome 이 XSLT 를 제거하는 중이라
    경고 배너가 뜨고 곧 깨진다. 별도 HTML 페이지면 방문자에게도, 내부링크에도 이득이다.
    목록 기준은 QuestionSitemap 과 같아야 하므로 같은 쿼리셋을 가져다 쓴다.
    """
    from django.urls import reverse

    from ..sitemaps import (ColumnSitemap, PostSitemap, PortfolioCollectionSitemap,
                           SeriesSitemap, NewsletterSitemap, StaticViewSitemap)

    posts = sorted(ColumnSitemap().items() + PostSitemap().items(), key=lambda q: q.create_date, reverse=True)
    groups = {}
    for q in posts:
        groups.setdefault(q.category.name if q.category else '기타', []).append(q)

    # 카테고리 순서는 사이트 기본 순서를 따르고, 그 밖의 것은 뒤에 붙인다
    ordered = [(name, groups.pop(name)) for name in DEFAULT_CATEGORIES if name in groups]
    ordered += sorted(groups.items())

    labels = StaticViewSitemap.LABELS
    return render(request, 'community/sitemap_page.html', {
        # 이 페이지 자신은 뺀다 (자기 자신으로 가는 링크)
        'static_pages': [(reverse(name), labels.get(name, name))
                         for name, _p, _f in StaticViewSitemap.PAGES if name != 'sitemap_page'],
        'game_pages': [(reverse(name), labels[name]) for name, _p, _f in StaticViewSitemap.game_pages()],
        'series': SeriesSitemap().items(),
        'newsletters': [item for item in NewsletterSitemap().items() if item != 'list'][:12],
        'groups': ordered,
        'portfolios': PortfolioCollectionSitemap().items(),
        'total': len(posts),
    })


def ensure_default_categories():
    """필수 카테고리가 없으면 생성 — 홈 요청마다 불리므로 있는지는 쿼리 한 번으로 확인한다."""
    existing = set(Category.objects.filter(name__in=DEFAULT_CATEGORIES).values_list('name', flat=True))
    for name in DEFAULT_CATEGORIES:
        if name not in existing:
            Category.objects.get_or_create(name=name, defaults={'description': name})

# 연구실 칼럼 발행 일정 (office_publish cron: 화 HRD / 목 데이터분석 / 토 프로그래밍, 10:00)
LAB_SLOTS = [(1, 'hrd', 'HRD'), (3, 'data', '데이터분석'), (5, 'coding', '프로그래밍')]
WEEKDAYS = '월화수목금토일'
# 홈 야구 칸 전광판에 서는 연구실 사람들(media/lab/chars 픽셀 인물) — (키, 이름, 게임 속 역할)
BALL_CREW = (('lead', '은혜', '감독'), ('coding', '윤성', '코치'), ('data', '수정', '스카우트'), ('editor', '승현', '기자'))


def _home_live_data():
    """홈 라이브 패널의 연구실 소식(다음 칼럼 주제·연재 진행)·야구선수 키우기 런칭 칸 숫자 (5분 캐시)."""
    from office.agents import MEETING_ORDER
    from office.services import take_column_brief
    from ..models import ColumnSeries, NumberBaseballGame, Game2048, MinesweeperGame

    # 회의에서 정해졌고 아직 쓰지 않은 분야별 주제 (공개 페이지에 쓰는 것과 같은 값).
    # 연구실은 별도 하위 시스템이라 여기서 실패해도 홈은 떠야 한다 → 실패 시 블록만 숨김.
    try:
        briefs = {}
        for _wd, key, _label in LAB_SLOTS:
            d = take_column_brief(key)
            briefs[key] = (d.chosen or {}).get('title', '') if d else ''
        s = ColumnSeries.objects.filter(is_active=True).first()
        series = ({'title': s.title, 'slug': s.slug, 'published': s.published_count, 'planned': s.total_episodes}
                  if s else None)
        from office.models import Newsletter
        weekly = Newsletter.objects.filter(status=Newsletter.STATUS_PUBLISHED).values('slug', 'issue_no', 'title').first()
        lab = {'agents': len(MEETING_ORDER), 'briefs': briefs, 'series': series, 'weekly': weekly}
    except Exception:  # noqa: BLE001
        logging.getLogger(__name__).exception('home lab block unavailable')
        lab = None

    from ..game_visibility import visible      # 운영자(admin) 판은 세지 않는다
    games_played_total = (
        visible(NumberBaseballGame.objects.all()).count()
        + visible(Game2048.objects.all()).count()
        + visible(MinesweeperGame.objects.all()).count()
    )
    return {'lab': lab,
            'ball': _ball_numbers(),
            'games_played_total': games_played_total}


def _ball_numbers():
    """야구선수 키우기 전광판 숫자 — 시즌 진행, 정식 판 현역, 라이트·익스트림 커리어."""
    try:
        from ..models import LiteCareer, RookiePlayer
        from ..game_visibility import rookie_visible as visible
        from .. import rookie_league as RL
        return {'season': RL.season_state(),
                'players': visible(RookiePlayer.objects.filter(retired_at__isnull=True), 'user').count(),
                'careers': visible(LiteCareer.objects.filter(mode__in=('lite', 'extreme')), 'user').count()}
    except Exception:  # noqa: BLE001
        logging.getLogger(__name__).exception('home ball block unavailable')
        return None


def _next_column_slot(briefs):
    """지금 이후 가장 가까운 칼럼 발행 시각 + 그 분야의 예정 주제. 캐시와 별개로 요청마다 계산."""
    from datetime import datetime, time as dtime, timedelta
    now = timezone.localtime()
    for add in range(8):
        day = now.date() + timedelta(days=add)
        for wd, key, label in LAB_SLOTS:
            if day.weekday() != wd:
                continue
            at = datetime.combine(day, dtime(10), tzinfo=now.tzinfo)
            if at <= now:
                continue
            when = '오늘' if add == 0 else '내일' if add == 1 else WEEKDAYS[wd]
            return {'when': when, 'label': label, 'title': briefs.get(key, '')}
    return None


def _hidden_inquiry_q(user):
    """홈 목록에서 숨길 문의글 조건. 문의글은 관리자·작성자만 열람 가능하므로
    누를 수 없는 제목을 보여주지 않는다 (관리자: 전부 보임, 회원: 본인 글만, 비회원: 숨김)."""
    if user.is_staff or user.is_superuser:
        return None
    hidden = Q(category__name='문의')
    if user.is_authenticated:
        hidden &= ~Q(author=user)
    return hidden


def visible_questions(user):
    """목록에 노출할 글 (삭제·연재 회차 제외, 열람 불가 문의글 제외). 홈과 커뮤니티 공용."""
    qs = Question.objects.filter(is_deleted=False, series__isnull=True)
    hidden = _hidden_inquiry_q(user)
    return qs.exclude(hidden) if hidden is not None else qs


def readable_questions(user):
    """Questions whose answer/comment text may be shown to this reader."""
    qs = Question.objects.filter(is_deleted=False)
    if not user.is_authenticated:
        qs = qs.exclude(is_locked=True)
    if not (user.is_authenticated and (user.is_staff or user.is_superuser)):
        if user.is_authenticated:
            qs = qs.exclude(Q(category__name='문의') & ~Q(author=user))
        else:
            qs = qs.exclude(category__name='문의')
    return qs


def category_counts_for(visible, user):
    """(카테고리 목록, {이름: 개수}, 전체 개수). 개수는 노출 기준으로 세고,
    볼 수 있는 문의글이 없는 사용자에게는 문의 카테고리를 숨긴다."""
    counts = dict(visible.order_by().values_list('category__name').annotate(n=Count('id')))
    hide_inquiry = _hidden_inquiry_q(user) is not None
    categories = []
    for cat in Category.objects.order_by('name'):
        cat.question_count = counts.get(cat.name, 0)
        if cat.name == '문의' and hide_inquiry and not cat.question_count:
            continue
        categories.append(cat)
    return categories, {c.name: c.question_count for c in categories}, sum(counts.values())


def _pick_scores():
    from office.picks import pick_scores
    return pick_scores()


def index(request):
    """메인 질문 목록 페이지 - 검색, 카테고리 필터링, 페이징 기능"""
    ensure_default_categories()
    try:
        page = int(request.GET.get('page', '1'))
    except (ValueError, TypeError):
        page = 1
    
    kw = request.GET.get('kw', '').strip()  # 검색어
    # 기존 홈 검색 주소도 연재를 포함한 통합 검색으로 이어져요.
    if kw:
        from .explore_views import explore
        return explore(request)
    category_name = request.GET.get('category', '').strip()  # 카테고리
    sort = request.GET.get('sort', 'recent')
    if sort not in ('recent', 'recommend', 'popular'):
        sort = 'recent'

    # series__isnull=True: 연재 시리즈 회차는 게시글 목록에서 제외 (별도 [시리즈] 탭에서 노출)
    # 홈 카드(_flow_post)는 추천인·답변 수를 그리지 않는다 — 추천순 정렬에 필요한 추천 수만 센다.
    # (추천인 전체 prefetch·답변 JOIN 집계는 카드 12장에 쓰이지 않으면서 목록·페이지 개수 쿼리를 무겁게 했다)
    visible = visible_questions(request.user)

    question_list = visible.select_related('author', 'category')

    # 정렬 처리
    if sort == 'recommend':
        question_list = question_list.annotate(voter_count=Count('voter', distinct=True))\
            .order_by('-voter_count', '-create_date')
    elif sort == 'popular':
        question_list = question_list.order_by('-view_count', '-create_date')
    else:  # recent
        question_list = question_list.order_by('-create_date')
    
    # 검색 처리
    if kw:
        question_list = question_list.filter(
            Q(subject__icontains=kw) |  # 제목 검색
            Q(content__icontains=kw) |  # 내용 검색
            Q(answer__content__icontains=kw) |  # 답변 내용 검색
            Q(author__username__icontains=kw) |  # 질문 글쓴이 검색
            Q(answer__author__username__icontains=kw)  # 답변 글쓴이 검색
        ).distinct()
    
    # 카테고리 필터링
    if category_name:
        try:
            category = Category.objects.get(name=category_name)
            question_list = question_list.filter(category=category)
        except Category.DoesNotExist:
            pass  # 잘못된 카테고리는 무시
    
    # 페이징 처리 (3열/2열 그리드 어느 쪽에서도 마지막 줄이 혼자 남지 않도록 12 = 3과 2의 공배수)
    paginator = Paginator(question_list, 12)
    try:
        page_obj = paginator.get_page(page)
    except (EmptyPage, PageNotAnInteger):
        page_obj = paginator.get_page(1)
    
    # 홈의 첫 추천은 공개 칼럼으로 골라요. 운영자 픽을 우선하고 최신 글로 채워요.
    columns = readable_questions(request.user).filter(
        author__username=Question.BOT_USERNAME, is_locked=False,
    ).exclude(category__name='문의').select_related('author', 'category', 'series')
    start_posts = list(columns.filter(Q(series__isnull=True) | Q(episode_number=0))
                       .order_by('-operator_pick', '-operator_pick_at', '-create_date', '-pk')[:3])
    from datetime import timedelta
    recent_popular = list(columns.filter(create_date__gte=timezone.now() - timedelta(days=30))
                          .order_by('-view_count', '-create_date')[:5])

    live = cache.get_or_set('home:live:v4', _home_live_data, 300)

    # 페이지 링크가 검색어·카테고리·정렬을 잃지 않도록 미리 인코딩
    page_qs = urlencode({k: v for k, v in (
        ('kw', kw), ('category', category_name), ('sort', '' if sort == 'recent' else sort)
    ) if v})

    # 서비스 런칭일 기준 경과 일수 — 사이트 주인 포트폴리오와 같은 계산(community.site_stats)
    from community import site_stats
    launch_days = site_stats.launch_days()

    from ..rookie_modes import public_enabled
    context = {
        'question_list': page_obj,
        'extreme_public': public_enabled(),
        'page': page,
        'kw': kw,
        'category': category_name,
        'sort': sort,
        'start_posts': start_posts,
        'recent_popular': recent_popular,
        'picks': _pick_scores(),       # {question_id: 점수} — 편집 심사 85점 이상 칼럼에 '추천' 표시
        'lab': live['lab'],
        'next_slot': _next_column_slot(live['lab']['briefs']) if live['lab'] else None,
        'games_played_total': live['games_played_total'],
        'ball': live['ball'],
        'ball_crew': BALL_CREW,
        'page_qs': page_qs,
        'launch_days': launch_days,
    }
    template = 'community/mobile/question_list.html' if getattr(request, 'is_mobile', False) else 'community/question_list.html'
    # 방문 집계 미들웨어가 이번 방문을 포함한 통계를 렌더링 전에 채워요.
    return TemplateResponse(request, template, context)

def detail(request, question_id):
    # 질문 객체 조회 (삭제되지 않은 것만)
    question = get_object_or_404(
        Question.objects.filter(is_deleted=False)
                        .select_related('author__profile', 'category')
                        .prefetch_related('voter', 'comment_set__author__profile'),
        pk=question_id
    )

    # 잠금된 글은 로그인한 사용자만, 문의글은 작성자·관리자만 — 나머지에게는 안내 페이지(200 + noindex).
    # 예전엔 로그인 주소(?next=글마다 다름)로 302 했는데, 그 주소가 robots.txt 로 막혀 있어 GSC 에
    # '리디렉션 포함'·'robots.txt 차단'이 글마다 쌓였다(2026-10-15).
    if question.is_locked and not request.user.is_authenticated:
        return render(request, 'community/question_gate.html', {'question': question, 'gate': 'locked'})
    if question.category and question.category.name == '문의':
        if not (request.user.is_staff or request.user == question.author):
            return render(request, 'community/question_gate.html', {'question': question, 'gate': 'inquiry'})

    # 조회수 중복 방지 (5분)
    session_key = f'viewed_question_{question_id}'
    last_view = request.session.get(session_key, 0)
    now = int(time.time())
    if now - last_view > 300:
        Question.objects.filter(pk=question_id).update(view_count=F('view_count') + 1)
        request.session[session_key] = now

    # 야구선수 키우기 — 연구팀 칼럼을 읽으면 훈련 포인트(같은 칼럼은 하루에 한 번, 하루 3편)
    if request.user.is_authenticated and question.is_column:
        from ..rookie import safe_award
        got = safe_award(request.user, 'column', ref=str(question.id))
        if got:
            messages.info(request, f"⚾ 야구선수 훈련 포인트 +{got['tp']} TP — 칼럼 읽기 {got['count']}/{got['cap']}")
        # 테크창 삼국지 — 칼럼 읽기는 추가 군령 +1(하루 2편, samguk.BONUS)
        from ..samguk import safe_credit
        if safe_credit(request.user, 'column', ref=str(question.id)):
            messages.info(request, '⚔ 테크창 삼국지 군령 +1 — 칼럼 읽기')

    # 답변 정렬 방식
    sort = request.GET.get('sort', 'recent')

    # 답변 쿼리셋 최적화 — 표시명(display_name)이 author.profile 을 읽으므로 함께 가져온다(작성자마다 쿼리 1회 방지)
    answer_qs = question.answer_set.filter(is_deleted=False) \
                     .select_related('author__profile')  \
                     .prefetch_related('voter', 'comment_set__author__profile')

    # 정렬 (오래된 댓글이 위, 최신 댓글이 아래)
    if sort == 'recommend':
        answer_qs = answer_qs.annotate(num_voter=Count('voter', distinct=True)) \
                             .order_by('-num_voter', 'create_date')
    else:
        answer_qs = answer_qs.order_by('create_date')

    # 페이지네이션 제거 - 모든 댓글을 한 페이지에 표시
    answer_list = list(answer_qs)

    # 시리즈 연재 네비게이션 (연재 회차인 경우에만)
    series_nav = None
    if question.series_id and question.episode_number is not None:
        episodes = list(
            question.series.episodes.filter(is_deleted=False)
                          .order_by('episode_number')
                          .values('id', 'subject', 'episode_number')
        )
        idx = next((i for i, e in enumerate(episodes) if e['id'] == question.id), None)
        if idx is not None:
            series_nav = {
                'series': question.series,
                'episodes': episodes,
                'prev': episodes[idx - 1] if idx > 0 else None,
                'next': episodes[idx + 1] if idx < len(episodes) - 1 else None,
                'position': idx + 1,
                'total': len(episodes),
            }

    # 프리미엄 칼럼(최종 편집 심사 80점 이상) — 제목 옆 배지
    premium_score = _pick_scores().get(question.id)

    # 본문 아래 '함께 읽으면 좋은 칼럼' — 내부 링크(검색엔진 주제 묶음·크롤링 동선)
    from office.related import related_columns
    related = related_columns(question) if question.is_indexable else []

    context = {
        'question': question,
        'answer_list': answer_list,  # 템플릿에서 for answer in answer_list
        'answer_total': question.answer_set.count(),  # 템플릿 세 곳이 같은 값을 써서 한 번만 센다(삭제분 포함, 기존 표시와 동일)
        'sort': sort,
        'series_nav': series_nav,
        'premium_score': premium_score,
        'related': related,
    }
    from .explore_views import detail_return
    context['back_url'], context['back_label'] = detail_return(request, question)
    context['can_keep_reading'] = (question.is_column and not question.is_locked
                                   and question.category.name != '문의')
    template = 'community/mobile/question_detail.html' if getattr(request, 'is_mobile', False) else 'community/question_detail.html'
    return render(request, template, context)

def recent_answers(request):
    """최근 답변 목록 - 성능 최적화된 버전"""
    try:
        page = int(request.GET.get('page', '1'))
    except (ValueError, TypeError):
        page = 1
    
    # select_related로 쿼리 최적화
    answer_list = Answer.objects.filter(
        is_deleted=False, question__in=readable_questions(request.user)
    ).select_related('author__profile', 'question', 'question__category').order_by('-create_date')
    
    paginator = Paginator(answer_list, 10)
    try:
        page_obj = paginator.get_page(page)
    except (EmptyPage, PageNotAnInteger):
        page_obj = paginator.get_page(1)
        
    context = {'answer_list': page_obj, 'page': page}
    return render(request, 'community/recent_answers.html', context)

def recent_comments(request):
    """최근 댓글 목록 - 성능 최적화된 버전"""
    try:
        page = int(request.GET.get('page', '1'))
    except (ValueError, TypeError):
        page = 1
    
    # select_related로 쿼리 최적화
    readable = readable_questions(request.user)
    comment_list = Comment.objects.filter(
        Q(question__in=readable)
        | Q(answer__question__in=readable, answer__is_deleted=False)
    ).select_related(
        'author__profile', 'question', 'answer__question'
    ).order_by('-create_date')
    
    paginator = Paginator(comment_list, 10)
    try:
        page_obj = paginator.get_page(page)
    except (EmptyPage, PageNotAnInteger):
        page_obj = paginator.get_page(1)
        
    context = {'comment_list': page_obj, 'page': page}
    return render(request, 'community/recent_comments.html', context)


@login_required(login_url='common:login')
def download_file(request, question_id):
    """파일 다운로드 - 권한 검증 포함"""
    question = get_object_or_404(Question, pk=question_id, is_deleted=False)

    # 권한 검사: 잠긴 글은 회원만, 문의 게시판은 작성자/관리자만
    if question.is_locked and not request.user.is_authenticated:
        messages.error(request, '회원 전용 글입니다.')
        return redirect('community:index')

    if question.category and question.category.name == '문의':
        if not (request.user.is_staff or request.user == question.author):
            messages.error(request, '문의글은 작성자와 관리자만 확인할 수 있습니다.')
            return redirect('community:index')

    if not question.file:
        raise Http404("파일이 존재하지 않습니다.")

    MAX_DOWNLOAD_SIZE = 100 * 1024 * 1024  # 100MB
    if question.file.size > MAX_DOWNLOAD_SIZE:
        messages.error(request, '파일이 너무 큽니다.')
        return redirect('community:detail', question_id=question.id)

    # FileField를 직접 사용하여 파일 제공 (경로 조작 방지)
    try:
        response = FileResponse(question.file.open('rb'))
        response['Content-Type'] = mimetypes.guess_type(question.file.name)[0] or 'application/octet-stream'
        response['Content-Disposition'] = f'attachment; filename="{os.path.basename(question.file.name)}"'
        return response
    except FileNotFoundError:
        raise Http404("파일이 존재하지 않습니다.")


def _kdate(dt) -> str:
    """'10월 26일(월)' — 공개 예정일 표기."""
    if not dt:
        return ''
    dt = timezone.localtime(dt)
    return f"{dt.month}월 {dt.day}일({'월화수목금토일'[dt.weekday()]})"


def _series_toc(series):
    """시리즈 목차 행 — 발행된 회차와 기획서(series_catalog)의 예정 회차를 한 줄로 잇는다.

    반환 dict: rows(목차), count(발행 수), total(기획 회차 수), first·latest(발행 회차), next_at(다음 공개 예정),
    views(누적 조회). 기획서에 없는 시리즈는 발행된 회차만 보여 준다.
    """
    from ..series_catalog import OUTLINES, key_for_slug, next_publish_at

    episodes = list(series.published_episodes.only('id', 'subject', 'content', 'episode_number',
                                                   'create_date', 'view_count'))
    by_no = {e.episode_number: e for e in episodes}
    key = key_for_slug(series.slug)
    outline = OUTLINES.get(key, [])
    last = episodes[-1] if episodes else None
    planned = [o for o in outline if o['no'] not in by_no and (last is None or o['no'] > last.episode_number)]
    next_at = next_publish_at(key, last.create_date if last else None) if (planned and series.is_active) else None

    rows = []
    for e in episodes:
        rows.append({'no': e.episode_number, 'title': e.subject, 'id': e.id, 'state': 'published',
                     'date': e.create_date, 'views': e.view_count,
                     'minutes': max(1, round(len(e.content or '') / 500)),
                     'is_new': (timezone.now() - e.create_date).days < 14})
    for i, o in enumerate(planned):
        rows.append({'no': o['no'], 'title': o['title'], 'state': 'next' if i == 0 else 'planned',
                     'date': next_at if i == 0 else None, 'date_label': _kdate(next_at) if i == 0 else ''})
    return {'rows': rows, 'count': len(episodes), 'total': series.total_episodes or len(outline) or len(episodes),
            'first': episodes[0] if episodes else None, 'latest': last, 'next_at': next_at, 'next_label': _kdate(next_at),
            'views': sum(e.view_count for e in episodes)}


def series_index(request):
    """연재 시리즈 목록 — 연재마다 카드 한 장, 화살표로 넘기는 캐러셀(가장 최근에 시작한 연재가 첫 장)."""
    from ..models import ColumnSeries

    cards = [{'series': s, **_series_toc(s)}
             for s in ColumnSeries.objects.select_related('category').order_by('-create_date')]
    # 회차가 하나도 없는 시리즈는 목록에 내놓지 않는다(빈 표지). 가장 최근에 시작한(0편이 새로운) 연재가 맨 위
    cards = sorted([c for c in cards if c['count']], key=lambda c: c['first'].create_date, reverse=True)
    context = {
        'cards': cards,
        'stats': {'series': len(cards), 'episodes': sum(c['count'] for c in cards),
                  'views': sum(c['views'] for c in cards)},
    }
    return render(request, 'community/series_list.html', context)


def series_detail(request, slug):
    """특정 시리즈의 목차 — 발행 회차 + 예정 회차 + 다음 공개일."""
    from ..models import ColumnSeries
    from ..series_catalog import SCHEDULE, key_for_slug

    series = get_object_or_404(ColumnSeries.objects.select_related('category'), slug=slug)
    toc = _series_toc(series)
    context = {'series': series, 'has_schedule': key_for_slug(slug) in SCHEDULE, **toc}
    return render(request, 'community/series_detail.html', context)


def games_index(request):
    """게임 대시보드 - 모든 게임 목록"""
    from ..models import NumberBaseballGame, Game2048, GuestBook, MinesweeperGame, RookiePlayer
    from django.db.models import F
    from ..game_visibility import rookie_visible, visible
    from ..rookie_world import LEAGUES, is_pro
    PRO_LEAGUES = [c for c in LEAGUES if is_pro(c)]
    rookies = rookie_visible(RookiePlayer.objects.filter(retired_at__isnull=True), 'user')   # 야구는 운영자도 센다
    from ..models import LiteCareer
    lites = rookie_visible(LiteCareer.objects.filter(mode='lite'), 'user')
    bb, g2, ms = (visible(NumberBaseballGame.objects.all()), visible(Game2048.objects.all()),
                  visible(MinesweeperGame.objects.all()))      # 운영자(admin) 판은 세지 않는다

    # 테크창 삼국지 — 맨 위 묶음. 판 생성(몇 초)은 하지 않고 이미 있는 판만 조회한다
    from .. import samguk as SG
    from .. import samguk_data as SGD
    from ..models import SamgukDay, SamgukRun
    samguk = None
    from common.game_controls import campaign_live, enabled
    if campaign_live():
        samguk = {'campaign': True, 'world': enabled('SAMGUK_WORLD_ENABLED')}
    elif SG.allowed(request.user):
        today = SG.game_day()
        last = SamgukDay.objects.filter(status='closed', date__lt=today).select_related('winner__profile').order_by('-date').first()
        samguk = {
            'players': SamgukRun.objects.filter(day__date=today).count(),
            'generals': len(SGD.GENERALS),
            'winner': SG.display_name(last.winner) if last and last.winner else None,
        }

    # 야구선수 키우기 — 정식 판·라이트 판을 한 묶음으로
    # 같은 표를 조건만 바꿔 여러 번 세지 않고, 표마다 한 번의 집계로 나눠 센다.
    r = rookies.aggregate(players=Count('pk'), pros=Count('pk', filter=Q(league__in=PRO_LEAGUES)))
    lt = lites.aggregate(retired=Count('pk', filter=Q(retired_at__isnull=False)),
                         running=Count('pk', filter=Q(retired_at__isnull=True)))
    ball = {**r, **lt}
    tally = {key: qs.aggregate(total=Count('pk'), active=Count('pk', filter=Q(status='playing')))
             for key, qs in (('bb', bb), ('g2', g2), ('ms', ms))}

    # 퍼즐 게임
    games_info = [
        {
            'name': '숫자야구',
            'title': 'Number Baseball',
            'description': '숨겨진 4자리 숫자를 맞춰보세요. 스트라이크와 볼 힌트로 추리하는 게임!',
            'url': 'community:baseball_start',
            'icon': '⚾',
            'color': 'warning',
            'total_games': tally['bb']['total'],
            'active_games': tally['bb']['active'],
            'features': ['싱글 플레이', '논리 퍼즐', '추리 게임'],
        },
        {
            'name': '2048',
            'title': '2048 Puzzle',
            'description': '타일을 합쳐 2048을 만드세요! 중독성 강한 퍼즐 게임.',
            'url': 'community:game2048_start',
            'icon': '🎮',
            'color': 'info',
            'total_games': tally['g2']['total'],
            'active_games': tally['g2']['active'],
            'features': ['퍼즐', '싱글 플레이', '키보드 조작'],
        },
        {
            'name': '지뢰찾기',
            'title': 'Minesweeper',
            'description': '클래식 지뢰찾기 게임. 숫자 힌트를 보고 지뢰를 피하세요!',
            'url': 'community:minesweeper_start',
            'icon': '💣',
            'color': 'danger',
            'total_games': tally['ms']['total'],
            'active_games': tally['ms']['active'],
            'features': ['논리 퍼즐', '싱글 플레이', '3가지 난이도'],
        },
    ]

    # 최근 활동 통계
    recent_stats = {
        'total_games_played': sum(t['total'] for t in tally.values()),
        'active_players': request.user.is_authenticated,
    }

    context = {
        'ball': ball,
        'samguk': samguk,
        'games_info': games_info,
        'recent_stats': recent_stats,
    }
    from .. import rookie_modes as Modes
    context['extreme_public'] = Modes.public_enabled()

    template = 'community/mobile/games_index.html' if getattr(request, 'is_mobile', False) else 'community/games_index.html'
    return render(request, template, context)
