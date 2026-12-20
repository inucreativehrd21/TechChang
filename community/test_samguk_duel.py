from django.test import SimpleTestCase
from .samguk_duel import mounted, NAMES, volley, story_guard
from .samguk_campaign_battle import fight, siege


def duel(a,b,seed):
    return mounted(dict(pair=[0,3]),[[800]*3]*2,[a,b],seed)


class DuelTests(SimpleTestCase):
    def test_story_guard_only_reduces_early_excess_including_chains(self):
        self.assertEqual([story_guard(i) for i in (19,20,29,199)], [0,45,65,65])
        saw_chain=False
        for seed in range(100):
            args=(dict(pair=[0,3]),[[800]*3]*2,['쾌연환',None],seed)
            normal=mounted(*args)
            boss=mounted(*args,guard=65)
            for turn,row in enumerate(boss['exchanges']):
                total=0
                for hit in row['strikes']:
                    absorbed=hit.get('guarded',0)
                    raw=hit['damage']+absorbed
                    if hit['src'] or turn>=2:
                        self.assertEqual(absorbed,0)
                    else:
                        self.assertEqual(absorbed,round(min(raw,max(0,total+raw-42))*.65))
                        saw_chain |= bool(total and absorbed)
                        total+=raw
            self.assertGreaterEqual(boss['exchanges'][0]['health'][1],normal['exchanges'][0]['health'][1])
        self.assertTrue(saw_chain)

    def test_every_matchup(self):
        for i,a in enumerate(NAMES):
            for j,b in enumerate(NAMES):
                seed=i*13+j
                result=duel(a,b,seed)
                self.assertEqual(result,duel(a,b,seed))
                self.assertLessEqual(len(result['exchanges']),8)
                for row in result['exchanges']:
                    self.assertTrue(all(0<=n<=100 for n in row['health']))
                    for hit in row['strikes']:
                        if '방호술' in hit['tags']:
                            self.assertEqual(hit['damage'],0)

    def test_volley_and_seal(self):
        for skill,expected in [('기원궁',[920,1000,1000]),('쌍두혈',[880,1000,1000]),
                               ('유성전',[840,1000,1000]),('비도선격',[968]*3)]:
            results=[duel(skill,'폐월참',n) for n in range(100)]
            shot=next(a for a in results if a['shots'])
            self.assertTrue(all(not a['shots'] for a in results if [1,'폐월참'] in a['opening']))
            hp=[1000]*6
            volley(shot,hp,[])
            self.assertEqual(hp[3:],expected)
            self.assertEqual(hp[:3],[1000]*3)

    def test_critical_finish_and_survival(self):
        cases=[duel('옥룡참','강시대법',n) for n in range(250)]
        self.assertTrue(any(len(a['exchanges'])>3 for a in cases))
        self.assertTrue(any(r['health'][1]==0 and not a['fallen'][1] for a in cases for r in a['exchanges']))
        finish=[a for a in cases if '옥룡참' in a['exchanges'][-1]['strikes'][-1]['tags']
                and a['health'][1]==0]
        self.assertTrue(finish)
        self.assertTrue(all(a['fallen'][1] for a in finish))

    def test_chain(self):
        rows=[duel('쾌연환',None,i)['exchanges'][0] for i in range(100)]
        self.assertTrue(any([h['src'] for h in r['strikes']][:2]==[0,0] for r in rows))

    def test_gear_only_on_representative(self):
        team=['guanyu','zhurong','caoren']
        kwargs=dict(engine=9,gear={'zhurong':'비도선격'},duel_seed=10)
        plain=fight(20,team,1,captain=0,**kwargs)['duel']
        equipped=fight(20,team,1,captain=1,**kwargs)['duel']
        self.assertIsNone(plain['gear'][0])
        self.assertEqual(equipped['gear'][0],'비도선격')
        self.assertEqual(plain['gear'][1],equipped['gear'][1])
        plan=dict(team=team,aim=[-1]*3,t=1,pos=[0,2,4],captain='zhurong',duelGear=kwargs['gear'])
        other=dict(plan,duelGear={'zhurong':'경기공'})
        self.assertEqual(siege(plan,other,0,engine=9)['duel']['gear'],['비도선격','경기공'])
        self.assertNotIn('health',siege(plan,other,0,engine=8)['duel'])
