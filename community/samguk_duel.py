"""Server-owned duel training and reproducible mounted combat."""
from random import Random
import secrets

from .samguk import GameError


COST = 30
SKILLS = {
    '혼전참': '공격마다 15% 확률로 피해가 2배가 돼요.',
    '일격참': '공격마다 30% 확률로 피해가 1.5배가 돼요.',
    '기원궁': '개전 시 60% 확률로 적 대표 부대 병력의 8%를 깎아요.',
    '쌍두혈': '개전 시 40% 확률로 적 대표 부대 병력의 12%를 깎아요.',
    '유성전': '개전 시 30% 확률로 적 대표 부대 병력의 16%를 깎아요.',
    '경기공': '피격마다 50% 확률로 피해를 30% 줄여요.',
    '방호술': '피격마다 15% 확률로 공격을 막아요.',
    '폐월참': '개전 시 30% 확률로 상대 일기토 스킬을 봉인해요.',
    '비도선격': '개전 시 50% 확률로 모든 적 부대 병력의 3.2%를 깎아요.',
    '봉황술': '적장의 공격 또는 방어 중 하나를 무작위로 8% 낮춰요.',
    '옥룡참': '공격마다 22% 확률로 위력 120%로 쳐요. 이 타격으로 체력이 0이 되면 반드시 낙마해요.',
    '쾌연환': '매 합 21% 확률로 순서를 앞당겨 두 번 연속 공격해요.',
    '강시대법': '체력 0에도 낙마 전까지 공격해요. 아군 낙마 확률은 20% 감소하고 적군은 20% 증가해요.',
}
VOLLEY = {'기원궁': (60,.08), '쌍두혈': (40,.12), '유성전': (30,.16), '비도선격': (50,.032)}
NAMES = tuple(SKILLS)


def train(state, op, value):
    if not isinstance(value,list) or len(value)!=2:
        raise GameError('장수와 스킬을 선택해 주세요.')
    code, choice = value
    if not isinstance(code,str) or code not in state['owned']:
        raise GameError('보유 장수만 수련할 수 있어요.')
    known = state.get('duelBook',{}).get(code,[])
    if op=='duelRoll':
        pool = [k for k in NAMES if k not in known]
        free = state.get('lessons', 0) > 0
        if choice!=len(known) or type(choice)!=int or not pool or (not free and state['points']<COST):
            raise GameError('영입점과 남은 수련 횟수를 확인해 주세요.')
        chosen = secrets.choice(pool)
        if free:
            state['lessons'] -= 1
        else:
            state['points'] -= COST
        state.setdefault('duelBook',{})[code]=[*known,chosen]
        if code not in state.get('duelGear',{}):
            state.setdefault('duelGear',{})[code]=chosen
    else:
        if op!='duelEquip' or (choice is not None and choice not in known):
            raise GameError('이 장수가 배운 스킬만 장착할 수 있어요.')
        chosen=choice
        if choice is None:
            state.setdefault('duelGear',{}).pop(code,None)
        else:
            state.setdefault('duelGear',{})[code]=choice
    state['suggestions']={}
    return dict(code=code,skill=chosen,equipped=state.get('duelGear',{}).get(code))


def story_guard(stage):
    """첫 두 장 이후 기선·경합에서 합당 42를 넘는 피해의 경감률(%)."""
    return 0 if stage<20 else (65 if stage%10==9 else 45)


