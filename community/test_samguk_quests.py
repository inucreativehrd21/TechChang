"""인연 의뢰: 스물일곱 장수의 의뢰가 끝까지 이어지는지 봐요. 싸움은 그대로 하고 승패만 이긴 것으로 정해요."""
from unittest.mock import patch

from django.test import SimpleTestCase

from . import samguk_campaign_battle as battle, samguk_estate as estate, samguk_quests as quests
from .samguk import GameError
from .samguk_legends import HIDDEN, SERIES
from .samguk_story import EPISODES


def ready():
    """모든 객잔 장수와 6단계 건물을 갖춘 사람"""
    e = estate.fresh(0)
    e.update(b=[dict(i=i, k=k, x=0, y=0, l=6, s=0, at=0) for i, k in enumerate(('hall', 'farm', 'store', *estate.CAMPS), 1)], gov=['caocao', None])
    return dict(level=0, team=['guanyu', 'caocao', 'zhaoyun'], owned=[c for c in battle.OFFICERS if c not in HIDDEN], recruits={}, points=10000,
                logs=[], estate=e, day='0', prophecy=20, types=[0, 1, 2], men=[1000]*3, t=2, captain=None, exp={}, limits={}, stars={})


def won(fight):
    return lambda *a, **k: dict(fight(*a, **k), win=True)


class QuestTests(SimpleTestCase):
    def play(self, s, key, task, attempt):
        """지금 단계에 맞는 일을 한 번 해요."""
        if 'rumors' in task:
            return quests.action(s, 'rumor', key)
        if 'side' in task:
            chief = dict(yisunsin='ganning', musashi='lubu').get(key, 'caocao')
            s.update(team=[chief, 'guanyu', 'zhaoyun'], captain=chief, day=str(attempt))
            result = quests.action(s, 'side', key)
            self.assertTrue(result['side'].startswith(f'side:{key}:'))
            self.assertEqual(result['battle']['report']['lost'], 0)
            return
        # 전역에서 이긴 전투 하나를 흘려보내 조건을 채워요.
        n = next(i for i, e in enumerate(EPISODES) if e['mission'] == task.get('mission', 'STANDARD')
                 and i//10+1 == task.get('chapter', i//10+1) and i >= 2)
        n = max(n, task.get('first', 0))
        if task.get('finals'):
            n = attempt*10+9
        if task.get('survive'):
            n = 199
        if task.get('prophecy'):
            n = s['prophecy']
        chief = {'navy': 'ganning', 'cavalry': 'machao'}.get(task.get('skill'), 'guanyu')
        quests.advance(s, dict(stage=n, win=True, ids=[chief, task.get('include', 'caocao'), 'zhaoyun'], open=0, caps=[0, 0],
                               types=[battle.BOW]*3, left=[1]*6, tactic=task.get('tactic', attempt % 3)))

    def test_every_request_can_be_finished(self):
        s = ready()
        quests.advance(s)
        self.assertEqual(set(HIDDEN), {k for request in quests.catalog().values() for k in request['codes']})
        self.assertEqual(set(quests.QUESTS), set(SERIES))
        for _ in range(200):
            s['level'] += 1
            quests.advance(s)
        with patch.object(battle, 'war', won(battle.war)), patch.object(battle, 'duel', won(battle.duel)):
            for key in quests.QUESTS:
                with self.subTest(key=key):
                    row = s['legends'][key]
                    for attempt in range(160):
                        quests.advance(s)
                        if row['done']:
                            break
                        self.play(s, key, quests.QUESTS[key][row['step']], attempt)
                    self.assertTrue(row['done'], row)
                    before = s['points']
                    quests.action(s, 'legend', key)
                    self.assertEqual(before-s['points'], quests.cost(key))
                    self.assertTrue(set(SERIES[key]['grants']) <= set(s['owned']))
                    with self.assertRaises(GameError):
                        quests.action(s, 'legend', key)
        self.assertTrue(set(HIDDEN) <= set(s['owned']))

    def test_consecutive_battles_carry_soldiers_and_restart_after_a_loss(self):
        s = dict(ready(), level=200)
        quests.advance(s)
        row = s['legends']['kimyusin']
        while 'side' not in quests.QUESTS['kimyusin'][row['step']]:
            row['step'] += 1
        real = battle.war
        with patch.object(battle, 'war', won(battle.war)):
            quests.action(s, 'side', 'kimyusin')
        self.assertEqual((row['progress']['count'], len(row['progress']['hp'])), (1, 3))
        with self.assertRaisesRegex(GameError, '같은 장수'):
            quests.action(dict(s, team=s['team'][::-1]), 'side', 'kimyusin')
        with patch.object(battle, 'war', lambda *a, **k: dict(real(*a, **k), win=False)):
            quests.action(s, 'side', 'kimyusin')
        self.assertEqual(row['progress'], {})
