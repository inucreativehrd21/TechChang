"""일기토 스킬: 영입점이나 수련권으로 배워 한 장수에 하나씩 달아요. 모든 전투에서 그 장수에게 작은 능력을 더해요."""
import secrets

from .samguk import GameError


COST = 30
# 이름: (화면 설명, 전투 규칙에 더하는 값)
SKILLS = {
    '혼전참': ('기본 공격 피해 +6%', dict(hit=1.06)),
    '일격참': ('고유 기술 위력 +5%', dict(sig=1.05)),
    '기원궁': ('처음 9초 동안 공격력 +8%', dict(rush=(9., 1.08, 1.))),
    '쌍두혈': ('첫 고유 기술이 2초 빨라져요', dict(cd0=2.)),
    '유성전': ('공격 속도 +5%', dict(rate=.05)),
    '경기공': ('받는 피해 −4%', dict(take=.96)),
    '방호술': ('막아낼 확률 +8%p', dict(par=.08)),
    '폐월참': ('개전 일합에서 능력치 +12', dict(open=12)),
    '비도선격': ('공격력 +3%', dict(atk=1.03)),
    '봉황술': ('맞고 굳는 시간 −20%', dict(kl=.8)),
    '옥룡참': ('개전 일합에서 능력치 +8, 공격력 +2%', dict(open=8, atk=1.02)),
    '쾌연환': ('고유 기술 재사용 −6%', dict(cd=-.06)),
    '강시대법': ('1초마다 체력 0.15% 회복', dict(regen=.0015)),
}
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
    return dict(code=code,skill=chosen,equipped=state.get('duelGear',{}).get(code))
