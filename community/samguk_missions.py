"""일일 미션. 테크창 활동(출석·칼럼·댓글)과 게임 안 미션을 따로 다뤄요. 캠페인 행 잠금 안에서만 불러요.

- 테크창 활동: 받기 단추 없이 저절로 지급해요. 게임을 며칠 열지 않아도 지난 이레 안의 몫은 다음에 열 때 들어와요.
- 게임 안 미션: 영입점을 단추로 받아요. 셈은 전투와 영지 명령이 하루 기록 s['daily'] 에 남겨요.
"""
from collections import Counter, defaultdict
from datetime import date, timedelta

from . import samguk
from .models import SamgukActivity

KEEP = timedelta(days=6)
# 활동, 필요한 횟수, 영입점, 화면 이름
SITE = (('checkin', 1, 60, '테크창 출석'), ('column', 1, 40, '칼럼 한 편 읽기'), ('column', 2, 40, '칼럼 두 편 읽기'),
        ('comment', 1, 20, f'댓글이나 답변 남기기({samguk.MIN_COMMENT}자 이상)'))
GAME = (('fight', 3, 20, '전투 세 번 치르기'), ('arena', 1, 20, '결투장 한 번 도전하기'), ('train', 1, 10, '훈련장에 장수 맡기기'),
        ('collect', 1, 10, '농장에서 군량 거두기'), ('guest', 1, 10, '다른 성 방명록에 인사 남기기'))
ALL = 30                                                        # 게임 안 미션을 모두 마쳤을 때


def pay_site(s, user, today):
    """아직 못 받은 활동 보상을 주고, [(날짜, 번호, 영입점)] 을 돌려줘요."""
    since = max(today-KEEP, date.fromisoformat(s.setdefault('siteFrom', today.isoformat())))
    counts = defaultdict(Counter)
    for day, source in SamgukActivity.objects.filter(user=user, day__gte=since,
                                                        day__lte=today+timedelta(days=1)).values_list('day', 'source'):
        counts[day.isoformat()][source] += 1
    paid = {day: done for day, done in s.get('site', {}).items() if day >= since.isoformat()}
    new = []
    for day, have in sorted(counts.items()):
        for i, (source, need, points, _) in enumerate(SITE):
            if have[source] >= need and i not in paid.get(day, ()):
                paid.setdefault(day, []).append(i)
                s['points'] += points
                new.append((day, i, points))
    s['site'] = paid
    return new


def count(s, key, amount=1):
    daily = s.setdefault('daily', {})
    daily[key] = daily.get(key, 0)+amount


def board(s):
    daily, done = s.get('daily', {}), s.get('site', {}).get(s['day'], [])
    claimed = daily.get('claimed', [])
    game = [dict(key=key, label=label, have=min(need, daily.get(key, 0)), goal=need, points=points,
                 done=key in claimed, ready=key not in claimed and daily.get(key, 0) >= need) for key, need, points, label in GAME]
    complete = all(row['have'] >= row['goal'] for row in game)
    game.append(dict(key='all', label='게임 안 미션 모두 마치기', have=sum(row['have'] >= row['goal'] for row in game), goal=len(GAME),
                     points=ALL, done='all' in claimed, ready=complete and 'all' not in claimed))
    return dict(site=[dict(label=label, points=points, done=i in done) for i, (_, _, points, label) in enumerate(SITE)], game=game)


def claim(s, key):
    """key 가 없으면 받을 수 있는 것을 모두 받아요."""
    rows = [row for row in board(s)['game'] if row['ready'] and key in (None, row['key'])]
    if not rows:
        raise samguk.GameError('지금 받을 수 있는 미션 보상이 없어요.')
    s['daily'].setdefault('claimed', []).extend(row['key'] for row in rows)
    points = sum(row['points'] for row in rows)
    s['points'] += points
    return dict(points=points, keys=[row['key'] for row in rows])
