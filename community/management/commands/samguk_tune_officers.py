"""장수마다 체력과 공격에 곱하는 보정(samguk_fit.json)을 다시 계산해요. 개발 PC에서만 써요.

python manage.py samguk_tune_officers [--modes 012] [--rounds 8] [--games 240] [--np 8] [--new] [--write]
모두 5성이고 상대·전술·전장이 무작위일 때, 그 장수가 낀 편의 승률이 목표에 오도록 배수를 조금씩 옮겨요.
기술과 패시브의 차이는 그대로 두고 그 차이로 벌어진 승률만 모아요. 전투 규칙(samguk_field·samguk_passive·samguk_growth)을
바꾸면 이 명령을 먼저 돌리고, 이어서 samguk_tune_stages 를 돌려요. 장수를 새로 넣었을 때는 --new 로 아직 값이 없는 장수만 맞춰요.
"""
from concurrent.futures import ProcessPoolExecutor
from math import exp, log
from pathlib import Path
from random import Random
import json

from django.core.management.base import BaseCommand

NAMES = ('삼영전', '병사 전투', '1대1')
# 목표 승률: 타고난 별마다. 낮게 타고난 장수도 5성이면 조금 약한 정도까지 따라와요. 1대1은 이름난 무장이 조금 더 강해요.
TARGET = ((.495, .495, .512, .515), (.495, .495, .512, .515), (.485, .485, .515, .53))
LOW, HIGH = .75, 1.35


def goal(mode, g):
    return TARGET[mode][g['tier']-1]+(max(0, g['war']-90)*.004 if mode == 2 else 0)


def play(job):
    """맞출 장수(focus)를 차례로 한 명씩 넣고 나머지는 무작위로 채워 싸운 결과 {장수: [이긴 판, 싸운 판]}"""
    import django
    django.setup()
    from community import samguk_campaign_battle as battle
    mode, table, focus, games, seed = job
    battle.FIT = table
    codes, places, rng, out = list(table), list(battle.PLACES), Random(seed), {}
    size = 1 if mode == 2 else 3
    leads = rng.sample(focus, len(focus))

    def side(team):
        return dict(team=team, grow=[[5, 0, 0, None] for _ in team], t=rng.randrange(3), captain=None,
                    types=[battle.natural(c) for c in team], men=[3000]*len(team))
    for n in range(games):
        lead = leads[n % len(leads)]
        both = [lead, *rng.sample([c for c in codes if c != lead], 2*size-1)]
        rng.shuffle(both)
        a, b, place = side(both[:size]), side(both[size:]), rng.choice(places)
        if mode == 2:
            won = battle.bout(*((s['team'][0], s['t'], battle.mods(s, 2)[0]) for s in (a, b)), place, rng, log=False)['win']
        else:
            won = (battle.melee, battle.war)[mode](a, b, seed=rng.getrandbits(48), place=place, title='', log=False)
        for i, code in enumerate(both):
            row = out.setdefault(code, [0, 0])
            row[0] += (i < size) == bool(won)
            row[1] += 1
    return out


def rate(pool, np, mode, table, focus, games, seed):
    """장수마다의 승률. games 는 맞출 장수 한 명이 싸우는 판 수예요."""
    seats = 1 if mode == 2 else 5
    total, sums = round(games*len(focus)/(1+seats*(len(focus)-1)/(len(table)-1))), {}
    for part in pool.map(play, [(mode, table, focus, total//(np*2), seed+i) for i in range(np*2)]):
        for code, (won, n) in part.items():
            row = sums.setdefault(code, [0, 0])
            row[0] += won
            row[1] += n
    return {code: won/n for code, (won, n) in sums.items()}


class Command(BaseCommand):
    requires_system_checks = []
    help = '삼국지 장수마다의 체력·공격 보정을 목표 승률에 맞춰 다시 계산해요.'

    def add_arguments(self, parser):
        parser.add_argument('--modes', default='012')
        parser.add_argument('--rounds', type=int, default=8)
        parser.add_argument('--games', type=int, default=240)
        parser.add_argument('--np', type=int, default=8)
        parser.add_argument('--new', action='store_true', help='아직 값이 없는 장수만 맞춰요')
        parser.add_argument('--write', action='store_true')

    def handle(self, *args, **options):
        from community.samguk_campaign_battle import FIT, OFFICERS
        path, np, modes = Path(__file__).resolve().parents[2]/'samguk_fit.json', options['np'], [*map(int, options['modes'])]
        table = {c: list(FIT.get(c, (1, 1, 1))) for c in OFFICERS}
        with ProcessPoolExecutor(np) as pool:
            for mode in modes:
                codes = [c for c in OFFICERS if not options['new'] or table[c][mode] == 1]
                x, kept, rounds = {c: log(table[c][mode]) for c in codes}, [], options['rounds']
                for k in range(rounds):
                    won = rate(pool, np, mode, table, codes, options['games'], 1000*mode+100*k)
                    gap = {c: goal(mode, OFFICERS[c])-won[c] for c in codes}
                    self.stdout.write(f'{NAMES[mode]} {k+1}번째: 목표와 벌어진 정도 {(sum(v*v for v in gap.values())/len(gap))**.5:.3f}')
                    step = 1.3/(1+.35*k)
                    x = {c: x[c]+step*gap[c] for c in codes}
                    mid = 0 if options['new'] else sum(x.values())/len(x)
                    x = {c: min(log(HIGH), max(log(LOW), v-mid)) for c, v in x.items()}
                    if k >= rounds//2:
                        kept.append(x)
                    for c in codes:
                        table[c][mode] = exp(x[c])
                for c in codes:                                     # 뒤쪽 절반을 평균 내면 판마다의 우연이 줄어요
                    table[c][mode] = round(exp(sum(one[c] for one in kept)/len(kept)), 3)
        if options['write']:
            now = json.loads(path.read_text())                      # 방식을 나눠 함께 돌려도 서로의 값을 덮지 않아요
            for c, row in table.items():
                for mode in modes:
                    now.setdefault(c, [1, 1, 1])[mode] = row[mode]
            path.write_text('{\n'+',\n'.join(f'"{c}": {json.dumps(v)}' for c, v in now.items())+'\n}\n')
