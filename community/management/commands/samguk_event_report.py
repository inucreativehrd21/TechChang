"""Read-only daily campaign participation by KST reward claim date."""
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from community.models import SamgukCampaignEntry
from community.samguk_rally import KST


class Command(BaseCommand):
    help = '삼국지 이벤트 수령자와 이후 캠페인 활동을 한국 시간 기준으로 집계해요.'

    def add_arguments(self, parser):
        parser.add_argument('--since', type=date.fromisoformat, required=True)
        parser.add_argument('--until', type=date.fromisoformat)

    def handle(self, *args, **options):
        today = timezone.localdate(timezone=KST)
        first = options['since']
        last = options['until'] or today
        if first > last:
            raise CommandError('시작일이 종료일보다 늦어요.')
        days = defaultdict(lambda: defaultdict(set))
        batches = defaultdict(int)
        entries = SamgukCampaignEntry.objects.filter(
            created_at__gte=datetime.combine(first, time.min, KST),
            created_at__lt=datetime.combine(last + timedelta(days=8), time.min, KST),
        ).exclude(action__in=['grant', 'plan'])
        for stamp, uid, action, result in entries.values_list(
                'created_at', 'campaign_id', 'action', 'result').iterator():
            day = stamp.astimezone(KST).date()
            counts = days[day]
            counts['active'].add(uid)
            if action == 'eventClaim':
                counts['claim'].add(uid)
                for key in result['rewards']:
                    counts[key].add(uid)
            elif action == 'drawTen':
                counts['draw'].add(uid)
                batches[day] += 1
            elif action == 'passUse':
                counts[result['item']].add(uid)
                if result['item'] == 'brothers':
                    counts[result['code']].add(uid)

        self.stdout.write('날짜,활동,수령,10회영입자,10회묶음수,명장선택,미보유확정,의형제권수령,'
                          '유비,관우,장비,동행10회수령,삼형제승리수령,축제완료수령,주간완료수령,수령자D1,수령자D7')
        for offset in range((last-first).days + 1):
            day = first + timedelta(days=offset)
            counts = days[day]
            values = [day, len(counts['active']), len(counts['claim']), len(counts['draw']), batches[day]]
            values.extend(len(counts[key]) for key in (
                'selectors', 'unseen', 'meet', 'liubei', 'guanyu', 'zhangfei',
                'march', 'oathWin', 'founder', 'weekEnd'))
            for n in (1, 7):
                target = day + timedelta(days=n)
                values.append(len(counts['claim'] & days[target]['active']) if target < today else '')
            self.stdout.write(','.join(map(str, values)))
