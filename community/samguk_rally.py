"""Campaign events. Only mutate inside the locked campaign transaction."""
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .models import (Game2048, MinesweeperGame, NumberBaseballGame, SamgukActivity,
                     SamgukArenaMatch)
from .samguk import GameError

KST = ZoneInfo('Asia/Seoul')
LAUNCH = datetime(2027, 1, 1, tzinfo=KST)
END = LAUNCH + timedelta(days=14)
BROTHERS = ('liubei', 'guanyu', 'zhangfei')
DAYS = ({'scrolls': 10}, {'scrolls': 10}, {'heroes': 1}, {'scrolls': 10},
        {'lessons': 5}, {'scrolls': 10}, {'unseen': 1})


def pay(s, rewards):
    for key, amount in rewards.items():
        if key in ('title', 'banner'):
            s.setdefault('honors', []).append(amount)
        else:
            s[key] = s.get(key, 0) + amount


def attendance(s, now):
    # Old accounts earned five scrolls per day and a hero on day seven.
    w = s.get('welcome', {})
    n = w.get('claimed', 0)
    today = now.astimezone(KST).date().isoformat()
    advance = n < 7 and (w.get('last') or '') < today
    paid = w.get('paid', dict(scrolls=min(n, 6)*5, heroes=int(n == 7)))
    due = Counter()
    for i, gift in enumerate(DAYS[:n + advance]):
        if i != 5 or now >= LAUNCH:
            due.update(gift)
    return today, advance, dict(due - Counter(paid)), paid


def welcome(s, now):
    today, advance, rewards, paid = attendance(s, now)
    if not advance and not rewards:
        raise GameError('오늘 받을 출석 보상이 없어요.')
    w = s.setdefault('welcome', dict(claimed=0, last=None))
    if advance:
        w.update(claimed=w['claimed'] + 1, last=today)
    w['paid'] = dict(Counter(paid) + Counter(rewards))
    pay(s, rewards)
    return dict(day=w['claimed'], **rewards)


def record_battle(s, now):
    if now < LAUNCH:
        return
    battle = s['logs'][0]
    if battle['report']['practice']:
        return
    r = s.setdefault('rally', {})
    if now < END:
        r['battles'] = min(30, r.get('battles', 0) + 1)
        if (battle.get('duel') or {}).get('winner') == 0:
            r['duels'] = min(5, r.get('duels', 0) + 1)
    if r.get('brother') in battle['ids'][:3]:
        r['march'] = min(10, r.get('march', 0) + 1)
        if battle['win'] and set(battle['ids'][:3]) == set(BROTHERS):
            r['oathWin'] = True


