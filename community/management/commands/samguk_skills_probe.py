"""Paired offline evaluation. Does not change campaign records."""
import json
from pathlib import Path
from random import Random
from collections import Counter
from django.core.management.base import BaseCommand
from community.samguk_simulation import sample_players, band, auto
from community.samguk_campaign_battle import fight, STAGES, KITS
from community.samguk_strategy import ORDERS, preset
from community.samguk_duel import NAMES


def inspect(a, tally):
    tally['battles']+=1
    tally['wins']+=int(a['win'])
    for f in a['frames']:
        for e in f.get('events',[]):
            if e['src']<3 and 'passive' in e:
                tally['passives']+=1
        for h in f['hits']:
            if h['src']<3 and 'skill' in h:
                tally['casts']+=1


def stages(samples, equipped=False):
    total=Counter()
    records=[]
    for i,players in sample_players(samples):
        pos,aim,cast=preset(next(iter(ORDERS[i]),()))
        t=(STAGES[i][2]+2)%3
        row=Counter(stage=i+1)
        for n,p in enumerate(players):
            row['old']+=int(auto(i,p)['win'])
            gear={k:NAMES[(i+n)%len(NAMES)] for k in p.team} if equipped else None
            a=fight(i,p.team,t,pos,aim,ranks=p.ranks,cast=cast,engine=9,
                    gear=gear,duel_seed=1841216+i*samples+n)
            inspect(a,row)
        low,high=band(i)
        row['outside']=i>=20 and not low<=row['wins']/samples<=high
        records.append(row)
        total.update({k:v for k,v in row.items() if k!='stage'})
        if i%20==19:
            print(i+1,dict(total),flush=True)
    return dict(total=total,stages=records)


def roster(samples, isolate=False):
    rng=Random(1841216)
    rows={}
    for k in KITS:
        row=Counter()
        for n in range(samples):
            others=rng.sample([g for g in KITS if g!=k],5)
            def plan(team):
                return dict(team=team,pos=rng.sample(range(6),3),aim=[-1]*3,t=rng.randrange(3),
                            captain=None,leader=0,policy='now')
            left=plan([k,*others[:2]])
            slot = n%3
            left['team'][0],left['team'][slot]=left['team'][slot],left['team'][0]
            right=plan(others[2:])
            for mode in ('off','passive','full'):
                # In isolation the other five officers keep all skills.
                scope='slot-'+mode if isolate and mode!='full' else mode
                a=fight(n%4,left['team'],left['t'],left['pos'],defense=right,engine=9,
                        skills=scope,leader=slot,tie_first=n%2)
                row[mode]+=int(a['win'])
                if mode=='full':
                    inspect(a,row)
                    row['trigger']+=int(any(e['src']==slot and 'passive' in e for f in a['frames'] for e in f['events']))
        rows[k]=row
    return rows


class Command(BaseCommand):
    def add_arguments(self,parser):
        parser.add_argument('--samples',type=int,default=100)
        parser.add_argument('--part',choices=['roster','stages','progress','isolated','duels'],default='stages')

    def handle(self,samples,part,**kwargs):
        if samples<1:
            raise ValueError
        from community.samguk_evaluation import progress
        if part=='progress':
            data=progress(samples,9)
        elif part in ('stages','duels'):
            data=stages(samples,part=='duels')
        else:
            data=roster(samples,part=='isolated')
        path=Path('logs')/f'skills-{part}-{samples}.json'
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(data,indent=2),encoding='utf8')
        print(path)
