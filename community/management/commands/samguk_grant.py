"""삼국지 이벤트 보상 지급 — 현인초빙서·영웅패를 계정 캠페인에 더해요.

예) manage.py samguk_grant --scrolls 3 --all --reason "연말 이벤트" --dry-run
    manage.py samguk_grant --heroes 1 --user alice --user bob --reason "버그 보상"
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from community import samguk_campaign as campaign
from community.models import SamgukCampaign


class Command(BaseCommand):
    help = '삼국지 캠페인에 현인초빙서·영웅패를 지급해요. 캠페인을 시작하지 않은 계정은 건너뛰어요.'

    def add_arguments(self, parser):
        parser.add_argument('--scrolls', type=int, default=0)
        parser.add_argument('--heroes', type=int, default=0)
        parser.add_argument('--user', action='append', default=[], help='아이디(여러 번 가능)')
        parser.add_argument('--all', action='store_true', help='캠페인을 시작한 활성 계정 전부')
        parser.add_argument('--reason', required=True)
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **o):
        if o['scrolls'] < 0 or o['heroes'] < 0 or not (o['scrolls'] or o['heroes']):
            raise CommandError('--scrolls 나 --heroes 를 1 이상 지정해 주세요.')
        if bool(o['user']) == o['all']:
            raise CommandError('--user 와 --all 중 하나만 지정해 주세요.')
        users = get_user_model().objects.filter(is_active=True)
        if o['all']:
            users = users.filter(pk__in=SamgukCampaign.objects.values('user_id'))
        else:
            users = users.filter(username__in=o['user'])
            missing = set(o['user']) - set(users.values_list('username', flat=True))
            if missing:
                raise CommandError('없는(또는 비활성) 아이디: ' + ', '.join(sorted(missing)))
        users = list(users.order_by('pk'))
        what = f"현인초빙서 {o['scrolls']}장 · 영웅패 {o['heroes']}개"
        if o['dry_run']:
            self.stdout.write(f'[미리보기] {len(users)}명에게 {what} ({o["reason"]})')
            return
        done = sum(campaign.grant(u, o['scrolls'], o['heroes'], o['reason']) for u in users)
        self.stdout.write(self.style.SUCCESS(f'{done}명에게 {what} 지급 · 건너뜀 {len(users) - done}명'))
