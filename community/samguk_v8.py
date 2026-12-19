"""Damage calculation for a single hit. Keep rounding at the point of impact."""


def soldiers(g):
    return 1000 + 5*g['lead'] + 40*g.get('rank', 0)


def strike(g, target, role, opposing_role, own, other, turn, front, ratio, skill,
           aid, morale, fury, penalty):
    weight = {'창병': .8, '방패병': .7, '궁병': .5}[role] - .2*(own == 1)
    offense = max(g['war'], g['intl']) if skill else weight*g['war'] + (1-weight)*g['intl']
    floor = .45 + g['pol']/500
    command = .85 + g['lead']/333
    stamina = floor + (1-floor)*ratio
    base = (120 + 4*offense)*command*stamina
    guard = 15 if opposing_role == '방패병' else -10 if opposing_role == '궁병' else 0
    block = 15 + target['lead']/5 if other == 2 and front and turn <= 2 else 0
    defense = .30*target['lead'] + .15*target['pol'] + guard + block
    gap = g['intl'] - target['intl']
    pierce = min(.5, max(0, gap/100))
    counter = 1 if own < 0 or own == other else 1.15 if (own+1)%3 == other else .92
    spec = 1 if own < 0 else 1.08 if own == g['spec'] else .98
    corps = 1.10 if role == '창병' and turn <= 2 else 1.12 if role == '궁병' and turn >= 3 else 1
    rush = (1.10 + g['war']/1000 if turn == 1 else 1.05 if turn == 2 else 1) if own == 0 else 1
    factors = dict(방어=100/(100+defense*(1-pierce)), 상성=counter, 특화=spec, 병종=corps,
                   돌파=rush, 교란=penalty, 지원=1-aid/100, 사기=1.06 if morale else 1,
                   분노=1.1 if fury else 1, 전법=1.35+g['tier']*.05 if skill else 1)
    if 'doctrine' in g:
        posture, tactic, advantage = siege_factor(g,target,own,other)
        factors.update(편성=posture, 진형=tactic, 상성=advantage, 보급=1+(g['pol']-65)*.0012)
        if skill and turn == 1:
            factors['전법'] *= .90
    damage = base
    for factor in factors.values():
        damage *= factor
    hit = dict(base=round(base), damage=max(1, round(damage)),
               factors={k: round(v, 3) for k,v in factors.items() if v != 1})
    if own == 1 and turn in (2,4) and gap >= -10:
        hit['debuff'] = max(.75, .9-gap/500)
    if skill:
        hit.update(skill=skill, magic=g['intl'] > g['war'])
    return hit


def siege_unit(g):
    # Normalize equipment in the fort arena. Supplies reinforce the garrison.
    stats = ('lead','war','intl','pol')
    peak = max(stats, key=g.get)
    kind = stats.index(peak) if g[peak]-min(g[k] for k in stats)>=15 else 4
    return dict(g, doctrine=kind, lead=65+.145*(g['lead']-65),
                war=65+.306*(g['war']-65), intl=65+.212*(g['intl']-65))


def siege_factor(g, target, own, other):
    matchup = (target['doctrine']-g['doctrine'])%5
    doctrine = 1.09 if matchup==1 else .92 if matchup==4 else 1
    tactic = (1.008,1.091,.925)[own]
    advantage = 1 if own==other else 1.02 if (own+1)%3==other else .98
    return doctrine, tactic, advantage
