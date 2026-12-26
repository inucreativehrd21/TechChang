"""테크창 삼국지 아침 마감 — 지난 게임일 판을 닫고(순위·천하인 칭호·세력 점수) 오늘 판을 만든다.
기한이 지난 채팅과 30일 지난 전투 다시보기는 게임을 닫아 둔 동안에도 지운다. 회원 전역을 운영하는 동안에는 판을 만들지 않는다.

cron(서버 ubuntu): 5 6 * * *  cd $APP && $PY manage.py samguk_daily >> $APP/logs/techchang_samguk.log 2>&1
06:00 경계 바로 뒤에 돈다. 늦거나 빠져도 화면을 열 때 samguk.catch_up() 이 따라잡는다.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from community import samguk as S, samguk_plaza as plaza
from community.models import SamgukArenaMatch, SamgukSiege

REPLAYS = timedelta(days=30)


class Command(BaseCommand):
    help = '테크창 삼국지: 지난 판 마감과 오늘 판 생성'

    def handle(self, *args, **opts):
        from common.game_controls import campaign_live
        now = timezone.now()
        chats, old, slim = plaza.purge(now), now - REPLAYS, 0
        for model in (SamgukSiege, SamgukArenaMatch):
            for row in model.objects.filter(created__lt=old, battle__has_key='replay').iterator():
                row.battle.pop('replay')
                row.save(update_fields=['battle'])
                slim += 1
        self.stdout.write(f'{timezone.localtime():%Y-%m-%d %H:%M} 지난 채팅 {chats}건 삭제 · 오래된 전투 기록 {slim}건 비움')
        if campaign_live():
            return
        out = S.daily()
        self.stdout.write(f"{timezone.localtime():%Y-%m-%d %H:%M} 삼국지 마감 {out['closed'] or '없음'} → 오늘 {out['today']}")