def board(s, user, now):
    r = s.get('rally', {})
    claimed = set(r.get('claimed', []))
    rows = []
    today, advance, due, paid = attendance(s, now)
    days = s.get('welcome', {}).get('claimed', 0)

    def add(group, key, label, progress, goal, **reward):
        done = key in claimed
        rows.append(dict(group=group, key=key, label=label, have=min(int(progress), goal),
                         goal=goal, reward=reward, done=done, ready=not done and progress >= goal))

    def complete(group):
        return all(row['have'] >= row['goal'] for row in rows if row['group'] == group)

    add('start', 'arrival', '첫 출정 지원 선물', 1, 1, scrolls=10)
    for level, reward in [(1, dict(scrolls=10)), (3, dict(scrolls=10)),
                          (5, dict(selectors=1)), (10, dict(heroes=1))]:
        add('start', f'stage{level}', f'전역 1-{level} 완료', s['level'], level, **reward)

    week = None
    if now >= LAUNCH:
        matches = SamgukArenaMatch.objects.filter(attacker__fort__campaign__user=user)
        for n in (10, 20):
            add('road', f'own{n}', f'장수 {n}명 보유', len(s['owned']), n, scrolls=5)
        add('road', 'rank', '첫 한계돌파', any(s.get('ranks', {}).values()), 1, scrolls=5)
        add('road', 'train', '일기토 스킬 3개 습득', sum(map(len, s.get('duelBook', {}).values())), 3, scrolls=5)
        add('road', 'arena', '결투장 첫 도전', matches.exists(), 1, scrolls=5)
        add('road', 'ch2', '전역 2장 완료', s['level'], 20, scrolls=5)
        add('road', 'roadEnd', '군주의 길 모두 달성', complete('road'), 1, heroes=1)

        add('oath', 'meet', '전역 1장 완료', s['level'], 10, brothers=1)
        add('oath', 'march', '선택한 의형제와 전역 10회 출전', r.get('march', 0), 10, scrolls=5)
        add('oath', 'trio', '유비·관우·장비 모두 보유', len(set(s['owned']).intersection(BROTHERS)), 3, title='도원삼걸')
        add('oath', 'oathWin', '의형제 선택 후 세 명으로 전역 승리', r.get('oathWin', False), 1, banner='도원결의')

        if now < END:
            add('festival', 'newYear', '새해 첫 접속', 1, 1, scrolls=10)
            for n in (10, 30):
                add('festival', f'fight{n}', f'전역 {n}회 출전', r.get('battles', 0), n, scrolls=5)
            add('festival', 'challenge', '결투장 5회 도전', matches.filter(created__gte=LAUNCH, created__lt=END).count(), 5, heroes=1)
            add('festival', 'duels', '전역 일기토 5승', r.get('duels', 0), 5, lessons=3)
            add('festival', 'founder', '축제 임무 모두 달성', complete('festival'), 1, title='개국공신')

        start = LAUNCH + timedelta(weeks=(now - LAUNCH).days // 7)
        end = start + timedelta(days=7)
        week = [start.date().isoformat(), (end - timedelta(days=1)).date().isoformat()]
        period = dict(created_at__gte=start, created_at__lt=end)
        activity = SamgukActivity.objects.filter(user=user, **period)
        checks = activity.filter(source='checkin').values('day').distinct().count()
        reads = activity.filter(source='column').values('ref').distinct().count()
        played = any(game.objects.filter(player=user, create_date__gte=start, create_date__lt=end).exists()
                     for game in (NumberBaseballGame, Game2048, MinesweeperGame))
        if r.get('week') == week[0]:
            claimed.update(r.get('weekly', []))
        add('weekly', 'check3', '사이트 3일 출석', checks, 3, scrolls=3)
        add('weekly', 'read', '서로 다른 칼럼 3편 읽기', reads, 3, scrolls=2)
        add('weekly', 'check7', '사이트 7일 출석', checks, 7, heroes=1)
        add('weekly', 'play', '숫자야구·2048·지뢰찾기 중 한 판 시작', played, 1, scrolls=2)
        add('weekly', 'weekEnd', '주간 임무 모두 달성', complete('weekly'), 1, lessons=3)

    total = paid.get('scrolls', 0) + sum(row['reward'].get('scrolls', 0) for row in rows
                                       if row['done'] and row['group'] in ('start', 'road'))
    return dict(rows=rows, total=total, days=days, gifts=DAYS, today=today, due=due,
                attendance=advance or bool(due), launched=now >= LAUNCH, week=week)


def claim(s, user, now, key):
    data = board(s, user, now)
    if not isinstance(key, str):
        raise GameError('보상을 선택해 주세요.')
    r = s.setdefault('rally', {})
    rewards = {}
    if key in ('all', 'daily') and data['attendance']:
        rewards['daily'] = welcome(s, now)
    for row in data['rows']:
        if row['ready'] and key in ('all', row['key']):
            if row['group'] == 'weekly':
                if r.get('week') != data['week'][0]:
                    r.update(week=data['week'][0], weekly=[])
                r['weekly'].append(row['key'])
            else:
                r.setdefault('claimed', []).append(row['key'])
            pay(s, row['reward'])
            rewards[row['key']] = row['reward']
    if not rewards:
        raise GameError('지금 받을 수 있는 보상이 없어요. 이벤트를 다시 열어 주세요.')
    return dict(rewards=rewards, date=data['today'])
