
from django.urls import path
from django.contrib.auth import views as auth_views
from . import legal_views, social_views, views
from .login_views import AccountLoginView
from . import access_views, admin_totp, feedback, game_admin_views, member_totp_views, visitor_tracking

app_name = 'common'

urlpatterns = [
    path('login/', AccountLoginView.as_view(), name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('signup/', views.signup_with_email_verification, name='signup'),
    path('consent/', legal_views.consent, name='consent'),   # 소셜 로그인 회원 약관 동의
    path('email/send/', views.send_verification_email, name='send_verification_email'),
    path('email/verify/', views.verify_email_code, name='verify_email_code'),
    path('email/profile/send/', views.send_profile_verification_email, name='send_profile_verification_email'),
    path('verify-email-change/', views.verify_email_change, name='verify_email_change'),
    path('email/required/', views.force_email_verification, name='force_email_verification'),
    path('theme/', views.save_theme, name='save_theme'),
    path('visit/visible/', visitor_tracking.visit_visible, name='visit_visible'),
    path('profile/edit/', views.profile_edit, name='profile_edit'),
    path('profile/totp/', member_totp_views.setup, name='member_totp_setup'),
    path('profile/totp/reauth/<str:provider>/', social_views.member_reauth, name='member_totp_reauth'),
    path('login/totp/', member_totp_views.challenge, name='member_totp_challenge'),
    path('login/totp/email/', member_totp_views.send_recovery, name='member_totp_send_recovery'),
    path('login/totp/recover/', member_totp_views.recover, name='member_totp_recover'),
    path('password/reset/', views.password_reset, name='password_reset'),
    path('password/reset/<uidb64>/<token>/', views.PasswordResetConfirm.as_view(), name='password_reset_confirm'),
    path('password/change/', views.PasswordChange.as_view(template_name='common/password_change.html', success_url='/common/password/change/done/'), name='password_change'),
    path('password/change/done/', auth_views.PasswordChangeDoneView.as_view(template_name='common/password_change_done.html'), name='password_change_done'),
    path('account/delete/', views.account_delete, name='account_delete'),

    # 카카오 로그인
    path('kakao/login/', social_views.start, {'provider': 'kakao'}, name='kakao_login'),
    path('kakao/callback/', social_views.callback, {'provider': 'kakao'}, name='kakao_callback'),
    path('kakao/logout/', views.logout_view, name='kakao_logout'),
    path('google/login/', social_views.start, {'provider': 'google'}, name='google_login'),
    path('google/callback/', social_views.callback, {'provider': 'google'}, name='google_callback'),
    path('connections/', social_views.connections, name='connections'),
    path('connections/<str:provider>/connect/', social_views.connect, name='social_connect'),
    path('connections/<str:provider>/disconnect/', social_views.disconnect, name='social_disconnect'),

    # 관리자 기능
    path('admin/otp/', views.admin_otp, name='admin_otp'),
    path('admin/otp/keepalive/', views.admin_otp_keepalive, name='admin_otp_keepalive'),
    path('admin/totp/', admin_totp.admin_totp_setup, name='admin_totp_setup'),
    path('admin/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin/games/', game_admin_views.game_admin, name='admin_games'),
    path('admin/games/preview/', game_admin_views.game_preview, name='admin_game_preview'),
    path('admin/monitor/', views.server_monitor, name='server_monitor'),
    path('admin/monitor/send-email/', views.send_monitor_email, name='send_monitor_email'),
    path('admin/monitor/finding/<int:finding_id>/approve/', views.finding_approve, name='finding_approve'),
    path('admin/monitor/finding/<int:finding_id>/reject/', views.finding_reject, name='finding_reject'),
    path('admin/monitor/logs/', views.server_logs, name='server_logs'),
    path('admin/monitor/live-logs/', views.server_live_logs, name='server_live_logs'),
    path('admin/portfolios/', views.admin_portfolio_approval, name='admin_portfolio_approval'),
    path('admin/portfolios/<str:kind>/<int:obj_id>/approve/', views.admin_portfolio_approve, name='admin_portfolio_approve'),
    path('admin/portfolios/<str:kind>/<int:obj_id>/reject/', views.admin_portfolio_reject, name='admin_portfolio_reject'),
    path('admin/users/', views.admin_user_list, name='admin_user_list'),
    path('admin/access-records/', access_views.access_records, name='admin_access_records'),
    path('admin/access-records/reviewed/', access_views.mark_records_reviewed, name='admin_mark_records_reviewed'),
    path('admin/feedback/', feedback.admin_feedback, name='admin_feedback'),
    path('admin/feedback/read/', feedback.admin_feedback_read, name='admin_feedback_read'),
    path('feedback/', feedback.submit, name='feedback_submit'),
    path('admin/user/<int:user_id>/', views.admin_user_detail, name='admin_user_detail'),
    path('admin/user/<int:user_id>/change-rank/', views.admin_change_rank, name='admin_change_rank'),
    path('admin/user/<int:user_id>/toggle-active/', views.admin_toggle_active, name='admin_toggle_active'),
    path('admin/ip/block/', views.admin_block_ip, name='admin_block_ip'),
    path('admin/ip/unblock/<int:ip_id>/', views.admin_unblock_ip, name='admin_unblock_ip'),
    path('admin/ip/list/', views.admin_blocked_ip_list, name='admin_blocked_ip_list'),

    # 버전 전환 (PC/모바일)
    path('toggle-version/', views.toggle_version, name='toggle_version'),
    path('reset-version/', views.reset_version, name='reset_version'),

    # 포인트 및 이모티콘 시스템
    path('checkin/', views.daily_checkin, name='daily_checkin'),
    path('emoticon/shop/', views.emoticon_shop, name='emoticon_shop'),
    path('emoticon/purchase/<int:emoticon_id>/', views.purchase_emoticon, name='purchase_emoticon'),
    path('emoticon/select/<int:emoticon_id>/', views.select_emoticon, name='select_emoticon'),
    path('points/history/', views.point_history, name='point_history'),
    path('points/ranking/', views.point_ranking, name='point_ranking'),
]
