"""Story orders. Each route is a conjunction of requirements visible before battle."""
from .samguk_story import EPISODES


def routes(stage):
    if stage < 20:
        return ()
    chapter, index = divmod(stage, 10)
    mission = EPISODES[stage]['mission']
    flank = 'left' if (chapter + index) % 2 else 'right'
    timing = ('early', 'middle', 'late')[(chapter + index) % 3]
    if mission == 'LAST':
        return (('counter', 'wings', 'split', 'middle'), ('front2', flank, 'early'))
    if mission == 'VANGUARD':
        return (('counter', 'left', 'early'), ('front2', 'allLeft', 'middle'))
    if mission == 'HOLD':
        return (('counter', 'rear2', timing), ('front2', 'split', 'early'))
    if mission == 'ESCORT':
        return (('counter', 'guard', timing), ('rear2', flank, 'middle'))
    if mission == 'CHASE':
        return (('counter', 'front2', 'early'), ('rear2', 'allLeft', 'middle'))
    formation = ('wings', 'rear2', 'front2', 'guard')[(chapter + index) % 4]
    return (('counter', formation, timing), (flank, 'early' if timing != 'early' else 'late'))


ORDERS = tuple(routes(i) for i in range(len(EPISODES)))


def permits(routes, tactic, rival, pos, aim, cast, engine=8):
    if not routes:
        return True
    front = sum(p < 3 for p in pos)
    checks = dict(counter=(tactic+1)%3 == rival, wings=0 in pos and 2 in pos,
                  rear2=front<=1, front2=front>=2, guard=4 in pos and front>=1,
                  early=cast==1, middle=cast==2, late=cast==3,
                  left=aim.count(0)>=2, right=aim.count(2)>=2, allLeft=aim.count(0)==3,
                  split=0 in aim and 2 in aim)
    if engine == 9:
        checks.update(early=True,middle=True,late=True)
    return any(all(checks[key] for key in route) for route in routes)


def preset(route):
    pos = [0,3,5] if 'rear2' in route else [0,2,4]
    aim = ([0]*3 if 'allLeft' in route else [0,-1,0] if 'left' in route else
           [-1,2,2] if 'right' in route else [0,2,-1] if 'split' in route else [-1]*3)
    return pos, aim, 1 if 'early' in route else 3 if 'late' in route else 2
