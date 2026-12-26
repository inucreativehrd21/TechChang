"""전역 200전투의 적 병사 수를 목표 승률에 맞춰 다시 계산해요. 개발 PC에서만 써요.

python manage.py samguk_tune_stages [--stages 1-200] [--np 8] [--write]
기준은 그 장에 막 들어선 사람이에요: 하루 두 번 접속하고 이틀에 한 장씩 나아가며, 추천대로 병사를 나눠요.
전투 규칙(samguk_field·samguk_passive·samguk_growth)을 바꾸면 다시 돌려요.
"""
from math import exp, log
from multiprocessing import Pool
from pathlib import Path
from random import Random
import json

from django.core.management.base import BaseCommand

TARGET = dict(clear=.68, boss=.36, hold=.60, chase=.55, escort=.55, head=.60)
# 장마다 기준이 되는 본채 단계와 그때까지 장수 한 명이 모은 경험치
HALL = (1, 2, 3, 3, 4, 4, 4, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6, 6, 6, 6)
GROWN = (400, 4_000, 9_000, 14_000, 19_000, 25_000, 31_000, 37_000, 43_000, 50_000,
       56_000, 63_000, 70_000, 77_000, 85_000, 90_000, 95_000, 100_000, 105_000, 110_000)


def ready():
    import django
    django.setup()


def players(chapter, n=12):
    """그 장에 들어선 사람들의 [장수 셋, 성장]. 그때까지 뽑은 카드에서 가장 강한 셋을 골라요."""
    from community import samguk_growth as growth
    from community.samguk_campaign_battle import OFFICERS, POOL, START
    rng, teams = Random(chapter), []
    for _ in range(n):
        owned = {*START, 'luzhi'}
        for _ in range(12 if chapter == 0 else 32+8*chapter):
            roll = rng.randrange(100)
            owned.add(rng.choice(POOL[1+(roll >= 50)+(roll >= 85)+(roll >= 97)]))
        strength = lambda c: OFFICERS[c]['tier']*60+OFFICERS[c]['lead']+max(OFFICERS[c]['war'], OFFICERS[c]['intl'])
        team = sorted(owned, key=strength, reverse=True)[:3] if chapter else rng.sample(sorted(owned, key=strength, reverse=True)[:5], 3)
        grow = []
        for c in team:
            star, exp = OFFICERS[c]['tier'], GROWN[chapter]
            while star < 5 and exp >= growth.NEED[star]:
                exp -= growth.NEED[star]
                star += 1
            grow.append([star, growth.progress(star, exp)[0], 0, None])
        teams.append((team, grow))
    return teams


def search(fight, foe_at, target, chapter, easy=None):
    """한 판마다 이기면 적을 늘리고 지면 줄여, 목표 승률에 머무는 병사 수를 찾아요. easy 는 병사 수의 상한이에요."""
    from community.samguk_campaign_battle import suggest
    hall, teams, rng = HALL[chapter], players(chapter), Random(chapter)
    cap = 3_000+1_500*hall

    def once(men, k):
        team, grow = teams[k % len(teams)]
        foe = foe_at(team, men)
        me = dict(team=team, grow=grow, t=(foe['t']+2) % 3 if k % 2 and foe['t'] >= 0 else k % 3, captain=None,
                  camps=[hall]*3, **suggest(team, foe, cap))
        return fight(me, foe, rng.getrandbits(48))
    x, path = log(cap), []
    for k in range(260):
        x += 1.2/(k+5)**.6*(once(exp(x), k)-target)
        x = min(x, log(easy*cap if easy else 5*cap))
        path.append(x)
    men = max(3, round(exp(sum(path[100:])/160)/100))*100
    return men, sum(once(men, k) for k in range(96))/96


def stage(n):
    from community import samguk_campaign_battle as battle
    kind = battle.MISSIONS[n][0]

    def foe_at(team, men):
        foe = battle.stage_side(n, team)
        shares = [2 if kind == 'boss' and i == foe['captain'] else 1 for i in range(len(foe['team']))]
        return dict(foe, men=[men*x/sum(shares) for x in shares])

    def fight(me, foe, seed):
        return battle.war(me, foe, seed=seed, place=battle.battlefield(n), title='', style=battle.STYLES[n],
                          mission=battle.MISSIONS[n], log=False)
    # 처음 네 전투는 배우는 자리라 쉬워요.
    return n, kind, *search(fight, foe_at, (.97, .94, .88, .80)[n] if n < 4 else TARGET[kind], n//10, 1.2 if n < 4 else None)


class Command(BaseCommand):
    requires_system_checks = []
    help = '삼국지 전역의 적 병사 수를 목표 승률에 맞춰 다시 계산해요.'

    def add_arguments(self, parser):
        parser.add_argument('--stages', default='1-200')
        parser.add_argument('--np', type=int, default=8)
        parser.add_argument('--write', action='store_true')

    def handle(self, *args, **options):
        first, last = map(int, options['stages'].split('-'))
        path = Path(__file__).resolve().parents[2]/'samguk_stage_men.json'
        table = json.loads(path.read_text())
        with Pool(options['np'], ready) as pool:
            for n, kind, men, won in pool.imap(stage, range(first-1, last)):
                table[n] = men
                self.stdout.write(f'{n//10+1}-{n%10+1} {kind} 병사 {men:,} 승률 {won:.2f}')
        if options['write']:
            path.write_text(json.dumps(table)+'\n')
