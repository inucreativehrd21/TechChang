"""예정 시각이 지난 '공개 대기' 칼럼·연재 회차를 발행하고(office.schedule.release_due),
작업 실행은 별도 office_work_jobs 명령이 담당한다.

cron: */10 * * * *  cd $APP && $PY manage.py office_release >> $APP/logs/techchang_columns.log 2>&1
미리 끝내 둔 원고를 공개하고, 구독 중단·한도로 빈 채 실패한 몫이 있을 때만 짧은 호출로 구독을 확인해
복구됐으면 다시 만들기를 대기열에 넣는다(S.retry_failed).
"""
from django.core.management.base import BaseCommand

from office import schedule as S


class Command(BaseCommand):
    help = '공개 예정 시각이 지난 공개 대기 원고를 발행합니다.'

    def handle(self, *args, **opts):
        S.release_due(out=self.stdout.write)
        S.retry_failed(out=self.stdout.write)
