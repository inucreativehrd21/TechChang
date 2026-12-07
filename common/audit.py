import logging
from ipaddress import ip_address

from django.db import DatabaseError, transaction

from .login_throttle import client_ip
from .models import AccessRecord, User

logger = logging.getLogger(__name__)


def record(request, action, *, target=None, actor=None, actor_name=None, **detail):
    """요청을 기록해요. detail에는 호출부가 고른 비민감 값만 전달해요."""
    user = actor or getattr(request, 'user', None)
    actor = user if actor_name is None and getattr(user, 'is_authenticated', False) else None
    name = actor.get_username() if actor else str(actor_name or '').strip()
    target_user = target if isinstance(target, User) else None
    try:
        ip = ip_address(client_ip(request)).compressed if request is not None else None
    except ValueError:
        ip = None

    try:
        # 기록 저장에 실패해도 바깥 요청의 트랜잭션을 계속 사용할 수 있어요.
        with transaction.atomic():
            if isinstance(target, int):
                target_user = User.objects.filter(pk=target).only('username').first()
            target_label = target_user.get_username() if target_user else str(target or '')
            return AccessRecord.objects.create(
                actor=actor,
                actor_name=name[:150],
                ip=ip,
                action=action,
                target_user=target_user,
                target_label=target_label[:255],
                path=getattr(request, 'path', '')[:2048],
                detail=detail,
            )
    except (DatabaseError, TypeError, ValueError):
        logger.error('접근 기록을 저장하지 못했어요.')
        return None
