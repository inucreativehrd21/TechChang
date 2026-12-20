"""Balanced pairings with equal stats. Opening damage is separate from duel wins."""
from collections import Counter
from django.core.management.base import BaseCommand
from community.samguk_duel import NAMES, mounted
from community.samguk_campaign_battle import siege, KITS
from random import Random


class Command(BaseCommand):
    def add_arguments(self,parser):
        parser.add_argument('--samples',type=int,default=300)
        parser.add_argument('--siege',action='store_true')
        parser.add_argument('--story',action='store_true')

    def handle(self,samples,siege=False,**options):
        if options.get('story'):
            return self.story(samples)
        if siege:
            return self.field(samples)
        stats=[[800]*3]*2
        for i,a in enumerate(NAMES):
            c=Counter()
            for j,b in enumerate(NAMES):
                for n in range(samples):
                    side=n%2
                    pair=[a,b] if not side else [b,a]
                    r=mounted({},stats,pair,1841216+(i*13+j)*samples+n)
                    c['n']+=1
                    c['score']+=.5 if r['winner'] is None else int(r['winner']==side)
                    c['fell']+=r['fallen'][side]
                    c['volley']+=sum(ratio*(3 if area else 1) for s,ratio,area in r['shots'] if s==side)
                    for row in r['exchanges']:
                        for hit in row['strikes']:
                            if hit['src']==side:
                                c['hits']+=1
                                c['proc']+=a in hit['tags']
                    c['open']+=any(s==side for s,_ in r['opening'])
            print(a,c['n'],*(round(100*c[key]/c['n'],3) for key in ('score','fell','volley','open')),c['proc'],c['hits'],flush=True)

    def story(self,samples):
        """Compare early defeats with identical unranked captains and random seeds."""
        from community import samguk_campaign_battle as battle
        from community.samguk_duel import story_guard
        from community.samguk_simulation import sample_players

        totals={}
        for i,players in sample_players(samples):
            if i<20:
                continue
            enemy=battle.STAGES[i][1]
            weights=battle.CONTESTS[battle.STYLES[i]][1]
            for n,p in enumerate(players):
                ids=p.team+[battle.stand_in(k) if k in p.team else k for k in enemy]
                units=[battle.UNITS[k] for k in ids]
                duel=battle.opening_duel(units,-1,i)
                ratings=[[battle.score(units[k],w) for w in weights] for k in duel['pair']]
                for mode,skill in [('none',None),('mixed',NAMES[(i+n)%len(NAMES)]),('chain','쾌연환')]:
                    for guard in (0,story_guard(i)):
                        result=mounted(duel,ratings,[skill,NAMES[i%len(NAMES)]],1841216+i*samples+n,guard=guard)
                        key=('boss' if i%10==9 else 'regular',mode,guard)
                        c=totals.setdefault(key,Counter())
                        c['n']+=1
                        c['wins']+=result['winner']==0
                        c['early']+=result['winner']==0 and len(result['exchanges'])<=2
        for key,c in totals.items():
            print(*key,c['n'],*(round(100*c[k]/c['n'],2) for k in ('wins','early')))

    def field(self,samples):
        # Play each matchup twice, swapping the two duel skills only.
        totals={k:Counter() for k in NAMES}
        rng=Random(1841216)
        def plan(team):
            return dict(team=team,t=rng.randrange(3),pos=rng.sample(range(6),3),aim=[-1]*3,
                        captain=team[0],leader=1,duelSeed=rng.randrange(1<<48))
        for n in range(samples):
            for i,a in enumerate(NAMES):
                for b in NAMES[i+1:]:
                    group=rng.sample(list(KITS),6)
                    left,right=plan(group[:3]),plan(group[3:])
                    for u,v in ((a,b),(b,a)):
                        left['duelGear']={group[0]:u}
                        right['duelGear']={group[3]:v}
                        result=siege(left,right,n%4,engine=9,tie_first=n%2)
                        for side,key in enumerate((u,v)):
                            totals[key]['wins']+=int(result['win']!=(side==1))
                            totals[key]['n']+=1
        for k,row in totals.items():
            print(k,row['n'],row['wins'],round(row['wins']*100/row['n'],2))
