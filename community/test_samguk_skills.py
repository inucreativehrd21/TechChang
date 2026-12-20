"""Skill rule regressions. No campaign records or network required."""
from django.test import SimpleTestCase, override_settings
from . import samguk_campaign as campaign
from .samguk_campaign_battle import OFFICERS, fight, siege, v9_scales
from .samguk_skills import KITS
from .samguk import GameError


def plan(team):
    return dict(team=team, captain=None, leader=0, policy='now', t=2,
                pos=[0,2,4], aim=[-1]*3)


@override_settings(GAME_CONTROLS_USE_DB=False, SAMGUK_SKILLS_V9=True)
class SkillTests(SimpleTestCase):
    def test_registry(self):
        self.assertEqual(set(KITS), {k for k,g in OFFICERS.items() if g['tier']>=3})
        self.assertEqual(len(KITS),97)
        self.assertEqual(len({kit[:2] for kit in KITS.values()}),97)
        self.assertEqual(len(v9_scales()),200)
        self.assertTrue(all(x>0 for x in v9_scales()))
        self.assertEqual(campaign.engine(),9)

    def test_slot_and_policy(self):
        state=dict(estate={})
        for invalid in (None, [-2,'now'],[True,'now'],[3,'now'],[0,'later'],{}):
            with self.assertRaises(GameError):
                campaign.command(state,'skill',invalid,None,None,None)
        campaign.command(state,'skill',[2,'wait'],None,None,None)
        self.assertEqual((state['leader'],state['policy']),(2,'wait'))

    def check_report(self,a):
        leaders=a['leaders']
        hp=a['frames'][0]['hp'].copy()
        fired=set()
        for turn,frame in enumerate(a['frames'][1:],1):
            for hit in frame['hits']:
                src,dst=hit['src'],hit['dst']
                self.assertGreaterEqual(hit['damage'],0)
                hp[dst]=max(0,hp[dst]-hit['damage'])
                if 'skill' in hit:
                    self.assertIn(src,leaders)
                    self.assertNotIn(src,fired)
                    self.assertGreaterEqual(turn,3)
                    self.assertEqual(a['frames'][turn-1]['energy'][src],100)
                    self.assertEqual(frame['energy'][src],-1)
                    fired.add(src)
            self.assertEqual(frame['hp'],hp)
            self.assertTrue(all(e in (-1,0,50,100) for e in frame['energy']))
        return fired

    def test_every_active(self):
        # Scale a regular mission so the first slot survives to act three times.
        for key in KITS:
            others=[k for k in ('guanyu','caoren','zhaoyun') if k!=key]
            team=[key,*others[:2]]
            with self.subTest(key=key):
                result=fight(20,team,2,[4,0,2],leader=0,scale=500,engine=9)
                self.assertIn(0,self.check_report(result))
                self.assertEqual(result,fight(20,team,2,[4,0,2],leader=0,scale=500,engine=9))

    def test_retaliation_and_multi_hit(self):
        a=fight(20,['zhurong','caoren','guanyu'],2,[4,0,2],leader=0,scale=500,engine=9)
        self.check_report(a)
        self.assertEqual([f['energy'][0] for f in a['frames'][:4]],[0,50,100,-1])
        knives=[h for h in a['frames'][3]['hits'] if h.get('pattern')=='비도']
        self.assertEqual(len(knives),3)
        self.assertEqual(sum('skill' in h for h in knives),1)

    def test_siege_and_old_replays(self):
        left=plan(['caoren','simayi','guanyu'])
        right=plan(['zhurong','zhaoyun','lubu'])
        right.update(leader=1,policy='wait')
        report=siege(left,right,0,engine=9)
        self.assertEqual(report['leaders'],[0,4])
        self.check_report(report)
        for version in (7,8):
            old=siege(left,right,0,engine=version)
            self.assertNotIn('leaders',old)
            self.assertNotIn('energy',old['frames'][0])

    def test_no_skills_on_duel_only(self):
        side=dict(title='fixture',enemy=['lubu','guanyu','caocao'],rival=2,
                  id='test',mission=('duel',0,'duel'))
        a=fight(0,['zhurong','caoren','jiangwei'],1,engine=9,side=side)
        self.assertEqual(len(a['frames']),1)
        self.assertFalse(self.check_report(a))
