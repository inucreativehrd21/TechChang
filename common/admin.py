from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect
from django.urls import reverse

from .admin_security import admin_otp_session_valid
from .audit import record
from .login_throttle import client_ip
from .models import AccessRecord, User
from .models import Profile, Emoticon, UserEmoticon, DailyCheckIn, PointHistory, EmailVerification, KakaoUser, SocialIdentity, BlockedIP, LogFinding


@admin.register(AccessRecord)
class AccessRecordAdmin(admin.ModelAdmin):
    list_display = ['at', 'action', 'actor_name', 'target_label']
    list_filter = ['action']
    search_fields = ['actor_name', 'target_label']
    readonly_fields = ['at', 'actor', 'actor_name', 'ip', 'action', 'target_user', 'target_label', 'path', 'detail']
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LogFinding)
class LogFindingAdmin(admin.ModelAdmin):
    list_display = ['title', 'severity', 'status', 'created_at', 'decided_by', 'pr_url']
    list_filter = ['status', 'severity', 'created_at']
    search_fields = ['title', 'cause', 'action']
    ordering = ['-created_at']
    readonly_fields = ['fingerprint', 'created_at']


class MemberReadAuditMixin:
    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        if request.method == 'GET' and response.status_code == 200:
            changelist = response.context_data['cl']
            record(request, self.list_action, has_query=bool(changelist.query), result_count=changelist.result_count)
        return response

    def change_view(self, request, object_id, form_url='', extra_context=None):
        response = super().change_view(request, object_id, form_url, extra_context)
        if request.method == 'GET' and response.status_code == 200:
            obj = response.context_data['original']
            record(request, self.view_action, target=obj.user if isinstance(obj, Profile) else obj)
        return response


admin.site.unregister(User)


@admin.register(User)
class AuditedUserAdmin(MemberReadAuditMixin, UserAdmin):
    list_action = AccessRecord.Action.USER_LIST
    view_action = AccessRecord.Action.USER_VIEW

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        fields = [field for field in ('is_active', 'is_staff', 'is_superuser') if field in form.changed_data]
        if change and fields:
            action = AccessRecord.Action.ACTIVE_CHANGE if fields == ['is_active'] else AccessRecord.Action.PRIVILEGE_CHANGE
            record(request, action, target=obj, permissions={
                field: {'before': bool(form.initial.get(field)), 'after': getattr(obj, field)}
                for field in fields
            })


@admin.register(Profile)
class ProfileAdmin(MemberReadAuditMixin, admin.ModelAdmin):
    list_action = AccessRecord.Action.PROFILE_LIST
    view_action = AccessRecord.Action.PROFILE_VIEW
    list_display = ['user', 'nickname', 'rank', 'points', 'selected_emoticon', 'created_at']
    list_filter = ['rank', 'created_at']
    search_fields = ['user__username', 'nickname']
    ordering = ['-points']

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and 'rank' in form.changed_data:
            record(request, AccessRecord.Action.RANK_CHANGE,
                   target=obj.user, before=form.initial.get('rank'), after=obj.rank)


@admin.register(Emoticon)
class EmoticonAdmin(admin.ModelAdmin):
    list_display = ['name', 'price', 'is_available', 'created_at', 'image_preview']
    list_filter = ['is_available', 'created_at']
    search_fields = ['name']
    ordering = ['price']

    def image_preview(self, obj):
        if obj.image:
            return f'<img src="{obj.image.url}" width="50" height="50" />'
        return '-'
    image_preview.short_description = '미리보기'
    image_preview.allow_tags = True


@admin.register(UserEmoticon)
class UserEmoticonAdmin(admin.ModelAdmin):
    list_display = ['user', 'emoticon', 'purchased_at']
    list_filter = ['purchased_at']
    search_fields = ['user__username', 'emoticon__name']
    ordering = ['-purchased_at']


@admin.register(DailyCheckIn)
class DailyCheckInAdmin(admin.ModelAdmin):
    list_display = ['user', 'check_in_date', 'points_earned', 'created_at']
    list_filter = ['check_in_date']
    search_fields = ['user__username']
    ordering = ['-check_in_date']
    date_hierarchy = 'check_in_date'


@admin.register(PointHistory)
class PointHistoryAdmin(admin.ModelAdmin):
    list_display = ['user', 'amount', 'reason', 'description', 'created_at']
    list_filter = ['reason', 'created_at']
    search_fields = ['user__username', 'description']
    ordering = ['-created_at']
    date_hierarchy = 'created_at'


@admin.register(EmailVerification)
class EmailVerificationAdmin(admin.ModelAdmin):
    list_display = ['email', 'code', 'is_verified', 'attempts', 'created_at']
    list_filter = ['is_verified', 'created_at']
    search_fields = ['email']
    ordering = ['-created_at']


@admin.register(KakaoUser)
class KakaoUserAdmin(admin.ModelAdmin):
    list_display = ['kakao_id', 'nickname', 'email', 'last_login', 'created_at']
    list_filter = ['created_at', 'last_login']
    search_fields = ['nickname', 'email', 'kakao_id']
    ordering = ['-created_at']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SocialIdentity)
class SocialIdentityAdmin(admin.ModelAdmin):
    list_display = ['user', 'provider', 'created_at']
    list_filter = ['provider']
    search_fields = ['user__username']
    list_select_related = ['user']
    readonly_fields = ['user', 'provider', 'subject', 'created_at']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BlockedIP)
class BlockedIPAdmin(admin.ModelAdmin):
    list_display = ['ip_address', 'reason', 'blocked_by', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['ip_address', 'reason']
    ordering = ['-created_at']


# Django 관리자 사이트도 자체 관리 화면과 같은 경계예요(2026-12-10 점검 run-2):
# staff 권한에 더해 IP 에 묶인 관리자 2차 인증을 요구하고, 로그인은 실패 잠금이 있는 사이트 로그인으로만 받아요.
_staff_has_permission = admin.site.has_permission


def _admin_site_has_permission(request):
    return _staff_has_permission(request) and admin_otp_session_valid(request.session, client_ip(request))


def _admin_site_login(request, extra_context=None):
    next_url = request.GET.get('next') or reverse('admin:index')
    if request.user.is_authenticated and request.user.is_staff:
        request.session['admin_otp_next'] = next_url   # admin_otp 가 같은 호스트인지 다시 확인해요
        return redirect('common:admin_otp')
    return redirect_to_login(next_url, reverse('common:login'))


admin.site.has_permission = _admin_site_has_permission
admin.site.login = _admin_site_login
