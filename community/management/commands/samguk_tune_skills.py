"""Write only the v9 tuning table. Keep story data and prior engines intact."""
import json
from pathlib import Path
from django.core.management.base import BaseCommand
from community.samguk_campaign_battle import STAGES, EPISODES, fight
from community.samguk_strategy import ORDERS,preset
from community.samguk_simulation import auto,band,sample_players
from community.samguk_duel import NAMES


class Command(BaseCommand):
    def add_arguments(self,parser):
        parser.add_argument('--samples',type=int,default=100)

    def handle(self,samples,**kwargs):
        scales=[]
        for i,players in sample_players(samples):
            old=EPISODES[i]['scale8']
            pos,aim,cast=preset(next(iter(ORDERS[i]),()))
            t=(STAGES[i][2]+2)%3
            target=(sum(int(auto(i,p)['win']) for p in players)/samples if i<20 else sum(band(i))/2)
            def rate(scale):
                return sum(int(fight(i,p.team,t,pos,aim,cast=cast,engine=9,ranks=p.ranks,scale=scale,
                                     gear={k:NAMES[(i+n)%13] for k in p.team} if n%2 else None,
                                     duel_seed=389216+i*samples+n)['win'])
                           for n,p in enumerate(players))/samples
            initial=rate(old)
            best=(abs(initial-target),0,old)
            lo,hi=max(1,old//2),old*5//4
            while lo<=hi and best[0]>.025:
                mid=(lo+hi)//2
                wins=rate(mid)
                best=min(best,(abs(wins-target),abs(mid-old),mid))
                if wins>target:
                    lo=mid+1
                else:
                    hi=mid-1
            scales.append(best[2])
            if i%10==9:
                print(i+1,scales[-10:],flush=True)
        path=Path(__file__).resolve().parents[2]/'samguk_v9_scales.json'
        path.write_text(json.dumps(scales,indent=2)+'\n',encoding='utf8')
