from django.test import SimpleTestCase
from . import samguk_campaign as c, samguk_quests as q, samguk_campaign_battle as b
from .samguk import GameError
from .samguk_legends import HIDDEN, SERIES
from .samguk_story import EPISODES


def initial():
    return dict(level=0,team=['guanyu','caocao','zhaoyun'],owned=list(set(b.OFFICERS)-set(HIDDEN)),
                recruits={},points=10000,logs=[],estate=dict(level=[6]*5,governors=['caocao']),
                day='0',prophecy=20,pos=[0,2,4],t=2,aim=[-1]*3,captain=None)


class QuestTests(SimpleTestCase):
    def test_no_lottery(self):
        s = dict(initial(),count=0,first=False,target='guanyu',stamps=5,points=1000000,history=[])
        for _ in range(10000):
            self.assertNotIn(c.obtain(s,None)['code'],HIDDEN)
        for key in HIDDEN:
            self.assertNotIn(key,c.POOL[4])
            with self.assertRaises(GameError):
                c.obtain(s,key)

    def test_all_requests(self):
        s = initial()
        q.advance(s)
        self.assertEqual(set(HIDDEN),{k for request in q.catalog().values() for k in request['codes']})
        for n in range(200):
            s['level'] += 1
            q.advance(s)
        for key in ['yuji','simahui','huangyueying','zuoci','guanlu','huatuo','menghuo','zhurong',
                    'eulpaso','dongcheon','milu','seokuro','goi','himiko','eulji','yangmanchun',
                    'gyebaek','kimyusin','gwanggaeto','gangamchan','yisunsin','musashi','yoshitsune',
                    'kenshin','shingen','yukimura']:
            with self.subTest(key=key):
                for attempt in range(160):
                    q.advance(s)
                    row = s['legends'][key]
                    if row['done']:
                        break
                    task = q.QUESTS[key][row['step']]
                    if 'rumors' in task:
                        q.action(s,'rumor',key,8)
                    elif 'side' in task:
                        s.update(team=['caocao','guanyu','zhaoyun'],captain='caocao',day=str(attempt),
                                 pos=[0,2,4],aim=[0]*3,t=2,cast=1)
                        if key=='yisunsin':
                            s.update(team=['ganning','guanyu','zhaoyun'],captain='ganning')
                        if key=='musashi':
                            s.update(team=['lubu','guanyu','caocao'],captain='lubu')
                        result = q.action(s,'side',key,8)
                        self.assertTrue(result['win'],key)
                        self.assertTrue(s['logs'][0]['side'].startswith('side:'+key+':'))
                    else:
                        # Feed a resolved main-story victory to exercise the event predicates.
                        n = next(i for i,e in enumerate(EPISODES) if e['mission']==task.get('mission','STANDARD')
                                 and i//10+1==task.get('chapter',i//10+1) and i>=2)
                        n = max(n,task.get('first',0))
                        if task.get('finals'):
                            n = attempt*10+9
                        if task.get('survive'):
                            n = 199
                        if task.get('prophecy'):
                            n = s['prophecy']
                        chief = {'navy':'ganning','cavalry':'machao'}.get(task.get('skill'),'guanyu')
                        a = dict(stage=n,win=True,ids=[chief,task.get('include','caocao'),'zhaoyun'],
                                 duel=dict(winner=0,pair=[0,3]),roles=['궁병']*3,
                                 tactic=task.get('tactic',attempt%3),frames=[dict(hp=[1]*6)])
                        q.advance(s,a)
                self.assertTrue(row['done'],(key,row))
                before = s['points']
                q.action(s,'legend',key,8)
                self.assertEqual(before-s['points'],q.cost(key))
                self.assertTrue(set(SERIES[key]['grants'])<=set(s['owned']))
                with self.assertRaises(GameError):
                    q.action(s,'legend',key,8)
        self.assertTrue(set(HIDDEN)<=set(s['owned']))
