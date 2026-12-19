import hashlib
import json
from pathlib import Path
from random import Random
from django.test import SimpleTestCase, tag, override_settings
from . import samguk_campaign_battle as b, samguk_campaign as c
from .samguk_evaluation import plan
from .samguk_simulation import sample_players
from .samguk_story import MISSIONS


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def golden():
    rng = Random(1841215)
    records = [b.fight(i,b.START,(b.STAGES[i][2]+2)%3,engine=8) for i in range(9,200,10)]
    for n in range(10):
        keys = rng.sample(list(b.OFFICERS),6)
        records.append(b.siege(plan(rng,keys[:3]),plan(rng,keys[3:]),n%4,engine=8))
    return [digest(r['frames']) for r in records]


@override_settings(GAME_CONTROLS_USE_DB=False, SAMGUK_BATTLE_V8=True, SAMGUK_CHAPTER_LIMIT=20)
class BattleRules(SimpleTestCase):
    def test_story_routes(self):
        from .samguk_strategy import ORDERS, preset, permits
        self.assertFalse(any(ORDERS[:20]))
        for i in range(20,200):
            rival = b.STAGES[i][2]
            self.assertEqual(len(ORDERS[i]), 2)
            for route in ORDERS[i]:
                pos, aim, cast = preset(route)
                self.assertTrue(permits([route], (rival+2)%3, rival, pos, aim, cast), i)
                self.assertFalse(permits([route], (rival+2)%3, rival, pos, aim, cast%3+1), i)
            result = b.fight(i,b.START,rival,engine=8,scale=1)
            self.assertFalse(result['ordersMet'], i)
            self.assertFalse(result['win'], i)

    def test_golden(self):
        from .samguk_evaluation import compatibility
        self.assertTrue(compatibility())
        old = [digest(b.fight(i,b.START,(e+2)%3,advise=True,engine=7))
               for i,(_,_,e) in enumerate(b.STAGES[:20])]
        for version, hashes in [(7,old),(8,golden())]:
            path = Path(__file__).with_name(f'samguk_v{version}_hashes.json')
            self.assertEqual(hashes,json.loads(path.read_text()))

    def test_invariants(self):
        for seed in range(200):
            rng = Random(seed)
            team = rng.sample(list(b.OFFICERS),6)
            left,right = plan(rng,team[:3]),plan(rng,team[3:])
            a = b.fight(seed,left['team'],left['t'],left['pos'],left['aim'],engine=8)
            self.assertEqual(a,b.fight(seed,left['team'],left['t'],left['pos'],left['aim'],engine=8))
            self.assertEqual(a['version'],8)
            self.assertLessEqual(len(a['frames'])-1,MISSIONS[seed][1])
            hp = a['frames'][0]['hp'].copy()
            for frame in a['frames'][1:]:
                for h in frame['hits']:
                    self.assertGreater(hp[h['src']],0)
                    self.assertGreater(hp[h['dst']],0)
                    self.assertGreater(h['damage'],0)
                    hp[h['dst']] = max(0,hp[h['dst']]-h['damage'])
                self.assertEqual(hp,frame['hp'])
            x = b.siege(left,right,seed%4,engine=8,tie_first=0)
            y = b.siege(right,left,seed%4,engine=8,tie_first=1)
            self.assertEqual([f['hp'][3:]+f['hp'][:3] for f in x['frames']],[f['hp'] for f in y['frames']])

    def test_stats_monotone_at_same_contact(self):
        # A kill can redirect later attacks. Compare the same contact and survivor ratio.
        for seed in range(200):
            rng = Random(seed)
            attacker,defender = rng.sample(list(b.OFFICERS.values()),2)
            def hit(a,d):
                return b.strike(a,d,'창병','방패병',seed%3,1,1,True,.6,'',0,False,False,1)['damage']
            for key in ('war','lead','intl','pol'):
                self.assertGreaterEqual(hit(dict(attacker,**{key:attacker[key]+10}),defender),hit(attacker,defender))
                self.assertLessEqual(hit(attacker,dict(defender,**{key:defender[key]+10})),hit(attacker,defender))

    @tag('slow')
    def test_complete_200(self):
        s = dict(level=0,points=0,seen=[],scenes=[],logs=[],estate=dict(level=[1]*5),day='fixture',
                 cast=2,owned=[],prophecy=55)
        for i,players in sample_players(1):
            p = players[0]
            s.update(stage=i,owned=list(p.cards),ranks=p.ranks,team=p.team,t=(b.STAGES[i][2]+2)%3,
                     captain=None,pos=list(b.DEFAULT),aim=[-1]*3,recommendations=0,suggestions={})
            s['estate']['stock'] = [48]*3
            c.recommend(s,None,False)
            self.assertTrue(c.deploy(s,None)['win'],i)
        self.assertEqual(s['points'],sum(map(c.reward_for,range(200))))
        self.assertEqual(len(s['scenes']),400)
        self.assertEqual(s['level'],200)

    @tag('slow')
    def test_statistics(self):
        from django.core.management import call_command
        call_command('evaluate_samguk_battle',compare='v7')
