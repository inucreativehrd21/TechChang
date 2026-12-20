"""Deterministic campaign simulation. Replay frames never depend on current game state."""
from pathlib import Path
import json
from functools import lru_cache
from dataclasses import asdict

from .samguk_data import GENERALS
from .samguk_legends import HIDDEN
from .samguk_story import (CHAPTERS, DUELISTS, EPISODES, MISSIONS, RAID_STAGE, SCALES,
                           STYLES, load_stages)
from .samguk_skills import Skills, KITS
from . import samguk_duel as duels
from .samguk_v8 import soldiers, strike, siege_unit
from .samguk_strategy import ORDERS, permits

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def v9_scales():
    return json.loads(Path(__file__).with_name('samguk_v9_scales.json').read_text())

TACTICS = ['돌파', '교란', '수비']
MATCH, MISMATCH = 8, -2
SPECIALTY = {s: i for i, skills in enumerate([
    'charge cavalry navy', 'ambush fire divine fame', 'guard fortify supply virtue archery'
]) for s in skills.split()}
PORTRAIT_DIR = ROOT / 'static/samguk/officer'


def portrait_art(g):
    if (PORTRAIT_DIR / f'{g.code}.webp').is_file():
        return g.code
    if not g.female:
        kind = 'martial' if g.war >= max(g.intl, g.pol) else 'civil'
        art = f'_campaign_{g.group}_{kind}'
        if (PORTRAIT_DIR / f'{art}.webp').is_file():
            return art
    return f'_common_{g.group}_{"f" if g.female else "m"}'


# Names evoke events, epithets and literary motifs. Effects are game rules.
ARTS = {
    'caocao': '관도기습', 'simayi': '고평릉의 계책', 'zhangliao': '합비돌격',
    'guojia': '십승십패', 'xunyu': '왕좌지재', 'xiahoudun': '발시담정',
    'xiahouyuan': '천리질주', 'caoren': '번성철벽', 'xuhuang': '장구직입',
    'zhanghe': '교변의 진', 'dianwei': '쌍극난무', 'xuchu': '호치분격',
    'xunyou': '십이기책', 'jiaxu': '가후의 모략', 'dengai': '음평기습',
    'zhonghui': '검각진군', 'chengyu': '연주사수', 'pangde': '백마결사',
    'caopi': '건안의 검', 'simashi': '철군정진', 'haozhao': '진창철벽',
    'liubei': '도원의 맹세', 'guanyu': '청룡언월', 'zhangfei': '장판교의 포효',
    'zhaoyun': '장판단기', 'zhugeliang': '팔진도', 'machao': '서량돌격',
    'huangzhong': '정군산 일시', 'pangtong': '연환계', 'fazheng': '한중기책',
    'jiangwei': '북벌의 뜻', 'weiyan': '자오곡기습', 'xushu': '파진지계',
    'madai': '서량복병', 'guanping': '번성돌파', 'yanyan': '불굴의 절개',
    'wangping': '한중방진', 'sunjian': '강동맹호', 'sunce': '소패왕의 기세',
    'sunquan': '강동결단', 'zhouyu': '적벽화공', 'luxun': '이릉화계',
    'lumeng': '백의도강', 'ganning': '백기야습', 'taishici': '신궁연사',
    'lusu': '강동대계', 'huanggai': '고육계', 'lukang': '서릉방위',
    'zhoutai': '결사호위', 'chengpu': '강동선봉', 'xusheng': '의성계',
    'dingfeng': '설중단병', 'zhugeke': '동흥의 진', 'lubu': '방천무쌍',
    'yuanshao': '사세삼공', 'dongzhuo': '서량철기', 'zhangjiao': '황천당립',
    'diaochan': '이간계', 'chengong': '하비기책', 'yanliang': '백마돌격',
    'wenchou': '연진강습', 'gongsunzan': '백마의종', 'gaoshun': '함진영',
    'mateng': '양주기병', 'tianfeng': '지구지계', 'jushou': '하북장계',
    'huaxiong': '관문맹격', 'xurong': '변수매복', 'zhangren': '낙봉파복병',
    'huangfusong': '장사화공',
}


def signature(g):
    if g.tier < 3:
        return ''
    return ARTS.get(g.code, g.name + '의 결단')


