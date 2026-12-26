"""장수 성장: 성급과 경험치, 한계돌파, 여섯 병과와 병과 조합.

- 성급: 타고난 별에서 시작해 경험치를 채우면 한 단계씩 승급해요(5성까지). 낮게 타고난 장수도 5성이 되면
  타고난 3·4성의 5성보다 조금 약한 정도까지 따라와요.
- 한계돌파: 같은 장수 카드로만 올려요(x돌파에 x장, 10돌파까지). 병과마다 정해진 수치를 더해 장수끼리의 우열은 그대로예요.
- 병과 조합: 다른 병과가 함께 나서면 짝마다 다른 효과를 우리 편 셋이 모두 받아요. 셋이 모두 다르면 셋을 받아요.

여기서 만든 값은 전투 규칙(samguk_field.build 의 mod)에 그대로 들어가요. DB와 요청은 다루지 않아요.
"""
from itertools import combinations

STAR_MAX, LEVELS, LIMIT_MAX = 5, 10, 10
CLASSES = ('돌격', '기병', '수군', '책략', '수비', '궁술')
CHARGE, CAVALRY, NAVY, WIT, GUARD, ARCHERY = range(6)

# 별 하나를 올리는 데 드는 경험치. 훈련장과 전투를 함께 쓰면 1→3성은 사흘쯤, 4→5성은 스무 날쯤이라 모두 한 달쯤 걸려요.
NEED = {1: 1_500, 2: 6_500, 3: 24_000, 4: 72_000}
# 타고난 별마다, 그 성급에서 체력과 공격에 곱하는 값
POWER = {1: (1., 1.09, 1.18, 1.26, 1.33), 2: (None, 1., 1.065, 1.125, 1.18),
         3: (None, None, 1., 1.05, 1.10), 4: (None, None, None, 1., 1.06)}
KIND_STAR = 3                                                   # 고유 패시브가 없는 장수가 특기 패시브를 얻는 성급

# 한계돌파 한 단계마다 더하는 고정 수치: (전투 규칙의 이름, 더하는 값, 화면 이름, 화면 단위)
LIMIT = (('basic', 2.2, '무력', 2.2, ''), ('rate', .008, '공격 속도', .8, '%'), ('dodge', .010, '회피', 1, '%p'),
         ('stat', 2.1, '기술 위력', 2.1, ''), ('hpf', 2., '체력', 20, ''), ('cd', -.016, '기술 재사용', -1.6, '%'))

# 두 병과가 함께 나섰을 때 우리 편 셋이 모두 받는 효과
PAIRS = {
    (CHARGE, CAVALRY): ('파죽지세', '처음 9초 동안 공격력 +8%, 이동 속도 +8%', dict(rush=(9., 1.08, 1.08))),
    (CHARGE, NAVY): ('적전상륙', '시작할 때 체력 8%만큼 보호막', dict(shield=.08)),
    (CHARGE, WIT): ('선수필승', '첫 고유 기술이 2.5초 빨라져요', dict(cd0=2.5)),
    (CHARGE, GUARD): ('창과 방패', '기본 공격 피해 +6%, 막아낼 확률 +7%p', dict(hit=1.06, par=.07)),
    (CHARGE, ARCHERY): ('엄호 사격', '기본 공격 피해 +10%', dict(hit=1.10)),
    (CAVALRY, NAVY): ('수륙병진', '이동 속도 +10%, 회피 +5%p', dict(spd=1.10, dodge=.05)),
    (CAVALRY, WIT): ('성동격서', '회피 +8%p', dict(dodge=.08)),
    (CAVALRY, GUARD): ('망치와 모루', '맞고 굳는 시간 −25%, 받는 피해 −2%', dict(kl=.75, take=.98)),
    (CAVALRY, ARCHERY): ('기마 궁수', '공격 속도 +6%', dict(rate=.06)),
    (NAVY, WIT): ('적벽지계', '고유 기술 위력 +7%', dict(sig=1.07)),
    (NAVY, GUARD): ('배수진', '받는 피해 −3%', dict(take=.97)),
    (NAVY, ARCHERY): ('화공선', '공격력 +3%', dict(atk=1.03)),
    (WIT, GUARD): ('견벽청야', '1초마다 체력 0.12% 회복', dict(regen=.0012)),
    (WIT, ARCHERY): ('연노', '고유 기술 재사용 −12%', dict(cd=-.12)),
    (GUARD, ARCHERY): ('방패 뒤 화살', '체력 +4%', dict(hp=1.04)),
}

