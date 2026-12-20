"""Offline seeded combat probes. Synthetic teams have matching budgets and tiers."""
from collections import Counter
from random import Random
from statistics import mean
from time import perf_counter
from unittest.mock import patch

from . import samguk_campaign_battle as battle
from .samguk_simulation import auto, band, sample_players, Player
from .samguk_campaign import grow, recommend
from .samguk_strategy import ORDERS, preset

ATTRS = ('lead','war','intl','pol')


def plan(rng, team):
    return dict(team=team, captain=team[rng.randrange(3)], pos=rng.sample(range(6),3),
                aim=rng.choices([-1,0,2],k=3), t=rng.randrange(3), cast=rng.randint(1,3))


def build(rng, team, kind=None, bonus=0, boost=None):
    roster = {}
    for code in team:
        values = [65]*4
        if kind in ATTRS:
            values = [95 if k==kind else 55 for k in ATTRS]
        elif not kind:
            for _ in range(6):
                i,j = rng.sample(range(4),2)
                amount = min(100-values[i], values[j]-25, rng.randrange(25))
                values[i] += amount
                values[j] -= amount
        stats = {k: round(v*(1+bonus)) + 20*(k==boost) for k,v in zip(ATTRS,values)}
        roster[code] = dict(battle.OFFICERS[code], **stats, hp=100+stats['lead'],
                           damage=20+stats['war']//4+stats['intl']//10)
    return roster


def duels(size, engine):
    rng = Random(1841215)
    pool = [k for k,g in battle.OFFICERS.items() if g['tier']==3 and not g.get('hidden')]
    counts = Counter()
    matrix = Counter()
    kinds = [*ATTRS,'balanced']
    start = perf_counter()
    for n in range(size):
        team = rng.sample(pool,6)
        a,b = plan(rng,team[:3]),plan(rng,team[3:])
        opponents = build(rng,b['team'])
        state = rng.getstate()
        style = n%4

        def play(key, gap=0, kind=None, other=None, **changes):
            rng.setstate(state)
            enemy = build(rng,b['team'],other) if other else opponents
            ours = build(rng,a['team'],kind,**changes)
            with patch.dict(battle.UNITS,{**ours,**enemy}):
                win = battle.siege(a,dict(b,t=(a['t']+gap)%3),style,engine=engine,tie_first=n%2)['win']
            counts[key] += win
            return win

        play('favorable',1)
        play('even')
        play('plus10',bonus=.1)
        play('plus25',bonus=.25)
        play('disadvantage',-1,bonus=.1)
        for attr in ATTRS:
            play(attr,boost=attr)
        x,y = kinds[n%5],kinds[(n//5)%5]
        matrix[x,y] += play('type',b['t']-a['t'],x,y)
        counts['siege'+str(a['t'])] += play('siege',b['t']-a['t'])
        counts['n'+str(a['t'])] += 1
    elapsed = perf_counter()-start
    return dict(T1=counts['favorable']/size,
                T2=[counts[k]/size for k in ('plus10','plus25','disadvantage')],
                T3={k:(counts[k]-counts['even'])/size for k in ATTRS},
                T4={x:[matrix[x,y]/(size//25) for y in kinds] for x in kinds},
                T7=dict(overall=counts['siege']/size,
                        tactics=[counts['siege'+str(i)]/max(1,counts['n'+str(i)]) for i in range(3)]),
                probe_seconds=elapsed)


def forts(size, engine):
    rng = Random(1841216)
    keys = list(battle.OFFICERS)
    power = {k:g['hp']+4*g['damage'] for k,g in battle.OFFICERS.items()}
    wins, counts = Counter(), Counter()
    for i in range(size):
        while True:
            group = rng.sample(keys,6)
            left,right = sum(power[k] for k in group[:3]),sum(power[k] for k in group[3:])
            if max(left,right)<=1.05*min(left,right):
                break
        a,b = plan(rng,group[:3]),plan(rng,group[3:])
        result = battle.siege(a,b,i%4,engine=engine,tie_first=i%2)
        wins[a['t']] += result['win']
        counts[a['t']] += 1
    return dict(overall=sum(wins.values())/size,tactics=[wins[k]/counts[k] for k in range(3)])


def search(engine, size):
    rng = Random(1841216)
    pool = [k for k,g in battle.OFFICERS.items() if g['tier']==3 and not g.get('hidden')]
    # Vary both officers and orders. Repeating one defense roster measures a
    # single specialty matchup instead of the strength of a formation.
    team = rng.sample(pool,3)
    remaining = [k for k in pool if k not in team]
    opponents = [plan(rng,rng.sample(remaining,3)) for _ in range(size)]
    trials = []
    with patch.dict(battle.UNITS,build(rng,team+remaining)):
        def rate(a, group):
            return mean(battle.siege(a,b,i%4,engine=engine,tie_first=i%2)['win'] for i,b in enumerate(group))
        for _ in range(12):
            a = plan(rng,team[:3])
            value = rate(a,opponents[:16])
            for _ in range(16):
                key = rng.choice(['t','captain','aim','pos','cast'])
                alt = dict(a,**{key:plan(rng,team[:3])[key]})
                candidate = rate(alt,opponents[:16])
                if candidate>value:
                    a,value = alt,candidate
            trials.append(dict(plan=a,rate=rate(a,opponents[16:]),
                               counter=next((p for i,p in enumerate(opponents) if
                                   battle.siege(p,a,i%4,engine=engine,tie_first=i%2)['win']),None)))
    return sorted(trials,key=lambda t:t['rate'],reverse=True)[:10]


def stages(samples, engine, compare):
    rates, missed, changes, unsolved = [], [], [], []
    seconds = 0
    from .management.commands.samguk_tune_stages import legacy_teams
    teams = legacy_teams(samples)
    for i, players in sample_players(samples):
        t = (battle.STAGES[i][2]+2)%3
        start = perf_counter()
        wins = sum((auto(i,p) if engine == 8 else battle.fight(i,p.team,t,ranks=p.ranks,engine=engine))['win']
                   for p in players)
        seconds += perf_counter()-start
        rates.append(wins/samples)
        if i>=20:
            low,high = band(i)
            if not low<=rates[-1]<=high:
                missed.append(i+1)
        elif compare:
            changes.append(sum(int(battle.fight(i,s,t,engine=8)['win'])-
                               int(battle.fight(i,s,t,engine=7)['win']) for s in teams)/samples)
        if not wins and not any('key' in battle.fight(i,p.team,t,engine=engine,ranks=p.ranks,advise=True)['review']
                                for p in players[:20]):
            unsolved.append(i+1)
    return dict(T6=dict(rates=rates,outside=missed,unsolved=unsolved),compare=changes,
                T8=dict(ms=1000*seconds/len(rates)/samples,seconds_per_200k=seconds*1000/samples))


def compatibility():
    import hashlib
    import json
    from pathlib import Path
    baseline = json.loads(Path(__file__).with_name('samguk_v7_hashes.json').read_text())
    for i, reference in enumerate(baseline):
        tactic = (battle.STAGES[i][2]+2)%3
        old = battle.fight(i,battle.START,tactic,engine=7,advise=True)
        if hashlib.sha256(json.dumps(old,sort_keys=True).encode()).hexdigest()!=reference:
            return False
        new = battle.fight(i,battle.START,tactic,engine=8)
        if new['version']!=8 or new!=battle.fight(i,battle.START,tactic,engine=8):
            return False
    return True


def progress(count,engine=8):
    from django.test import override_settings
    with override_settings(GAME_CONTROLS_USE_DB=False, SAMGUK_BATTLE_V8=True,SAMGUK_SKILLS_V9=engine==9):
        return simulate_progress(count,engine)


def simulate_progress(count,engine=8):
    results = []
    for i in range(count):
        p = Player(1841216+i)
        attempts = 0
        for stage in range(len(battle.STAGES)):
            for retry in range(30):
                attempts += 1
                grow(p.estate, (p.day*86400+attempts*120)*1000)
                seed = 1841216 + i*10000 + attempts
                a = auto(stage,p,engine=engine,advise=True,duel_seed=seed)
                if not a['win'] and 'key' in a['review']:
                    r = a['review']
                    pos, aim, cast = preset(next(iter(ORDERS[stage]), ()))
                    args = dict(t=a['tactic'],pos=pos,aim=aim,captain=None)
                    args[r['key']] = r['value']
                    a = battle.fight(stage,p.team,args['t'],args['pos'],args['aim'],
                                     p.team.index(args['captain']) if args['captain'] else -1,
                                     ranks=p.ranks,engine=engine,cast=cast,duel_seed=seed)
                if not a['win'] and retry in (2,10,18,26):
                    s = dict(stage=stage, level=stage, team=p.team, ranks=p.ranks, owned=list(p.cards),
                             estate=p.estate, pos=list(battle.DEFAULT), aim=[-1]*3, captain=None,
                             t=max(a['tactic'],0))
                    recommend(s,None,False)
                    chief = s['team'].index(s['captain']) if s['captain'] else -1
                    a = battle.fight(stage,s['team'],s['t'],s['pos'],s['aim'],chief,
                                     ranks=p.ranks,engine=engine,cast=s['cast'],
                                     leader=s.get('leader',-1),policy=s.get('policy','now'),duel_seed=seed)
                stock = p.estate['stock']
                roles = a['roles'][:3]
                if any(12*roles.count(role)>stock[j] for j,role in enumerate(('창병','방패병','궁병'))):
                    continue
                for j,role in enumerate(roles):
                    stock[('창병','방패병','궁병').index(role)] -= 12-round(
                        12*a['frames'][-1]['hp'][j]/a['frames'][0]['hp'][j])
                if a['win']:
                    p.advance(stage)
                    break
                p.rng.shuffle(p.team)
                if retry%4==3:
                    p.day += 1
                    p.points += 160
                    p.recruit()
            else:
                results.append(dict(days=None,blocked=stage+1))
                break
        else:
            results.append(dict(days=p.day,attempts=attempts))
    return results


def failures(report):
    result = []
    if not .60<=report['T1']<=.70:
        result.append('T1')
    if not all(lo<=v<=hi for v,(lo,hi) in zip(report['T2'],[(.60,.70),(.8,.9),(.45,.55)])):
        result.append('T2')
    gains = report['T3'].values()
    if min(gains)<.08 or max(gains)>2.5*min(gains):
        result.append('T3')
    if not all(.40<=mean(row)<=.60 and max(row)>=.55 and min(row)<=.45 for row in report['T4'].values()):
        result.append('T4')
    if any(t['rate']>.85 or not t['counter'] for t in report['T5']):
        result.append('T5')
    if report['T6']['outside'] or report['T6']['unsolved']:
        result.append('T6')
    rates = report['T7']['tactics']
    if max(rates)-min(rates)>.05 or not .45<=report['T7']['overall']<=.52:
        result.append('T7')
    if report['T8']['ms']>2 or report['T8']['seconds_per_200k']>600:
        result.append('T8')
    if not report['T9']:
        result.append('T9')
    if any(abs(x)>.10 for x in report['compare']):
        result.append('D')
    return result
