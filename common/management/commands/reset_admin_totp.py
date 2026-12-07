from django.core.management.base import BaseCommand, CommandError

from common.models import AdminTOTPDevice


class Command(BaseCommand):
    help = '인증 앱을 잃어버린 관리자의 TOTP 등록을 해제해요.'

    def add_arguments(self, parser):
        parser.add_argument('username')

    def handle(self, *args, **options):
        deleted, _ = AdminTOTPDevice.objects.filter(user__username=options['username']).delete()
        if not deleted:
            raise CommandError('해당 사용자명으로 등록된 관리자 인증 앱이 없어요.')
        self.stdout.write(self.style.SUCCESS('관리자 인증 앱 등록을 해제했어요. 이메일 인증 후 다시 등록할 수 있어요.'))
