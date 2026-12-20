"""Seeded player progression shared by tuning and release checks."""
from random import Random
from . import samguk_campaign as campaign
from .samguk_campaign_battle import OFFICERS, STAGES, START, fight
from .samguk_story import EPISODES
from .samguk_strategy import ORDERS, preset


def band(stage):
    return {'STANDARD': (.55,.80), 'LAST': (.25,.45)}.get(EPISODES[stage]['mission'], (.45,.70))


def power(k, ranks):
    g = OFFICERS[k]
    return 2*g['lead'] + g['war'] + g['intl'] + .5*g['pol'] + g['tier']*6 + 10*ranks.get(k,0)


class Player:
    def __init__(self, seed):
        self.rng = Random(seed)
        self.day = 0
        self.points = self.count = 0
        self.cards = dict.fromkeys(START, 1)
        self.ranks = {}
        self.team = START.copy()
        self.estate = dict(level=[1]*5, stock=[36,36,36,30], clock=[0]*4)

    def advance(self, stage):
        self.points += campaign.reward_for(stage)
        if stage % 10 == 9:
            self.day += 1
            self.points += 160
        self.recruit(first=stage==0)

    def recruit(self, first=False):
        while self.points >= 100:
            self.points -= 100
            tier = self.rng.choices([1,2,3,4], [50,35,12,3])[0]
            code = 'luzhi' if first else 'guanyu' if self.count >= 29 else self.rng.choice(campaign.POOL[tier])
            if not first:
                self.count = 0 if code == 'guanyu' else self.count+1
            first = False
            self.cards[code] = self.cards.get(code,0)+1
            cost = OFFICERS[code]['tier'] + self.ranks.get(code,0)
            if cost <= 5 and self.cards[code] > cost:
                self.cards[code] -= cost
                self.ranks[code] = self.ranks.get(code,0)+1
        self.team = sorted(self.cards, key=lambda k: power(k,self.ranks), reverse=True)[:3]
        self.rng.shuffle(self.team)


def auto(stage, player, engine=8, **kwargs):
    pos, aim, cast = preset(next(iter(ORDERS[stage]), ()))
    return fight(stage, player.team, (STAGES[stage][2]+2)%3, pos, aim, cast=cast,
                 ranks=player.ranks, engine=engine, **kwargs)


def sample_players(size, seed=1841216):
    players = [Player(seed+i) for i in range(size)]
    for stage in range(len(STAGES)):
        yield stage, players
        for p in players:
            p.advance(stage)
