"""정상 HTML 방문을 한국 시간 기준 세션당 하루 한 번 집계해요."""
import re
from datetime import timedelta
from ipaddress import ip_address
from urllib.parse import unquote, urlsplit
from uuid import uuid4

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, F, Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from common.login_throttle import client_ip
from common.models import VisitObservation
from community.models import DailyVisitor


OBSERVATION_DAYS = 7
MAP_MIN_SESSIONS = 30
MAP_MIN_ADDRESSES = 20
MAP_MIN_FILTERS = 20
CLEAR_MAP_SIGNALS = dict(map_agent=None, map_address=None, map_filters=None)


def _daily_digest(day, kind, value):
    return salted_hmac(f'visitor-tracking:{day}:{kind}', value, algorithm='sha256').hexdigest()[:32]


def _map_signals(request, day):
    filters = getattr(request, 'visitor_map_filters', None)
    if not filters or request.headers.get('Referer'):
        return {}
    try:
        address = ip_address(client_ip(request))
    except ValueError:
        return {}
    if address.is_unspecified:
        return {}
    address = getattr(address, 'ipv4_mapped', None) or address
    return {
        'map_agent': _daily_digest(day, 'agent', request.headers['User-Agent'].strip()),
        'map_address': _daily_digest(day, 'address', str(address)),
        'map_filters': _daily_digest(day, 'filters', repr(filters)),
    }


def _clear_map_candidate(request, session_key, visit):
    VisitObservation.objects.filter(pk=visit['id'], map_agent__isnull=False).update(**CLEAR_MAP_SIGNALS)
    request.session[session_key] = {**visit, 'map_candidate': False}


@require_POST
@csrf_protect
def visit_visible(request):
    """현재 브라우저 세션의 방문에만 페이지가 표시된 사실을 기록해요."""
    day = timezone.localdate()
    if request.headers.get('X-Visit-Day') == day.isoformat():
        session_key = f'visited_{day}'
        visit = request.session.get(session_key)
        if isinstance(visit, dict) and not visit['visible']:
            VisitObservation.objects.filter(pk=visit['id'], date=day, visible=False).update(
                visible=True, **CLEAR_MAP_SIGNALS,
            )
            request.session[session_key] = {**visit, 'visible': True, 'map_candidate': False}
    return HttpResponse(status=204)


def recent_visit_counts(today):
    """최근 일별 방문 합계와 관측 신호를 같은 단위의 세션 수로 돌려줘요."""
    first_day = today - timedelta(days=OBSERVATION_DAYS - 1)
    days = {first_day + timedelta(days=i): dict(observed=0, visible=0, suspected=0)
            for i in range(OBSERVATION_DAYS)}
    groups = (VisitObservation.objects.filter(date__range=(first_day, today))
              .values('date', 'map_agent')
              .annotate(sessions=Count('pk'), visible_count=Count('pk', filter=Q(visible=True)),
                        addresses=Count('map_address', distinct=True),
                        filters=Count('map_filters', distinct=True)))
    for group in groups:
        day = days[group['date']]
        day['observed'] += group['sessions']
        day['visible'] += group['visible_count']
        if (group['map_agent'] and group['sessions'] >= MAP_MIN_SESSIONS
                and group['addresses'] >= MAP_MIN_ADDRESSES and group['filters'] >= MAP_MIN_FILTERS):
            day['suspected'] += group['sessions'] - group['visible_count']

    totals = dict(DailyVisitor.objects.filter(date__range=(first_day, today)).values_list('date', 'visitor_count'))
    return [dict(date=day.strftime('%m/%d'), count=totals.get(day, 0),
                 unclassified=max(0, totals.get(day, 0) - counts['visible'] - counts['suspected']), **counts)
            for day, counts in days.items()]