OFFICERS = {}
ARTS.update(dict(zip(HIDDEN, [
    '칠종칠금','비도난무','마비산','수경의 천거','목우유마','변화의 술','천문점복','부수의 도',
    '환도성 결사','목숨의 맹세','거짓 항복','진대법','우로의 진격','율령반포','귀도의 신탁',
    '살수대첩','안시성 수성','황산벌 결사','삼국일통','사방정벌','귀주대첩','학익진',
    '이천일류','절벽의 역습','차가리의 진','풍림화산','최후의 돌격',
], strict=True)))
for g in [*GENERALS, *HIDDEN.values()]:
    OFFICERS[g.code] = dict(asdict(g), art=portrait_art(g), spec=SPECIALTY[g.skill], hp=100+g.lead,
                            damage=20+g.war//4+g.intl//10, artName=signature(g))
START = ['liaohua','zhoucang','jianyong']
for number, code in enumerate(HIDDEN, len(GENERALS)+1):
    OFFICERS[code].update(hidden=True, acquire='legend', no=number)
for officer in OFFICERS.values():
    officer['fortHp'] = round(soldiers(siege_unit(officer)))

STAGES, FOES = load_stages(OFFICERS)


def stand_in(key):
    return 'npc_sub_' + key


UNITS = {**OFFICERS, **FOES}

DEFAULT = (0,2,4)

MORALE = 6
# Each opponent favours a different contest. Shown before choosing the captain.
CONTESTS = [
    ('기세', ((9,1,0),(7,2,1),(9,0,1))),
    ('지휘', ((3,6,1),(1,7,2),(3,5,2))),
    ('수싸움', ((0,1,9),(2,2,6),(0,2,8))),
    ('임기응변', ((7,2,1),(1,2,7),(2,6,2))),
]
STATS = ('war','lead','intl')


BONDS = [
    ('의병의 스승', ['liaohua','zhoucang','jianyong','luzhi'], 40),
    ('도원결의', ['liubei','guanyu','zhangfei'], 200),
    ('오호대장군', ['guanyu','zhangfei','zhaoyun','machao','huangzhong'], 300),
    ('강동의 계승자', ['sunjian','sunce','sunquan'], 200),
    ('와룡봉추', ['zhugeliang','pangtong'], 150),
    ('위의 모사', ['xunyu','guojia','simayi'], 200),
    ('황건 토벌', ['huangfusong','zhujun','luzhi'], 120),
]


def client_rules():
    return dict(orders=ORDERS, chapters=[c['title'] for c in CHAPTERS], duelists=DUELISTS, raidStage=RAID_STAGE,
                missions=MISSIONS, bonds=BONDS, foes=FOES, styles=STYLES, contests=CONTESTS, morale=MORALE)


def score(g, weights):
    return sum(g[stat]*w for stat,w in zip(STATS,weights))


def opening_duel(units, captain, stage=0, defense=None):
    style = STYLES[stage]
    title, rounds = CONTESTS[style]
    if captain not in (-1,0,1,2):
        raise ValueError
    if defense is not None:
        rival = 3 + defense['team'].index(commander(defense))
    else:
        rival = 3 + DUELISTS[stage] if DUELISTS[stage] is not None else max((i for i in range(3,6) if units[i]), key=lambda i: units[i]['war'])
    enemy = [score(units[rival], weights) for weights in rounds]

    def rank(i):
        margins = [score(units[i], w)-v for w,v in zip(rounds,enemy)]
        return (sum((m>0)-(m<0) for m in margins), sum(margins))

    pair = [max(range(3), key=rank) if captain == -1 else captain, rival]
    points = [0,0]
    exchanges = []
    for i, weights in enumerate(rounds):
        values = [score(units[pair[0]], weights), enemy[i]]
        winner = None if values[0]==values[1] else int(values[1]>values[0])
        if winner is not None:
            points[winner] += 1
        exchanges.append(dict(title=('기선','경합','결판')[i], values=values,
                              winner=winner, points=points.copy()))
        if 2 in points:
            break
    winner = None if points[0]==points[1] else int(points[1]>points[0])
    return dict(pair=pair, exchanges=exchanges, winner=winner, points=points,
                style=title, buff=MORALE if winner is not None else 0)


def commander(plan):
    return plan['captain'] or max(plan['team'], key=lambda k: OFFICERS[k]['war'])


def corps_role(g, pos):
    if pos >= 3 or g['skill'] == 'archery':
        return '궁병'
    return '방패병' if g['spec'] == 2 else '창병'


def trained(g, ranks):
    if not g:
        return None
    level = ranks.get(g['code'], 0)
    tier = min(5, g['tier'] + level)
    name = g['artName'] or (g['name'] + '의 결단' if tier >= 3 else '')
    return dict(g, rank=level, hp=g['hp'] + level * 6, damage=g['damage'] + level * 2,
                artName=name, tier=tier)


def siege(attack, defense, style, *, tie_first=None, engine=7):
    """Both players choose their own officers. The first four duel styles rotate daily."""
    captain = attack['team'].index(commander(attack))
    result = fight(style, attack['team'], attack['t'], attack['pos'], attack['aim'],
                   captain, defense=defense, ranks=attack.get('ranks'), cast=attack.get('cast', 2),
                   tie_first=tie_first, engine=engine, leader=attack.get("leader",-1), policy=attack.get("policy","now"),
                   gear=attack.get('duelGear'),duel_seed=attack.get('duelSeed',0))
    result.update(siege=True, title='영지전', objective='10합 안에 수비대 격파')
    return result


def fight(stage, squad, tactic, positions=DEFAULT, aims=(-1,-1,-1), captain=-1, *, advise=False, support=0, defense=None, ranks=None, cast=2, tie_first=None,
          engine=7, scale=None, side=None, leader=-1, policy="now", skills="full",gear=None,duel_seed=0):
    if len(positions)!=3 or len(set(positions))!=3 or any(p not in range(6) for p in positions):
        raise ValueError
    if len(aims)!=3 or any(a not in (-1,0,2) for a in aims):
        raise ValueError
    layout = list(positions)+list(defense['pos'] if defense else DEFAULT)
    if not 0 <= stage < len(STAGES) or tactic not in range(3):
        raise ValueError
    if len(squad)!=3 or len(set(squad))!=3 or not all(k in OFFICERS for k in squad):
        raise ValueError
    name, enemy, rival = STAGES[stage]
    if side:
        name, enemy, rival = side['title'], side['enemy'], side['rival']
    if defense:
        rival = defense['t']
        ids = squad + defense['team']
    else:
        tactic = tactic if rival >= 0 else -1
        ids = squad + [stand_in(k) if k in squad and not side else k for k in enemy]
    enemy_ranks = (defense or {}).get('ranks', {})
    units = [trained(UNITS.get(k), (ranks or {}) if i < 3 else enemy_ranks)
             for i, k in enumerate(ids)]
    if side and side.get('intelligence'):
        units[3]['intl'] = side['intelligence']
    duel = opening_duel(units,captain,stage,defense)
    if engine==9:
        left,right=duel['pair']
        mine=(gear or {}).get(ids[left])
        theirs=(defense or {}).get('duelGear',{}).get(ids[right])
        if not defense and not side:
            theirs=duels.NAMES[stage%len(duels.NAMES)]
        rounds=CONTESTS[STYLES[stage]][1]
        ratings=[[score(units[k],w) for w in rounds] for k in (left,right)]
        guard=0 if defense or side else duels.story_guard(stage)
        duel=duels.mounted(duel,ratings,(mine,theirs),duel_seed,guard=guard)
    if engine >= 8 and defense:
        units = [siege_unit(g) for g in units]
    roles = [corps_role(g, layout[i]) if g else None for i,g in enumerate(units)]
    ranged = [role == '궁병' for role in roles]
    hp = [(soldiers(g) if engine >= 8 else g['hp']) if g else 0 for g in units]
    hp = [round(v) for v in hp]
    if scale is None:
        scale = EPISODES[stage].get('scale8', SCALES[stage]) if engine >= 8 else SCALES[stage]
        if engine==9 and not side and not defense:
            scale=v9_scales()[stage]
    if side:
        scale = side.get('enemy_scale', 100)
        hp[:3] = [v*side.get('start_hp', 100)//100 for v in hp[:3]]
    maximum = hp.copy()
    if side and side.get('carry') is not None:
        hp[:3] = [min(v, old) for v,old in zip(hp[:3],side['carry'])]
    penalties = {}
    if not defense:
        hp[3:] = [v * scale // 100 for v in hp[3:]]
    maximum[3:] = hp[3:]
    frames = [dict(hp=hp, hits=[])]
    mode, limit, objective = MISSIONS[stage]
    if side:
        mode, limit, objective = side['mission']
    if defense:
        mode, limit = 'siege', 10
        # Apply the same initiative rule regardless of who opened the encounter.
        speeds = [sum(g['lead'] + g['intl'] for g in side) for side in (units[:3], units[3:])]
        if speeds[0] != speeds[1]:
            first = int(speeds[1] > speeds[0])
        elif tactic != rival:
            first = int((rival+1)%3 == tactic)
        else:
            first = stage % 2 if tie_first is None else tie_first
    system = None
    if engine == 9:
        system = Skills(units,layout,roles,duel,maximum,(leader,(defense or {}).get('leader',-1)),
                        (policy,(defense or {}).get('policy','now')),limit,skills)
        frames[0].update(system.snapshot())
    for turn in range(1,limit+1):
        hits = []
        retaliated = set()
        contacts = [0]*6
        after = hp.copy()
        if turn==1 and duel.get('shots'):
            duels.volley(duel,after,hits)
        # Siege sides exchange initiative each round. Hits are stored in impact order.
        reverse = defense and (first + turn - 1) % 2
        for i in ((3, 0, 4, 1, 5, 2) if reverse else (0, 3, 1, 4, 2, 5)):
            if not any(after[:3]) or not any(after[3:]):
                break
            if not after[i]:
                continue
            g = units[i]
            ours = i < 3
            own, other = (tactic,rival) if ours else (rival,tactic)
            # Prioritize the appropriate row, then the nearest column.
            aim = aims[i] if ours else defense['aim'][i-3] if defense else -1
            lane = aim if aim >= 0 else layout[i]%3
            bypass = own==1 and turn in (2,4)
            j = min((k for k in (range(3,6) if ours else range(3)) if after[k]),
                    key=lambda k: ((layout[k]>=3)!=bypass, abs(layout[k]%3-lane), layout[k]%3))
            if engine >= 8:
                if system:
                    j = system.target(i,j,after,turn)
                skill = g['artName'] if not system and turn == (cast if ours else (defense or {}).get('cast', 2)) else ''
                hit = strike(g, units[j], roles[i], roles[j], own, other, turn, layout[j]<3,
                             after[i]/maximum[i], skill, support if j<3 and turn<=2 else 0,
                             duel['winner']==i//3, not ours and mode=='boss' and
                             sum(bool(x) for x in after[3:])==1, penalties.get((turn,i), 1))
                contacts[j] += 1
                if defense and turn == 1 and contacts[j] >= 2:
                    # Converging on one target slows an opening charge.
                    hit['damage'] = max(1, round(hit['damage']*.80))
                    hit['factors']['밀집'] = .80
                if not ours and mode == 'hold' and not side and stage >= 20:
                    # Extra reserves alone cannot put pressure on a four-round defense.
                    multiplier = (scale/100)**.5
                    hit['damage'] = max(1, round(hit['damage']*multiplier))
                    hit['factors']['공세'] = round(multiplier,3)
                if system:
                    if 'debuff' in hit and not system.active:
                        system.weak[j]=min(hit['debuff'],system.weak[j])
                    system.resolve(i,j,hit,after,hits,own,other,retaliated)
                    continue
                if 'debuff' in hit:
                    penalties[turn+1,j] = min(hit['debuff'], penalties.get((turn+1,j), 1))
                hits.append(dict(hit, src=i, dst=j))
                after[j] = max(0, after[j]-hit['damage'])
                if other == 2 and layout[j]<3 and after[j] and j not in retaliated:
                    retaliated.add(j)
                    amount = max(1, round(hit['damage']*units[j]['lead']/400))
                    after[i] = max(0, after[i]-amount)
                    hits.append(dict(src=j, dst=i, damage=amount, retaliation=True))
                continue
            base = g['damage']
            counter = own>=0 and (own+1)%3 == other
            power = base*115//100 if counter else base
            delta = 0 if own<0 else MATCH if own==g['spec'] else MISMATCH
            adjusted = (power*(100+delta)+50)//100
            bonus = 10 if own==0 and turn==1 else 6 if own==1 and layout[j]>=3 else 0
            block = 12 if other==2 and own!=1 and turn<=2 and layout[j]<3 else 0
            # Spears gain momentum on contact, shields absorb, archers build up over time.
            corps = (5 if roles[i]=='창병' and turn<=2 else 6 if roles[i]=='궁병' and turn>=3 else 0)
            guard = 5 if roles[j]=='방패병' else 0
            aid = support if j<3 and turn<=2 else 0
            # Political skill sustains the supply line. Intelligence bypasses part of protection.
            supply = units[j]['pol'] // 25
            pierce = min(guard + block + supply, g['intl'] // 20)
            cast_turn = cast if ours else (defense or {}).get('cast', 2)
            skill = g['artName'] if turn == cast_turn else ''
            skill_power = 0
            if skill:
                skill_power = 5 + max(g['war'], g['intl']) // 12 + g['tier']
            unbuffed = max(1, adjusted+bonus+corps-guard-block-aid-supply+pierce+skill_power)
            morale = (unbuffed*duel['buff']+50)//100 if duel['winner']==i//3 else 0
            fury = (unbuffed+5)//10 if not ours and mode=='boss' and sum(bool(x) for x in after[3:])==1 else 0
            damage = unbuffed+morale+fury
            after[j] = max(0, after[j]-damage)
            hits.append(dict(src=i,dst=j,base=base,counter=power-base,spec=adjusted-power,
                             fury=fury,corps=corps,guard=guard,aid=aid, morale=morale,pct=delta,bonus=bonus,block=block,damage=damage))
            hits[-1].update(supply=supply, pierce=pierce, war=g['war']//4, strategy=g['intl']//10)
            if skill:
                hits[-1].update(skill=skill, skillPower=skill_power, magic=g['intl']>g['war'])
        if system:
            system.turn,system.hp,system.hits=turn,after,hits
            system.finish((mode=='head' and not after[3]) or (mode=='escort' and not after[duel['pair'][0]]))
        hp = after
        frames.append(dict(hp=hp,hits=hits))
        if system:
            frames[-1].update(system.snapshot())
        if (not any(hp[:3]) or not any(hp[3:]) or (mode=='head' and hp[3]==0)
                or (mode=='escort' and hp[duel['pair'][0]]==0)):
            break
    victory = any(hp[:3]) and (mode=='hold' or (mode=='head' and not hp[3]) or not any(hp[3:]))
    if mode=='escort' and not hp[duel['pair'][0]]:
        victory = False
    if mode == 'duel':
        victory = duel['winner'] == 0
    result = dict(stage=stage,title=name,ids=ids,tactic=tactic,rival=rival,frames=frames,
                win=victory,objective=objective,version=engine,layout=layout,aims=aims,
                duel=duel,ranged=ranged,roles=roles,support=support)
    if side:
        result.update(side=side['id'], stage=side['id'])
    if system:
        result.update(leaders=system.leaders, policy=policy)
    if engine >= 8 and not defense and not side and ORDERS[stage]:
        result['ordersMet'] = permits(ORDERS[stage], tactic, rival, positions, aims, cast, engine)
        result['win'] = victory and result['ordersMet']
    if advise:
        result['review'] = review(result, squad, positions, aims, captain, support, ranks, cast, engine, scale, leader, policy, skills,gear,duel_seed)
    return result


def review(a, squad, positions, aims, captain, support, ranks, cast, engine, scale, leader, policy, skills,gear,duel_seed):
    """Only propose changes verified against this exact line-up and mission."""
    frames = a['frames']
    turn = next((i for i,f in enumerate(frames) if i and min(f['hp'][:3])==0), len(frames)-1)
    if a['win']:
        turn = next((i for i,f in enumerate(frames) if i and any(
            x and not y for x,y in zip(frames[i-1]['hp'][3:], f['hp'][3:]))), turn)
    hits = frames[turn]['hits']
    targets = [h['dst'] for h in hits if (h['src']<3)==a['win']]
    target = max(targets, key=targets.count) if targets else None
    note = dict(turn=turn, focus=target, hits=targets.count(target))
    if a['win']:
        return note
    t = max(0,a['tactic'])
    variants = []
    for i in range(3):
        if i != t and a['rival'] >= 0:
            variants.append(('t',i,i,positions,aims,captain))
        if i != a['duel']['pair'][0]:
            variants.append(('captain',squad[i],t,positions,aims,i))
    for i in range(3):
        for lane in (-1,0,2):
            if lane != aims[i]:
                change = list(aims)
                change[i] = lane
                variants.append(('aim',change,t,positions,change,captain))
        for slot in range(6):
            if slot not in positions:
                change = list(positions)
                change[i] = slot
                variants.append(('pos',change,t,change,aims,captain))
    for key,value,order,layout,lanes,chief in variants:
        alt = fight(a['stage'], squad, order, layout, lanes, chief, support=support, ranks=ranks, cast=cast, engine=engine, scale=scale, leader=leader, policy=policy, skills=skills,gear=gear,duel_seed=duel_seed)
        if alt['win']:
            note.update(key=key, value=value)
            break
    return note
