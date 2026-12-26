"""영지: 빈 부지에 본채 하나로 시작해, 군량과 시간을 들여 짓고 늘리고 꾸며요. DB와 요청은 다루지 않아요.

estate = {grain, army: {n, at}, seq, b: [{i, k, x, y, l}], jobs: [{i, at, end}], walls: [열두 칸 단계],
          yard: [{c, at} 또는 None], gov: [농관, 병관]}
- b 의 농장에는 아직 안 거둔 군량 s 와 마지막 계산 시각 at 이 더 있어요. l 이 0이면 짓는 중이에요.
- 시각은 모두 밀리초예요. 따로 도는 작업 없이, 접속할 때 settle() 이 그동안의 일을 시간 순서대로 반영해요.
"""
from .samguk import GameError

LOT, LEVEL_MAX, WALLS, DECOR_MAX = 20, 10, 12, 160
HOUR = 3_600_000
# 단계마다: 농장 한 시간분(전리품도 이 값으로 셈해요), 군량 한도, 본채 값과 공사 분, 다른 건물 값과 공사 분
HARVEST = (900, 1200, 1800, 2057, 2400, 2880, 3400, 4000, 4700, 5500)
STORE = (10_000, 16_000, 26_000, 40_000, 62_000, 95_000, 140_000, 200_000, 280_000, 380_000)
HALL_COST = (0, 1_000, 8_000, 13_500, 22_000, 34_000, 52_000, 80_000, 120_000, 170_000)
HALL_TIME = (0, 10, 60, 240, 720, 1440, 2880, 5760, 7200, 8640)
COST = (0, 500, 3_000, 8_000, 15_000, 28_000, 50_000, 80_000, 120_000, 170_000)
TIME = (0, 5, 30, 120, 480, 1080, 2160, 3600, 4320, 5040)
CELLAR = 6_000                                                  # 군량창고가 없을 때 본채 곳간에 담는 양
FARM_SHARE, FARM_HOURS = .6, 12                                 # 농장 한 곳의 몫, 농장에 쌓아 두는 시간
REFILL_HOURS = 20                                               # 빈 병영이 저절로 가득 차는 시간
GRAIN_START = 3_000
ARMY, SEND = (7_200, 3_600, 1_200), (3_000, 1_500)              # 병영 크기: 바탕, 본채와 병영 한 단계마다 / 한 판 출전 병력: 바탕, 본채 한 단계마다
HANDS = (4, 8)                                                  # 일꾼이 한 명씩 느는 본채 단계

# 건물: 이름, 크기(칸), 처음 짓는 값과 분, n번째를 지을 수 있는 본채 단계
KINDS = {
    'hall': dict(name='본채', size=4, price=0, minutes=0, hall=()),
    'farm': dict(name='농장', size=3, price=300, minutes=1, hall=(1, 3, 6)),
    'store': dict(name='군량창고', size=3, price=400, minutes=2, hall=(1,)),
    'spear': dict(name='창병영', size=3, price=500, minutes=3, hall=(1,)),
    'shield': dict(name='방패병영', size=3, price=500, minutes=3, hall=(1,)),
    'bow': dict(name='궁병영', size=3, price=500, minutes=3, hall=(1,)),
    'yard': dict(name='훈련장', size=4, price=800, minutes=5, hall=(1,)),
    'clinic': dict(name='의원', size=3, price=2_000, minutes=20, hall=(2,)),
}
CAMPS = ('spear', 'shield', 'bow')                              # 병종 번호 순서: 창병, 방패병, 궁병
# 장식: 이름, 크기, 값. 일꾼과 시간이 들지 않아요.
DECOR = {
    'path': dict(name='돌길', size=1, price=20), 'fence': dict(name='울타리', size=1, price=30),
    'flower': dict(name='꽃밭', size=1, price=60), 'bush': dict(name='수풀', size=1, price=60),
    'bamboo': dict(name='대나무', size=1, price=150), 'plum': dict(name='매화나무', size=1, price=250),
    'flag': dict(name='깃발', size=1, price=200), 'lantern': dict(name='석등', size=1, price=400),
    'garden': dict(name='바위 정원', size=2, price=900), 'pond': dict(name='연못', size=2, price=1_500),
    'pavilion': dict(name='정자', size=2, price=3_000), 'tower': dict(name='팔각정', size=3, price=9_000),
}
WALL_COST = (300, *COST[1:])                                    # 성벽 한 칸. 공사 시간은 없지만 쉬는 일꾼이 있어야 해요.
WALL_POWER = .01                                                # 열두 칸 평균이 한 단계 오를 때 수비 병사가 늘어나는 비율
CAMP_POWER = .01                                                # 병영 한 단계마다 그 병종이 주는 피해
HEAL_WIN, HEAL_LOSS, HEAL_STEP = .60, .30, .02                  # 쓰러진 병사가 돌아오는 비율, 의원 한 단계의 몫
DRILL, DRILL_STEP, SLOTS = 100, .06, (1, 3, 6, 9)               # 훈련장 1단계의 한 시간 경험치, 단계마다 느는 비율, 자리가 열리는 단계
# 지금까지 하던 사람의 건물을 옮겨 놓을 자리
LAYOUT = dict(hall=(8, 7), farm=(3, 13), store=(14, 13), spear=(2, 3), shield=(2, 8), bow=(15, 8))


