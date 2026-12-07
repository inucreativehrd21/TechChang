from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in, user_login_failed

from .audit import record
from .models import AccessRecord, Profile

User = get_user_model()

@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)


@receiver(user_logged_in)
def record_login(sender, request, user, **kwargs):
    action = AccessRecord.Action.ADMIN_LOGIN if user.is_staff or user.is_superuser else AccessRecord.Action.MEMBER_LOGIN
    record(request, action, actor=user)


@receiver(user_login_failed)
def record_login_failure(sender, credentials, request, **kwargs):
    username = credentials.get(User.USERNAME_FIELD)
    name = username if isinstance(username, str) else ''
    record(request, AccessRecord.Action.LOGIN_FAILURE, actor_name=name)