_SKILL = dict(charge=CHARGE, cavalry=CAVALRY, navy=NAVY, divine=WIT, fire=WIT, guard=GUARD, fortify=GUARD, archery=ARCHERY)
_NAMED = {code: kind for kind, codes in {
    CHARGE: 'caoang dailaidongzhu gyebaek milu hejin caomao zhugezhan yuanshu',
    CAVALRY: 'zhaoyun pangde yanxing caozhang wenyang xurong zhangyan yuanxi zhangyang gongsunyuan xiahoumao kimyusin',
    NAVY: 'zhouyu huanggai chengpu lingtong lingcao heqi ludai lufan wenpin lukang wujing sunshao sunquan zhuzhi sunyu',
    GUARD: 'liubei liyan mifang yanghu dongcheng caoshuang zhangmiao liubiao',
    ARCHERY: 'handang caoxiu caopi yangmanchun zhangren dingfeng mengda huangzu wangping yuanshao zhangxun sunjiao yufuluo huchuquan',
}.items() for code in codes.split()}


def troop(code, g):
    """병과. g 는 능력치 사전(war·intl·skill)."""
    if code in _NAMED:
        return _NAMED[code]
    if g['skill'] == 'ambush':
        return WIT if g['intl'] >= g['war'] else CHARGE
    return _SKILL.get(g['skill'], WIT)


def star_of(g, s, code):
    return max(g['tier'], s.get('stars', {}).get(code, 0))


def progress(star, exp):
    """(레벨 0~10, 다음 레벨까지 채운 비율, 승급할 수 있는지)"""
    if star >= STAR_MAX:
        return LEVELS, 1., False
    part = min(1., exp/NEED[star])
    level = int(part*LEVELS+1e-9)
    return level, part*LEVELS-level, part >= 1


def power(tier, star, level=0):
    """별 사이는 레벨 열 칸으로 이어져요. 열 칸을 다 채우면 간격의 80%, 승급하면 나머지 20%가 올라요."""
    row = POWER[tier]
    here = row[star-1]
    return here if star >= STAR_MAX else here+(row[star]-here)*.08*level


def mods(code, g, star, level=0, limit=0, extra=()):
    """장수 한 명이 전투에 들고 가는 값. extra 는 조합 효과처럼 겹쳐 더할 사전들이에요."""
    p = power(g['tier'], star, level)
    m = dict(hp=p, atk=p, open=2*(star-g['tier'])+limit*.5, kind=star >= KIND_STAR)
    name, step, *_ = LIMIT[troop(code, g)]
    for one in ({name: step*limit} if limit else {}, *extra):
        for k, v in one.items():
            if k == 'rush':
                m[k] = v
            elif k in ('hp', 'atk', 'sig', 'hit', 'take', 'spd', 'kl'):
                m[k] = m.get(k, 1)*v
            else:                                               # 더하는 값. cd 와 rate 는 1에서 더하고 빼요
                m[k] = m.get(k, 1 if k in ('cd', 'rate') else 0)+v
    return m


def synergy(kinds):
    """함께 나선 병과들의 조합 효과 목록 [(이름, 설명, 값)]"""
    return [PAIRS[pair] for pair in combinations(sorted(set(kinds)), 2)]


def team_mods(codes, roster, stars, levels, limits):
    """셋의 mod 를 한꺼번에. roster 는 장수 사전, 나머지는 같은 순서의 목록이에요."""
    extra = [effect for *_, effect in synergy(troop(c, roster[c]) for c in codes)]
    return [mods(c, roster[c], star, level, limit, extra)
            for c, star, level, limit in zip(codes, stars, levels, limits)]


def limit_text(code, g, limit):
    *_, label, step, unit = LIMIT[troop(code, g)]
    total = round(step*limit, 1)
    return f'{label} {total:+g}{unit}'


def client():
    """화면이 같은 규칙으로 보여 줄 수 있게 넘기는 표"""
    return dict(classes=CLASSES, need=NEED, levels=LEVELS, limitMax=LIMIT_MAX, power=POWER,
                limit=[[label, step, unit] for *_, label, step, unit in LIMIT],
                pairs=[[a, b, name, text] for (a, b), (name, text, _) in PAIRS.items()], kindStar=KIND_STAR)