def check(ok, message):
    if not ok:
        raise GameError(message)


def fresh(now):
    hall = dict(i=1, k='hall', x=LAYOUT['hall'][0], y=LAYOUT['hall'][1], l=1)
    e = dict(grain=GRAIN_START, seq=1, b=[hall], jobs=[], walls=[0]*WALLS, yard=[None], gov=[None, None], bonus=[0, 0])
    e['army'] = dict(n=army_cap(e), at=now)
    return e


# ── 읽기 ──
def of(e, kind):
    return [b for b in e['b'] if b['k'] == kind]


def level(e, kind):
    return max((b['l'] for b in of(e, kind)), default=0)


def army_cap(e):
    base, hall, camp = ARMY
    return base + hall*level(e, 'hall') + camp*sum(level(e, k) for k in CAMPS)


def send_cap(e):
    """한 판에 데려갈 수 있는 병사"""
    return SEND[0] + SEND[1]*level(e, 'hall')


def grain_cap(e):
    n = level(e, 'store')
    return STORE[n-1] if n else CELLAR


def farm_rate(e, b):
    return HARVEST[b['l']-1]*FARM_SHARE*(100+e['bonus'][0])/100 if b['l'] else 0


def refill_rate(e):
    return army_cap(e)/REFILL_HOURS*(100+e['bonus'][1])/100


def workers(e):
    return 2 + sum(level(e, 'hall') >= n for n in HANDS)


def slots(e):
    return sum(level(e, 'yard') >= n for n in SLOTS)


def drill_rate(e):
    n = level(e, 'yard')
    return DRILL*(1+DRILL_STEP*(n-1)) if n else 0


def heal(e, won):
    return (HEAL_WIN if won else HEAL_LOSS) + HEAL_STEP*level(e, 'clinic')


def wall_level(e):
    return sum(e['walls'])/WALLS


def loot(e, hours):
    return HARVEST[level(e, 'hall')-1]*hours


def classic(e):
    """인연 의뢰가 보는 옛 번호 순서의 단계: 창·방패·궁 병영, 농장, 본채, 군량창고"""
    return [*(level(e, k) for k in CAMPS), level(e, 'farm'), level(e, 'hall'), level(e, 'store')]


# ── 시간 ──
def flow(e, now, drill):
    hours = lambda at: max(0, now-at)/HOUR
    for b in of(e, 'farm'):
        if b['l']:
            rate = farm_rate(e, b)
            b['s'] = max(b['s'], min(rate*FARM_HOURS, b['s']+rate*hours(b['at'])))
            b['at'] = max(b['at'], now)
    army, cap = e['army'], army_cap(e)
    army['n'] = max(army['n'], min(cap, army['n']+refill_rate(e)*hours(army['at'])))
    army['at'] = max(army['at'], now)
    for seat in e['yard']:
        if seat:
            drill[seat['c']] = drill.get(seat['c'], 0)+drill_rate(e)*hours(seat['at'])
            seat['at'] = max(seat['at'], now)


def settle(e, now):
    """그동안의 일을 반영하고, 훈련장에서 쌓인 경험치 {장수: 양} 을 돌려줘요."""
    drill = {}
    for job in sorted((j for j in e['jobs'] if j['end'] <= now), key=lambda j: j['end']):
        flow(e, job['end'], drill)
        b = find(e, job['i'])
        b['l'] += 1
        if b['k'] == 'farm' and b['l'] == 1:
            b.update(s=0, at=job['end'])
        e['jobs'].remove(job)
        e['yard'] += [None]*(slots(e)-len(e['yard']))
    flow(e, now, drill)
    return drill


