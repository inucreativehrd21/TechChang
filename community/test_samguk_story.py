from unittest import TestCase
from .samguk_story import BANDITS, CHAPTERS, DIRECTORY, EPISODES, MAPS, RULES, battlefield
from .samguk_campaign_battle import FOES, OFFICERS, PLACES, STAGES


class StoryTests(TestCase):
    def test_chapters(self):
        self.assertEqual(len(CHAPTERS),20)
        self.assertEqual(len(EPISODES),len(STAGES))
        self.assertEqual(len(set(e['title'] for e in EPISODES)),200)
        for n,ch in enumerate(CHAPTERS,1):
            self.assertTrue((DIRECTORY/f'ch{n:02}.json').is_file())
            self.assertEqual(ch['chapter'],n)
            self.assertEqual(len(ch['episodes']),10)
            self.assertNotRegex(ch['title'],r'[<>&]')
            for j,e in enumerate(ch['episodes'],1):
                with self.subTest(stage=e['id']):
                    self.assertEqual(e['id'],f'{n}-{j}')
                    self.assertEqual(j==10,e['mission']=='LAST')
                    self.assertIn(e['mission'],RULES)
                    self.assertIn(e['style'],range(4))
                    self.assertIn(e['rival'],range(-1,3))
                    self.assertEqual(len(e['enemy']),3)
                    if 'duelist' in e:
                        self.assertIn(e['duelist'],range(3))
                        self.assertTrue(e['enemy'][e['duelist']])
                    for unit in e['enemy']:
                        if isinstance(unit,dict):
                            self.assertIn(unit['base'],OFFICERS)
                            self.assertNotRegex(unit['banner'],r'[<>&]')
                            self.assertLessEqual(len(unit['banner']),10)
                        elif n>2 or unit:
                            self.assertIn(unit,OFFICERS)
                    for text in ('title','setting','narration'):
                        self.assertNotRegex(e[text],r'[<>&]')
                    if n>2:
                        self.assertRegex(e['setting'],r'^\d{3}년')
                        self.assertLessEqual(len(e['narration']),130)
                    for part,maximum in [('before',3),('win',2),('loss',1)]:
                        self.assertTrue(1<=len(e[part])<=maximum)
                        for line in e[part]:
                            self.assertIn(line[0],OFFICERS)
                            self.assertNotRegex(line[1],r'[<>&]')
                            self.assertLessEqual(len(line[1]),70)
                            self.assertIn(len(line),(2,3))
                            if len(line)==3:
                                self.assertIn(line[2],('회상','서신'))

    def test_battlefields_and_bandits(self):
        self.assertEqual(len(MAPS), len(CHAPTERS))
        self.assertEqual({place for row in MAPS for place in row.split()}, set(PLACES))
        self.assertEqual([battlefield(n) for n in (9, 119, 159)], ['wuzhang', 'hulao', 'fancheng'])
        self.assertEqual(sum(code.startswith('npc_bandit') for code in FOES), len(BANDITS))
        self.assertTrue(all(foe['rig'] in OFFICERS for foe in FOES.values()))