class VisitorTrackingMiddleware:
    # 검색엔진의 크롤링 허용 여부와 방문자 통계 포함 여부는 별개예요.
    AUTOMATED_AGENT = re.compile(
        r'bot|crawler|spider|scraper|slurp|yeti|facebookexternalhit|'
        r'curl|wget|python|httpx|headless|uptime|monitor|healthcheck|'
        r'Go-http-client|Apache-HttpClient|aiohttp|node-fetch|axios|libwww|okhttp|'
        r'zgrab|masscan|nmap|nikto|sqlmap|gobuster|dirbuster|nuclei|WebSiphon|'
        r'meta-(?:externalagent|externalfetcher|webindexer)|'
        r'ChatGPT-User|Claude-User|ExaUser|GoogleOther|Google-InspectionTool|'
        r'TechChang(?:ReleaseCheck|[ -](?:release|verification|approval))|'
        r'Chrome Privacy Preserving Prefetch Proxy', re.I,
    )

    def __init__(self, get_response):
        self.get_response = get_response
        self.excluded_prefixes = tuple(dict.fromkeys((
            '/static/', '/media/', '/api/', '/admin/', '/common/admin/', '/lab/admin/',
            '/' + getattr(settings, 'ADMIN_URL', 'secret-control-panel/').strip('/') + '/',
            urlsplit(settings.STATIC_URL).path or '/static/',
            urlsplit(settings.MEDIA_URL).path or '/media/',
        )))
        self.scanner_patterns = [re.compile(pattern, re.I) for pattern in
                                 getattr(settings, 'SCANNER_PATH_PATTERNS', ())]

    def __call__(self, request):
        response = self.get_response(request)
        self.record_visit(request, response)
        return response

    def process_view(self, request, view_func, view_args, view_kwargs):
        if self.is_document_request(request):
            day = timezone.localdate()
            request.visitor_tracking_day = day
            visit = request.session.get(f'visited_{day}')
            if not visit or (isinstance(visit, dict) and not visit['visible']):
                request.visitor_signal_day = day.isoformat()

    def process_template_response(self, request, response):
        # 홈에는 이번 방문을 포함한 숫자를 표시하되, DB 기록은 렌더링 성공 후에 해요.
        # 템플릿 오류로 500 응답이 된 방문은 집계하지 않아요.
        match = request.resolver_match
        if match and match.view_name == 'community:index':
            from community import site_stats
            today = getattr(request, 'visitor_tracking_day', None) or timezone.localdate()
            new_visit = int(self.is_page_visit(request, response)
                            and not request.session.get(f'visited_{today}'))
            row = DailyVisitor.objects.filter(date=today).first()
            response.context_data.update(
                visitors_today=(row.visitor_count if row else 0) + new_visit,
                visitors_total=f'{site_stats.visitors_total() + new_visit:,}',
            )
        return response

    def record_visit(self, request, response):
        if not self.is_page_visit(request, response):
            return
        today = getattr(request, 'visitor_tracking_day', None) or timezone.localdate()
        session_key = f'visited_{today}'  # 이전 홈 집계와 호환해 당일 중복을 피해요.
        visit = request.session.get(session_key)
        if visit:
            if (isinstance(visit, dict) and visit['map_candidate']
                    and (not getattr(request, 'visitor_map_filters', None) or request.headers.get('Referer'))):
                _clear_map_candidate(request, session_key, visit)
            return

        browser_session = getattr(request.session, 'session_key', None)
        visit_id = _daily_digest(today, 'session', browser_session) if browser_session else uuid4().hex
        signals = _map_signals(request, today)
        with transaction.atomic():
            observation, created = VisitObservation.objects.get_or_create(
                pk=visit_id, defaults={'date': today, **signals},
            )
            if created:
                row, first_visit = DailyVisitor.objects.get_or_create(date=today, defaults={'visitor_count': 1})
                if not first_visit:
                    DailyVisitor.objects.filter(pk=row.pk).update(visitor_count=F('visitor_count') + 1)
        visit = {'id': visit_id, 'visible': observation.visible, 'map_candidate': bool(observation.map_agent)}
        if visit['map_candidate'] and not signals:
            _clear_map_candidate(request, session_key, visit)
        else:
            request.session[session_key] = visit
        # 날짜별 플래그가 세션에 계속 쌓이지 않게 해요.
        for key in list(request.session.keys()):
            if key.startswith('visited_') and key != session_key:
                del request.session[key]
        if created:
            from community.site_stats import CACHE_KEY
            cache.delete(CACHE_KEY)

    def is_page_visit(self, request, response):
        if response.status_code != 200:
            return False
        if response.get('Content-Type', '').split(';')[0].strip().lower() != 'text/html':
            return False
        return not response.get('Content-Disposition') and self.is_document_request(request)

    def is_document_request(self, request):
        if request.method != 'GET' or request.path_info.startswith(self.excluded_prefixes):
            return False
        match = getattr(request, 'resolver_match', None)
        if match and (match.app_name == 'admin' or match.url_name == 'portfolio_collection_raw'):
            return False
        agent = request.headers.get('User-Agent', '').strip()
        if not agent or agent == '-' or self.AUTOMATED_AGENT.search(agent):
            return False
        # 브라우저 UA만 복사한 HTTP 수집기를 방문으로 세지 않아요.
        # Safari·인앱 브라우저처럼 Fetch Metadata가 없는 정상 탐색은 HTML Accept로 허용해요.
        if not self.accepts_html(request.headers.get('Accept', '')):
            return False
        if request.headers.get('Sec-Fetch-Mode', 'navigate') != 'navigate':
            return False
        path = unquote(request.path_info)
        if any(pattern.search(path) for pattern in self.scanner_patterns):
            return False
        if request.headers.get('X-Requested-With', '').lower() == 'xmlhttprequest':
            return False
        # fetch로 받는 HTML 조각·iframe·미리 읽기는 실제 페이지 방문이 아니에요.
        if request.headers.get('Sec-Fetch-Dest', 'document') != 'document':
            return False
        if 'prefetch' in (request.headers.get('Purpose', '') + request.headers.get('Sec-Purpose', '')).lower():
            return False
        return True

    @staticmethod
    def accepts_html(accept):
        """와일드카드만 보내는 수집기 대신 HTML을 명시한 탐색을 집계해요."""
        for value in accept.lower().split(','):
            media, *params = (part.strip() for part in value.split(';'))
            if media not in ('text/html', 'application/xhtml+xml'):
                continue
            try:
                quality = next((float(p[2:]) for p in params if p.startswith('q=')), 1)
            except ValueError:
                continue
            if 0 < quality <= 1:
                return True
        return False
