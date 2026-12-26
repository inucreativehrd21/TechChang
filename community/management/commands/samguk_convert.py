"""2026-12 전면 개편: 회원 전역의 저장을 새 규칙으로 옮겨요. 여러 번 돌려도 이미 옮긴 계정은 건너뛰어요.

  manage.py samguk_convert --check   # 아무것도 저장하지 않고 옮겨 보기만 해요
  manage.py samguk_convert           # 실제로 옮겨요(게임을 닫고, DB를 백업한 뒤)
"""
from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from community import samguk_campaign as campaign, samguk_convert as convert, samguk_estate as estate, samguk_missions as missions
from community.models import SamgukCampaign


class Command(BaseCommand):
    help = '삼국지 회원 전역을 새 규칙(v2)으로 옮겨요.'

    def add_arguments(self, parser):
        parser.add_argument('--check', action='store_true', help='저장하지 않고 결과만 확인해요.')

    def handle(self, *args, **options):
        now, total, bad = int(timezone.now().timestamp()*1000), Counter(), []
        for pk in SamgukCampaign.objects.order_by('pk').values_list('pk', flat=True):
            try:
                with transaction.atomic():
                    row = SamgukCampaign.objects.select_for_update().select_related('user').get(pk=pk)
                    if row.state.get('v') == convert.VERSION:
                        total['이미 옮긴 계정'] += 1
                        continue
                    before = row.state
                    convert.campaign(row, now)
                    s = row.state
                    # 옮긴 저장으로 화면을 한 번 그려 보고, 지켜야 할 값이 그대로인지 확인해요.
                    campaign.load(row, row.user, timezone.now())
                    missions.board(s)
                    campaign.my_side(s)
                    for key in ('points', 'level', 'stamps', 'owned', 'recruits', 'scrolls', 'heroes'):
                        assert s.get(key) == before.get(key), key
                    assert s['estate']['army']['n'] >= 0 and estate.level(s['estate'], 'hall') >= 1
                    total['옮긴 계정'] += 1
                    total['경험치로 바꾼 장수'] += len(s['exp'])
                    if options['check']:
                        transaction.set_rollback(True)
            except Exception as error:                              # 한 계정의 문제가 나머지를 막지 않게 모아서 알려요
                bad.append(f'{pk}: {type(error).__name__} {error}')
        self.stdout.write(' · '.join(f'{k} {v}' for k, v in total.items()) or '옮길 계정이 없어요.')
        if bad:
            raise CommandError('옮기지 못한 계정\n'+'\n'.join(bad))