# ── 짓기 ──
def find(e, i):
    b = next((b for b in e['b'] if type(i) is int and b['i'] == i), None)
    check(b, '건물을 찾을 수 없어요. 화면을 새로 열어 주세요.')
    return b


def size(kind):
    return (KINDS.get(kind) or DECOR[kind])['size']


def fits(e, kind, x, y, skip=None):
    n = size(kind)
    if type(x) is not int or type(y) is not int or not (0 <= x <= LOT-n and 0 <= y <= LOT-n):
        return False
    return all(b['i'] == skip or x+n <= b['x'] or b['x']+size(b['k']) <= x or y+n <= b['y'] or b['y']+size(b['k']) <= y
               for b in e['b'])


def pay(e, price):
    check(e['grain'] >= price, f'군량이 {price-int(e["grain"]):,} 모자라요.')
    e['grain'] -= price


def hire(e):
    check(len(e['jobs']) < workers(e), '쉬는 일꾼이 없어요. 공사가 끝나면 다시 맡겨 주세요.')


def place(e, kind, x, y):
    check(fits(e, kind, x, y), '여기에는 놓을 수 없어요. 빈자리를 골라 주세요.')
    e['seq'] += 1
    b = dict(i=e['seq'], k=kind, x=x, y=y, l=0)
    e['b'].append(b)
    return b


def build(e, kind, x, y, now):
    if kind in DECOR:
        check(sum(b['k'] in DECOR for b in e['b']) < DECOR_MAX, f'장식은 {DECOR_MAX}개까지 놓을 수 있어요.')
        check(fits(e, kind, x, y), '여기에는 놓을 수 없어요. 빈자리를 골라 주세요.')
        pay(e, DECOR[kind]['price'])
        b = place(e, kind, x, y)
        b['l'] = 1
        return dict(i=b['i'])
    check(kind in KINDS and kind != 'hall', '지을 수 없는 건물이에요.')
    rule, have = KINDS[kind], len(of(e, kind))
    check(have < len(rule['hall']), f'{rule["name"]}은 더 지을 수 없어요.')
    check(level(e, 'hall') >= rule['hall'][have], f'본채가 {rule["hall"][have]}단계가 되면 지을 수 있어요.')
    check(fits(e, kind, x, y), '여기에는 지을 수 없어요. 빈자리를 골라 주세요.')
    hire(e)
    pay(e, rule['price'])
    b = place(e, kind, x, y)
    e['jobs'].append(dict(i=b['i'], at=now, end=now+rule['minutes']*60_000))
    return dict(i=b['i'], end=e['jobs'][-1]['end'])


def upgrade_price(b):
    """다음 단계의 (값, 공사 분)"""
    costs, times = (HALL_COST, HALL_TIME) if b['k'] == 'hall' else (COST, TIME)
    return costs[b['l']], times[b['l']]


def upgrade(e, i, now):
    b = find(e, i)
    check(b['k'] in KINDS and b['l'] and not any(j['i'] == i for j in e['jobs']), '지금은 올릴 수 없는 건물이에요.')
    check(b['l'] < LEVEL_MAX, '이미 가장 높은 단계예요.')
    check(b['k'] == 'hall' or b['l'] < level(e, 'hall'), '본채를 먼저 올려 주세요. 다른 건물은 본채 단계를 넘을 수 없어요.')
    hire(e)
    price, minutes = upgrade_price(b)
    pay(e, price)
    e['jobs'].append(dict(i=i, at=now, end=now+minutes*60_000))
    return dict(i=i, end=e['jobs'][-1]['end'])