def mounted(duel, ratings, equipped, seed, *, guard=0, bout=False, health=(100, 100)):
    """Ratings are the three weighted scores used by the original duel.
    bout: 부대 없는 대장전이라 개전 사격이 상대 장수 체력을 직접 깎아요. health: 시작 체력(돌파 반영)."""
    rng=Random(seed)
    skills=list(equipped)
    hp=list(health)
    fallen=[False,False]
    start=[]
    shots=[]
    attack=[1.,1.]
    defense=[1.,1.]
    # Seals are simultaneous, before any other opening effect.
    sealed=[skills[1-s]=='폐월참' and rng.randrange(100)<30 for s in range(2)]
    for s in range(2):
        if sealed[s]:
            skills[s]=None
            start.append([1-s,'폐월참'])
    for s,skill in enumerate(skills):
        if skill in VOLLEY:
            chance,ratio=VOLLEY[skill]
            if rng.randrange(100)<chance:
                shots.append([s,ratio,skill=='비도선격'])
                start.append([s,skill])
        if skill=='봉황술':
            stat=rng.randrange(2)
            (attack,defense)[stat][1-s]=.92
            start.append([s,'봉황술 · '+('공격','방어')[stat]])
    if bout:
        for s,ratio,_ in shots:
            hp[1-s]=max(1,hp[1-s]-round(health[1-s]*ratio))
    rows=[]
    points=[0,0]
    winner=None
    first=rng.randrange(2)
    for turn in range(8):
        if turn>=3 and 0 not in hp:
            break
        double=[k=='쾌연환' and rng.randrange(100)<21 for k in skills]
        lead=double.index(True) if double.count(True)==1 else (first+turn)%2
        strikes=[]
        dealt=[0,0]
        for s in (lead,1-lead):
            o=1-s
            if fallen[s] or (hp[s]<=0 and skills[s]!='강시대법'):
                continue
            for n in range(1+double[s]):
                if fallen[o] or (hp[o]<=0 and skills[o]!='강시대법'):
                    break
                tags=['쾌연환'] if double[s] and n==0 else []
                power=attack[s]/defense[o]
                special=False
                chance,mult={'혼전참':(15,2.),'일격참':(30,1.5),'옥룡참':(22,1.2)}.get(skills[s],(0,1))
                if rng.randrange(100)<chance:
                    power*=mult
                    tags.append(skills[s])
                    special=skills[s]=='옥룡참'
                block=rng.randrange(100)
                if skills[o]=='방호술' and block<15:
                    power=0
                    tags.append('방호술')
                if skills[o]=='경기공' and block<50:
                    power*=.7
                    tags.append('경기공')
                base=36+(ratings[s][turn%3]-ratings[o][turn%3])*.026+rng.randint(-15,15)
                damage=round(max(8,base)*power)
                absorbed=0
                if guard and s==0 and turn<2:
                    # 연타도 같은 합의 피해로 계산해요.
                    excess=min(damage,max(0,dealt[s]+damage-42))
                    absorbed=round(excess*guard/100)
                    damage-=absorbed
                hp[o]=max(0,hp[o]-damage)
                dealt[s]+=damage
                if hp[o]==0 and damage:
                    rate=.55*(.8 if skills[o]=='강시대법' else 1)*(1.2 if skills[s]=='강시대법' else 1)
                    fallen[o]=special or rng.random()<rate
                strikes.append(dict(src=s,damage=damage,tags=tags,fall=fallen[o]))
                if absorbed:
                    strikes[-1]['guarded']=absorbed
        out=[fallen[s] or (hp[s]<=0 and skills[s]!='강시대법') for s in range(2)]
        result=None if dealt[0]==dealt[1] else int(dealt[1]>dealt[0])
        if result is not None:
            points[result]+=1
        rows.append(dict(title=('기선','경합','결판')[turn] if turn<3 else '연장',values=[v*10 for v in dealt],
                         winner=result,points=points.copy(),health=hp.copy(),strikes=strikes))
        if any(out):
            winner=None if all(out) else int(out[0])
            break
    if not any(out):
        winner=None if hp[0]==hp[1] else int(hp[1]>hp[0])
    return dict(duel,exchanges=rows,points=points,winner=winner,buff=6 if winner is not None else 0,
                health=hp,fallen=fallen,gear=list(equipped),opening=start,shots=shots)


def volley(duel,hp,hits):
    for s,ratio,area in duel.get('shots',()):
        src=duel['pair'][s]
        targets=range(3-3*s,6-3*s) if area else [duel['pair'][1-s]]
        for dst in targets:
            if hp[dst]:
                damage=round(hp[dst]*ratio)
                hp[dst]-=damage
                hits.append(dict(src=src,dst=dst,damage=damage,base=damage,
                                 effect=duel['gear'][s],factors={},duelShot=True))
