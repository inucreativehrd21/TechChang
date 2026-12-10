from functools import partial

from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in, user_login_failed

from .member_auth import stamp_primary_login
from .audit import record
from .models import AccessRecord, BlockedIP, Profile
from .request_throttle import sync_manual_block

User = get_user_model()

@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)


@receiver(user_logged_in)
def record_login(sender, request, user, **kwargs):
    stamp_primary_login(request, user)
    if getattr(request, 'session', None) is not None:
        from .feedback import SESSION_KEY
        request.session[SESSION_KEY] = True   # 다음 일반 화면에서 이용 의견 창을 한 번 띄워요
    action = AccessRecord.Action.ADMIN_LOGIN if user.is_staff or user.is_superuser else AccessRecord.Action.MEMBER_LOGIN
    record(request, action, actor=user)


@receiver(user_login_failed)
def record_login_failure(sender, credentials, request, **kwargs):
    username = credentials.get(User.USERNAME_FIELD)
    name = username if isinstance(username, str) else ''
    record(request, AccessRecord.Action.LOGIN_FAILURE, actor_name=name)


@receiver(post_save, sender=BlockedIP)
@receiver(post_delete, sender=BlockedIP)
def update_manual_ip_block(sender, instance, signal, using, raw=False, **kwargs):
    if not raw:
        active = signal is post_save and instance.is_active
        transaction.on_commit(partial(sync_manual_block, instance.ip_address, active), using=using)