def wall(e, n):
    """성벽 한 칸을 올려요. n 이 없으면 가장 낮은 칸들을 군량이 되는 만큼 한 단계씩 올려요."""
    check(n is None or type(n) is int and 0 <= n < WALLS, '성벽 칸을 골라 주세요.')
    low = min(e['walls'])
    cells = [n] if n is not None else [i for i, v in enumerate(e['walls']) if v == low]
    check(e['walls'][cells[0]] < level(e, 'hall'), '성벽은 본채 단계까지 올릴 수 있어요.')
    hire(e)
    price = WALL_COST[e['walls'][cells[0]]]
    cells = cells[:max(1, int(e['grain']//price))]
    pay(e, price*len(cells))
    for i in cells:
        e['walls'][i] += 1
    return dict(walls=cells, spent=price*len(cells))


def move(e, i, x, y):
    b = find(e, i)
    check(fits(e, b['k'], x, y, skip=i), '여기에는 놓을 수 없어요. 빈자리를 골라 주세요.')
    b.update(x=x, y=y)
    return dict(i=i)


def remove(e, i):
    b = find(e, i)
    check(b['k'] in DECOR, '건물은 허물 수 없어요. 자리를 옮겨 주세요.')
    e['b'].remove(b)
    back = DECOR[b['k']]['price']//2
    e['grain'] += back
    return dict(grain=back)


# ── 군량과 병사 ──
def gain(e, amount):
    """창고 한도까지만 담고, 담은 양을 돌려줘요. 이미 한도를 넘게 가진 사람은 그대로 둬요."""
    room = max(0, grain_cap(e)-int(e['grain']))
    kept = min(int(amount), room)
    e['grain'] += kept
    return kept


def collect(e, i=None):
    farms = [b for b in of(e, 'farm') if b['l'] and (i is None or b['i'] == i)]
    check(farms, '거둘 농장이 없어요.')
    check(grain_cap(e) > e['grain'], '창고가 가득 찼어요. 군량을 쓰거나 군량창고를 올려 주세요.')
    total = 0
    for b in farms:
        got = gain(e, b['s'])
        b['s'] -= got
        total += got
    check(total, '아직 거둘 군량이 없어요.')
    return dict(grain=total)


def levy(e, n):
    check(type(n) is int and n > 0 and n % 100 == 0, '징병은 100명씩 할 수 있어요.')
    check(e['army']['n']+n <= army_cap(e), '병영이 가득 찼어요.')
    pay(e, n)
    e['army']['n'] += n
    return dict(men=n)


def seat(e, n, code, now):
    check(type(n) is int and 0 <= n < slots(e), '훈련장 자리를 골라 주세요.')
    check(code is None or all(not s or s['c'] != code or k == n for k, s in enumerate(e['yard'])), '이미 훈련하고 있는 장수예요.')
    e['yard'][n] = dict(c=code, at=now) if code else None
    return dict(slot=n, code=code)


def spend(e, sent, left, won, free=False):
    """전투에 데려간 병사를 정산해요. (잃은 병사, 돌아온 부상병)"""
    down = max(0, sent-left)
    back = down if free else int(down*heal(e, won))
    e['army']['n'] = max(0, e['army']['n']-down+back)
    return down-back, back


# ── 옛 저장 데이터 ──
def convert(old, now, away=0):
    """창·방패·궁 창고 셋과 건물 다섯 단계를 새 영지로 옮겨요. away 는 수비대에 묶여 있던 병사(백 명 단위)예요."""
    e = fresh(now)
    spear, shield, bow, farm, hall = old['level']
    e['b'] = []
    e['seq'] = 0
    for kind, n in zip(('hall', 'farm', 'store', *CAMPS), (hall, farm, hall, spear, shield, bow)):
        b = place(e, kind, *LAYOUT[kind])
        b['l'] = n
        if kind == 'farm':
            b.update(s=0, at=now)
    e['walls'] = [1]*WALLS
    e['grain'] = max(GRAIN_START, old['grain']+old['stock'][3])
    men = 100*(sum(old['stock'][:3])+sum(old.get('returning') or [0])+away)
    e['army'] = dict(n=max(men, send_cap(e)), at=now)
    e['gov'] = list(old.get('governors') or [None, None])
    e['bonus'] = list(old.get('bonus') or [0, 0])
    return e


def client():
    """화면이 같은 규칙으로 보여 줄 수 있게 넘기는 표"""
    return dict(lot=LOT, max=LEVEL_MAX, harvest=HARVEST, store=STORE, cellar=CELLAR, hallCost=HALL_COST, hallTime=HALL_TIME,
                cost=COST, time=TIME, wallCost=WALL_COST, kinds=KINDS, decor=DECOR, decorMax=DECOR_MAX, farmShare=FARM_SHARE,
                farmHours=FARM_HOURS, refill=REFILL_HOURS, slots=SLOTS, drill=DRILL, drillStep=DRILL_STEP,
                heal=[HEAL_WIN, HEAL_LOSS, HEAL_STEP], wallPower=WALL_POWER, campPower=CAMP_POWER,
                army=ARMY, send=SEND, hands=HANDS, camps=CAMPS, walls=WALLS)
