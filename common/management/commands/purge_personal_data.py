"""보유 기간이 지난 개인정보 파기 — 개인정보 처리방침 제3·4조를 실제로 지키는 정기 작업.

    python manage.py purge_personal_data                 # 기한이 지난 이메일 인증·접근 기록 삭제 (cron 매일)
    python manage.py purge_personal_data --withdrawn     # + 예전 방식으로 탈퇴한 계정의 남은 개인정보 파기
    python manage.py purge_personal_data --dry-run       # 대상 수만 보여 준다

--withdrawn 대상: 2026-10-09 이전 탈퇴 처리로 'deleted_<id>_<원래 아이디>' 형태가 된 비활성 계정.
이메일·아이디 원문이 그대로 남아 있어 common.services.account.withdraw 로 다시 파기한다.
"""
from datetime import timedelta

from django.contrib.auth.models import User
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

VERIFICATION_TTL = timedelta(days=1)


class Command(BaseCommand):
    help = '보유 기간이 지난 이메일 인증 기록, 접근 기록, 예전 탈퇴 계정의 개인정보를 파기해요.'

    def add_arguments(self, parser):
        parser.add_argument('--withdrawn', action='store_true', help='예전 방식 탈퇴 계정의 남은 개인정보도 파기')
        parser.add_argument('--dry-run', action='store_true', help='삭제하지 않고 대상 수만 출력')

    def handle(self, *args, **opts):
        from common.models import AccessRecord, EmailVerification, MemberLoginChallenge, MemberTOTPDevice
        from common.services.account import withdraw

        dry = opts['dry_run']
        now = timezone.now()
        old = EmailVerification.objects.filter(created_at__lt=now - VERIFICATION_TTL)
        n = old.count()
        if not dry:
            old.delete()
        self.stdout.write(f'이메일 인증 기록 {n}건 {"삭제 대상" if dry else "삭제"}')

        privilege_actions = Q(action__in=(
            AccessRecord.Action.RANK_CHANGE,
            AccessRecord.Action.ACTIVE_CHANGE,
            AccessRecord.Action.PRIVILEGE_CHANGE,
        ))
        general_cutoff = now - timedelta(days=settings.ACCESS_RECORD_RETENTION_DAYS)
        privilege_cutoff = now - timedelta(days=settings.ACCESS_PRIVILEGE_RETENTION_DAYS)
        expired_records = AccessRecord.objects.filter(
            (Q(at__lt=general_cutoff) & ~privilege_actions) |
            (Q(at__lt=privilege_cutoff) & privilege_actions)
        )
        expired_count = expired_records.count() if dry else expired_records.delete()[0]
        self.stdout.write(f'접근 기록 {expired_count}건 {"삭제 대상" if dry else "삭제"}')

        from common.feedback import RETENTION_DAYS
        from common.models import SiteFeedback, VisitObservation
        from common.visitor_tracking import OBSERVATION_DAYS
        old_feedback = SiteFeedback.objects.filter(created_at__lt=now - timedelta(days=RETENTION_DAYS))
        n = old_feedback.count() if dry else old_feedback.delete()[0]
        self.stdout.write(f'이용 의견 {n}건 {"삭제 대상" if dry else "삭제"}')

        first_visit_day = timezone.localdate(now) - timedelta(days=OBSERVATION_DAYS - 1)
        old_visits = VisitObservation.objects.filter(date__lt=first_visit_day)
        n = old_visits.count() if dry else old_visits.delete()[0]
        self.stdout.write(f'방문 분류 신호 {n}건 {"삭제 대상" if dry else "삭제"}')

        cutoff = now - timedelta(days=1)
        expired_login = MemberLoginChallenge.objects.filter(created_at__lt=cutoff)
        expired_setup = MemberTOTPDevice.objects.filter(confirmed_at__isnull=True, created_at__lt=cutoff)
        for queryset, label in ((expired_login, '회원 로그인 대기'), (expired_setup, '인증 앱 미완료 등록')):
            count = queryset.count()
            if not dry:
                queryset.delete()
            self.stdout.write(f'{label} {count}건 {"삭제 대상" if dry else "삭제"}')

        if opts['withdrawn']:
            legacy = User.objects.filter(is_active=False, username__startswith='deleted_')
            n = legacy.count()
            if not dry:
                for user in legacy:
                    withdraw(user)
            self.stdout.write(f'예전 탈퇴 계정 {n}건 {"파기 대상" if dry else "개인정보 파기"}')
