"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import re_path, include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from office import views as office_views
from django.contrib import admin
from django.urls import include, path, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView
from django.contrib.sitemaps.views import index as sitemap_index, sitemap
from community.views import base_views
from community.feeds import ColumnFeed, NoticeFeed
from community.media_auth import media_authorization
from common import legal_views
from common.csp import csp_report
from common.health import healthz
from community.sitemaps import (StaticViewSitemap, ColumnSitemap, PostSitemap, SeriesSitemap,
                                PortfolioCollectionSitemap, NewsletterSitemap)

sitemaps = {
    'static': StaticViewSitemap,
    'columns': ColumnSitemap,
    'series': SeriesSitemap,
    'posts': PostSitemap,
    'portfolios': PortfolioCollectionSitemap,
    'newsletter': NewsletterSitemap,
}

urlpatterns = [
    # Nginx 내부 auth_request만 이 URL에 접근할 수 있게 운영 설정에서 차단한다.
    path('media/_authorize/', media_authorization, name='media_authorization'),
    # 보안: Admin URL을 추측하기 어려운 경로로 변경
    # 환경변수 DJANGO_ADMIN_URL로 커스터마이징 가능 (기본: secret-control-panel/)
    path(
        settings.ADMIN_URL if hasattr(settings, 'ADMIN_URL') else 'secret-control-panel/',
        admin.site.urls
    ),

    # 기존 pybo URL 리다이렉트 (하위 호환성)
    path('pybo/', RedirectView.as_view(url='/', permanent=True)),
    path('pybo/<path:remaining_path>/', RedirectView.as_view(url='/%(remaining_path)s/', permanent=True)),

    # CSP 위반 보고 수신 (prod.py CSP_REPORT_PATH 와 같은 경로)
    path('csp-report/', csp_report, name='csp_report'),
    path('healthz', healthz, name='healthz'),

    path('', include('community.urls')),  # 커뮤니티 메인 (루트 경로)
    path('common/', include('common.urls')),
    path('lab/', include('office.urls')),  # 연구팀 가상 연구실 (office 앱)
    path('newsletter/', office_views.newsletter_list, name='newsletter_list'),            # 연구실 위클리
    path('newsletter/<slug:slug>/', office_views.newsletter_detail, name='newsletter_detail'),
    # django-allauth 화면(/accounts/login·signup·password/reset)은 열지 않아요. 사이트 가입·로그인·재설정은
    # common 앱(약관 동의 기록·8자리 인증 코드·관리자 OTP)이 맡고, 소셜 로그인도 common.social_views 예요.
    # 2026-11-24 점검: 운영에서 allauth 가입 화면이 열려 약관 동의 없이 계정을 만드는 두 번째 통로였어요(사용 기록 0건).
    # sitemap.xml = 묶음 색인(index). GSC 에서 칼럼·시리즈·회원 글 등 묶음별 색인 비율을 따로 본다.
    path('sitemap.xml', sitemap_index, {'sitemaps': sitemaps, 'sitemap_url_name': 'sitemap_section'},
         name='sitemap_index'),
    path('sitemap-<section>.xml', sitemap, {'sitemaps': sitemaps}, name='sitemap_section'),
    # 사람이 보는 사이트맵. sitemap.xml 에 XSL 을 붙이는 방법도 있지만 Chrome 이 XSLT 를
    # 제거 중이라 경고 배너가 뜨고 곧 깨진다. 별도 HTML 페이지가 내부링크에도 이득이다.
    path('sitemap/', base_views.sitemap_page, name='sitemap_page'),
    path('robots.txt', base_views.robots_txt, name='robots_txt'),
    path('.well-known/security.txt', base_views.security_txt, name='security_txt'),
    path('rss.xml', ColumnFeed(), name='rss'),
    path('rss-notice.xml', NoticeFeed(), name='rss_notice'),   # 공지사항 RSS(업데이트 안내)
    # 이용약관·개인정보 처리방침 (최신 공고본 + 지난 버전 열람)
    path('terms/', legal_views.legal_page, {'kind': 'terms'}, name='terms'),
    path('terms/<str:version>/', legal_views.legal_page, {'kind': 'terms'}, name='terms_version'),
    path('privacy/', legal_views.legal_page, {'kind': 'privacy'}, name='privacy'),
    path('privacy/<str:version>/', legal_views.legal_page, {'kind': 'privacy'}, name='privacy_version'),   # 연구팀 칼럼 RSS (네이버 서치어드바이저 제출용)
    re_path(r'^(?P<key>[0-9a-f]{32})\.txt$', base_views.indexnow_key, name='indexnow_key'),
]

# 개발 환경에서 미디어 파일 서빙
if settings.DEBUG:
    # 개발 환경에서만 미디어 파일을 Django로 서빙
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

