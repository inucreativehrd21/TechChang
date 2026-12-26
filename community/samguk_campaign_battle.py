"""장수 명부와 전역, 그리고 전투 엔진(samguk_field)을 잇는 자리. DB와 요청은 다루지 않아요.

전투는 서버가 끝까지 계산하고, 화면은 기록(rec)을 재생만 해요.
- war: 병사를 거느린 3대3(전역·산채·영지전·토벌·관문·의뢰)   - melee: 병사 없는 3대3(결투장 삼영전)
- relay: 이긴 장수가 이어 싸우는 대장전                       - duel: 대표끼리 1대1(의뢰의 일기토)
편성(side) = dict(team 장수, grow [[성급, 레벨, 돌파, 일기토 기술]], t 전술, captain 대표 번호, types 병종, men 병사, camps 병영 단계)
"""
from base64 import b64decode, b64encode
from dataclasses import asdict
from itertools import product
import json
from pathlib import Path
from random import Random
import zlib

from . import samguk_duel as duels, samguk_field as field, samguk_growth as growth
from .samguk_data import GENERALS
from .samguk_legends import HIDDEN
from .samguk_passive import KIND, PAS, text as passive_text
from .samguk_story import CHAPTERS, DUELISTS, MISSIONS, RAID_STAGE, STYLES, battlefield, load_stages

TACTICS = ['돌파', '교란', '수비']
SPECIALTY = {s: i for i, skills in enumerate([
    'charge cavalry navy', 'ambush fire divine fame', 'guard fortify supply virtue archery'
]) for s in skills.split()}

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
    'zhaoyun': '장판단기', 'zhugeliang': '호풍환우', 'machao': '서량돌격',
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


# 고유 기술 이름이 없는 장수는 특기 이름으로 불러요.
COMMON = dict(charge='돌격', cavalry='기병 돌격', archery='일제 사격', navy='물살 가르기', fire='불화살', divine='묘책',
              fortify='성벽 쌓기', supply='군량 보급', virtue='격려', fame='호령', ambush='매복', guard='방패진')
# 고유 기술의 그림마다: 계열, 화면 설명
ART_TEXT = {
    'slash': ('정면', '앞을 크게 베어 여럿을 한꺼번에 밀어내요.'),
    'multi': ('정면', '몸을 돌리며 둘레의 적을 잇달아 베어요.'),
    'charge': ('정면', '길게 내달려 앞을 막는 적을 모두 꿰뚫고 멀리 밀어내요.'),
    'thrust': ('정면', '빠르게 파고들며 앞쪽을 곧게 찔러요.'),
    'daggers': ('정면', '비수를 흩뿌려 앞줄 너머의 적까지 맞혀요.'),
    'wave': ('정면', '물결 같은 기세를 앞으로 길게 날려 밀어내요.'),
    'volley': ('정면', '한곳에 화살비를 쏟아부어요.'),
    'snipe': ('정면', '아주 먼 곳의 적 한 명을 겨누어 쏴요.'),
    'fire': ('설치', '앞으로 길게 불을 놓아요. 맞은 적은 한동안 불타요.'),
    'bolt': ('설치', '적이 모인 넓은 자리에 벼락을 떨어뜨려요.'),
    'siege': ('설치', '한곳을 부수어 보호막을 깨고 적을 기절시켜요.'),
    'ambush': ('설치', '숨겨 둔 덫을 터뜨려 적을 기절시켜요.'),
    'bagua': ('교란', '진을 펼쳐 터뜨려요. 맞은 적은 공격이 약해지고 다음 기술도 늦어져요.'),
    'roar': ('교란', '큰 소리로 앞의 적을 멀리 밀어내고 잠깐 굳게 하며, 공격을 약하게 해요.'),
    'moon': ('교란', '적 한 명의 마음을 흔들어 굳게 하고 다음 기술을 늦춰요.'),
    'poison': ('교란', '독 안개를 뿌려 서서히 다치게 하고 공격을 약하게 해요.'),
    'wall': ('지원', '적을 치면서 위태로운 우리 편 둘에게 보호막을 둘러 줘요.'),
    'shields': ('지원', '적을 치면서 위태로운 우리 편 한 명에게 두꺼운 보호막을 둘러 줘요.'),
    'supply': ('지원', '적을 치면서 우리 편 셋의 체력을 되찾아 줘요.'),
    'bloom': ('지원', '적을 치면서 우리 편 셋의 체력을 조금 되찾고 공격력을 올려 줘요.'),
    'talisman': ('지원', '적을 치면서 우리 편 한 명에게 가장 두꺼운 보호막을 둘러 줘요.'),
}
OFFICERS = {}
ARTS.update(dict(zip(HIDDEN, [
    '칠종칠금','비도난무','마비산','수경의 천거','목우유마','변화의 술','천문점복','부수의 도',
    '환도성 결사','목숨의 맹세','거짓 항복','진대법','우로의 진격','율령반포','귀도의 신탁',
    '살수대첩','안시성 수성','황산벌 결사','삼국일통','사방정벌','귀주대첩','학익진',
    '이천일류','절벽의 역습','차가리의 진','풍림화산','최후의 돌격',
], strict=True)))
for g in [*GENERALS, *HIDDEN.values()]:
    OFFICERS[g.code] = dict(asdict(g), spec=SPECIALTY[g.skill],
                            artName=signature(g) or COMMON[g.skill], troop=growth.troop(g.code, asdict(g)))
START = ['liaohua','zhoucang','jianyong']
for number, code in enumerate(HIDDEN, len(GENERALS)+1):
    OFFICERS[code].update(hidden=True, acquire='legend', no=number)

# 객잔에서 별마다 만날 수 있는 장수
POOL = {t: [k for k, g in OFFICERS.items() if not g.get('hidden') and g['tier'] == t] for t in range(1, 5)}

STAGES, FOES = load_stages(OFFICERS)


def stand_in(key):
    return 'npc_sub_' + key


for foe in FOES.values():
    foe['artName'] = COMMON[foe['skill']]
UNITS = {**OFFICERS, **FOES}
MOTIF = {**field.MOTIF, **{code: field.MOTIF[g['rig']] for code, g in FOES.items()}}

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


# ── 편성 ──
TYPES = ('창병', '방패병', '궁병')
SPEAR, SHIELD, BOW = range(3)
SHOW = field.W['show']                                          # 화면의 병사 한 명은 엔진의 병사 .3명이에요
PLACES = {key: dict(name=m['name'], hanja=m['hanja'], text=m['text']) for key, m in field.MAPS.items()}
CAMP_POWER = .01                                                # 병영 한 단계마다 그 병종이 주는 피해
WALL_POWER = .01                                                # 성벽 평균 한 단계마다 늘어나는 수비 병사
STAGE_MEN = json.loads(Path(__file__).with_name('samguk_stage_men.json').read_text())
# 장수마다 [삼영전, 병사 전투, 1대1]에서 체력과 공격에 곱하는 보정. samguk_tune_officers 명령이 만들어요.
FIT = json.loads(Path(__file__).with_name('samguk_fit.json').read_text())
MELEE, WAR, SOLO = range(3)


def ranged(code):
    """뒤에서 싸우는 장수: 책사와 궁수"""
    g = UNITS[code]
    return g['intl'] > g['war']+4 or g['skill'] == 'archery' or MOTIF[code] in ('volley', 'snipe')


def natural(code):
    """장수에게 어울리는 병종"""
    return BOW if ranged(code) else SHIELD if UNITS[code]['spec'] == 2 else SPEAR


def newborn(team):
    """키우지 않은 장수 셋의 [성급, 레벨, 돌파, 일기토 기술]"""
    return [[UNITS[c]['tier'], 0, 0, None] for c in team]


def spread(total, shares):
    """병사를 백 명씩 나눠요. 남는 몫은 앞에서부터 채워요."""
    men = [int(total*x/sum(shares)/100)*100 for x in shares]
    for i in range(int(total/100)-sum(men)//100):
        men[i % len(men)] += 100
    return men


def mods(side, kind):
    """장수마다 별·레벨·돌파에 전투 방식(MELEE·WAR·SOLO)별 보정, 병과 조합, 일기토 기술, 병영 훈련을 더해요."""
    team, types, camps = side['team'], side.get('types'), side.get('camps')
    pairs = [effect for *_, effect in growth.synergy(UNITS[c]['troop'] for c in team)]
    out = []
    for i, (code, (star, level, limit, gear)) in enumerate(zip(team, side.get('grow') or newborn(team))):
        fit = FIT.get(code, (1, 1, 1))[kind]
        extra = [dict(hp=fit, atk=fit), *pairs, *([duels.SKILLS[gear][1]] if gear in duels.SKILLS else []),
                 *([dict(atk=1+CAMP_POWER*camps[types[i]])] if camps else [])]
        out.append(growth.mods(code, UNITS[code], star, level, limit, extra))
    return out


def weights(style):
    return [sum(row[k] for row in CONTESTS[style][1]) for k in range(3)]


def chief(side, style):
    """대표 장수의 번호. 정하지 않았으면 그날의 겨루기 방식에 가장 강한 장수가 나가요."""
    if side.get('captain') is not None:
        return side['captain']
    w = weights(style)
    return max(range(len(side['team'])), key=lambda i: sum(a*UNITS[side['team'][i]][k] for a, k in zip(w, STATS)))


def suggest(team, foe, total):
    """추천대로 나누기: 장수의 특기와 적 병종을 함께 보고 병종을 고르고, 상성이 좋은 쪽에 병사를 더 줘요."""
    enemy = [sum(m for t, m in zip(foe['types'], foe['men']) if t == k)/sum(foe['men']) for k in range(3)]
    edge = lambda a, b: (.6, 0, -.3)[(b-a) % 3-1] if a != b else 0
    fit = lambda a: sum(share*(edge(a, b)-edge(b, a)) for b, share in enumerate(enemy))
    own = lambda code, t: .30 if t == natural(code) else 0 if t != BOW or ranged(code) else -.12
    best = max(product(range(3), repeat=len(team)),
               key=lambda types: sum(fit(t)+own(c, t) for c, t in zip(team, types))-.25*(len(set(types)) == 1))
    return dict(types=list(best), men=spread(total, [1+.35*fit(t) for t in best]))


# ── 싸움 ──
def judge(mode, r, n, head):
    """임무에 맞는 승패. r 은 엔진 결과, n 은 우리 장수 수, head 는 호위할 대표예요."""
    mine, foes = [u.hp > 0 for u in r['units'][:n]], [u.hp > 0 for u in r['units'][n:]]
    return {'hold': any(mine), 'chase': any(mine) and not any(foes), 'head': any(mine) and not foes[0],
            'escort': r['win'] and mine[head]}.get(mode, r['win'])


def outcome(kind, mine, foe, r, left, win, place, title, **extra):
    rec = field.record(r, place, 0)
    rec.update(win=win, place=title)
    return dict(kind=kind, title=title, win=win, ids=[*mine['team'], *foe['team']], left=left, t=round(r['t'], 1),
                tactic=mine['t'], rival=foe['t'], rec=rec, **extra)


def war(mine, foe, *, seed, place, title, style=0, mission=('clear', 50, ''), aid=0, log=True):
    """병사를 거느린 3대3. aid 는 친구가 보낸 지원군의 비율(%)이에요."""
    mode, limit, objective = mission
    teams, first = [], []
    for side in (mine, foe):
        lanes = {1: (1,), 2: (0, 2)}.get(len(side['team']), (0, 1, 2))
        men = [m*(1+WALL_POWER*side.get('wall', 0)) for m in side['men']]
        teams.append([(c, lane, t, max(1., m/SHOW), mod) for c, lane, t, m, mod in
                      zip(side['team'], lanes, side['types'], men, mods(side, WAR))])
        first += [round(m) for m in men]
    n, heads = len(mine['team']), (chief(mine, style), chief(foe, style))
    stop = {'head': lambda us: us[n].hp <= 0, 'escort': lambda us: us[heads[0]].hp <= 0}.get(mode)
    r = field.run(teams, UNITS, MOTIF, seed, place, stance=(mine['t'], foe['t'] if foe['t'] >= 0 else mine['t']), log=log,
                  limit=limit, head=heads, trial=weights(style), stop=stop,
                  reserve=(sum(mine['men'])/SHOW*aid/300, 0))
    win = judge(mode, r, n, heads[0])
    if not log:
        return win
    left = [min(m, max(0, round(u.hp/u.per*SHOW))) for u, m in zip(r['units'], first)]
    return outcome('war', mine, foe, r, left, win, place, title, types=[*mine['types'], *foe['types']], men=first,
                   caps=list(heads), open=r.get('open'), style=CONTESTS[style][0], objective=objective)


def melee(mine, foe, *, seed, place, title, style=0, log=True):
    """병사 없이 장수끼리 3대3"""
    teams = [[(c, i+3*ranged(c), mod) for i, (c, mod) in enumerate(zip(side['team'], mods(side, MELEE)))]
             for side in (mine, foe)]
    heads = chief(mine, style), chief(foe, style)
    r = field.run(teams, UNITS, MOTIF, seed, place, stance=(mine['t'], foe['t']), log=log, head=heads, trial=weights(style))
    if not log:
        return r['win']
    return outcome('melee', mine, foe, r, [health(u) for u in r['units']], r['win'], place, title,
                   caps=list(heads), open=r.get('open'), style=CONTESTS[style][0])


def health(u):
    return max(0, min(100, round(100*u.hp/u.max)))


def bout(a, b, place, rng, hp=(1., 1.), log=True, **line):
    """대장전의 한 대결. a, b = (장수, 전술, 더할 값)"""
    return field.run(([(a[0], 4 if ranged(a[0]) else 0, a[2])], [(b[0], 4 if ranged(b[0]) else 0, b[2])]), UNITS, MOTIF,
                     rng.getrandbits(48), place, stance=(a[1], b[1]), solo=False, hp0=hp, rule=field.RELAY,
                     limit=field.RELAY['limit'], log=log, **line)


def relay(mine, foe, *, seed, place, title, log=True):
    """대장전. t 는 장수마다의 전술 셋이고, 이긴 장수는 체력을 조금 되찾아 다음 상대와 이어 싸워요."""
    rng = Random(seed)
    A, B = ([*zip(side['team'], side['t'], mods(side, SOLO))] for side in (mine, foe))
    at, hp, used, ghost, rounds = [0, 0], [1., 1.], [False, False], None, []
    left = [100]*6
    while at[0] < 3 and at[1] < 3:
        r = bout(A[at[0]], B[at[1]], place, rng, tuple(hp), log,
                 line=dict(lost=tuple(at), bench=(2-at[0], 2-at[1]), ghost=ghost), spent=[k for k in (0, 1) if used[k]])
        units, loser = r['units'], int(r['win'])
        winner = units[1-loser]
        if log:
            rounds.append(dict(field.record(r, place, 0), at=at.copy()))
        left[3*loser+at[loser]], left[3*(1-loser)+at[1-loser]] = 0, max(1, health(winner))
        # 한 판에 한 번뿐인 패시브를 이미 썼는지, 앞 대결에서 누가 졌는지 이어서 알려 줘요.
        ghost, used[loser] = units[loser], False
        used[1-loser] = used[1-loser] or bool(winner.one and (winner.once or winner.lowed))
        hp[1-loser], hp[loser] = min(1., r['share'][1-loser]+field.RELAY['heal']), 1.
        at[loser] += 1
    win = at[1] == 3
    if not log:
        return win
    look = lambda side: [{k: v for k, v in dict(code=c, rig=UNITS[c].get('rig'), name=UNITS[c]['name'],
                                                 group=UNITS[c]['group']).items() if v} for c in side['team']]
    rec = dict(map=place, place=title, win=win, rounds=rounds, teams=[look(mine), look(foe)])
    return dict(kind='relay', title=title, win=win, ids=[*mine['team'], *foe['team']], left=left, tactic=mine['t'],
                rival=foe['t'], t=round(sum(r['t'] for r in rounds), 1), rec=rec)


def duel(mine, foe, *, seed, place, title, style=0):
    """대표끼리 겨루는 일기토"""
    heads = chief(mine, style), chief(foe, style)
    a, b = ((side['team'][i], max(0, side['t']), mods(side, SOLO)[i]) for side, i in zip((mine, foe), heads))
    r = bout(a, b, place, Random(seed))
    out = outcome('duel', dict(mine, team=[a[0]]), dict(foe, team=[b[0]]), r, [health(u) for u in r['units']], r['win'],
                  place, title, caps=[0, 0], open=int(not r['win']))
    return dict(out, team=mine['team'])


# ── 전역 ──
def stage_side(n, squad=()):
    """전역 상대. 내 편성에 같은 장수가 있으면 그 장수의 부장이 대신 나와요."""
    title, enemy, rival = STAGES[n]
    captain = DUELISTS[n]
    team = [stand_in(c) if c in squad else c for c in enemy if c]
    if captain is None:
        captain = max(range(len(team)), key=lambda i: UNITS[team[i]]['war'])
    types = [BOW if i == 2 or ranged(c) else natural(c) for i, c in enumerate(team)]
    boss = MISSIONS[n][0] == 'boss' and len(team) > 1
    shares = [2 if boss and i == captain else 1 for i in range(len(team))]
    return dict(team=team, types=types, men=spread(STAGE_MEN[n], shares), t=rival, captain=captain)


def stage_war(n, mine, *, seed, aid=0, log=True):
    return war(mine, stage_side(n, mine['team']), seed=seed, place=battlefield(n), title=STAGES[n][0], style=STYLES[n],
               mission=MISSIONS[n], aid=aid, log=log)


def advice(fight, mine, foe, result, seed):
    """졌을 때 한 가지만 바꿔 다시 계산해 보고, 두 번 다 이기는 수가 있으면 알려 줘요."""
    weak = min(range(3), key=lambda i: result['left'][i]/max(1, mine['men'][i]))
    tries = [(f'{UNITS[mine["team"][weak]]["name"]}에게 {TYPES[t]}을 맡겼다면', dict(types=[*mine['types'][:weak], t, *mine['types'][weak+1:]]))
             for t in range(3) if t != mine['types'][weak]]
    if foe['t'] >= 0 and (mine['t']+1) % 3 != foe['t']:
        t = (foe['t']+2) % 3
        tries.append((f'전술을 {("돌파로", "교란으로", "수비로")[t]} 바꿨다면', dict(t=t)))
    better = suggest(mine['team'], foe, sum(mine['men']))
    tries.append(('추천대로 병사를 나눴다면', better))
    for text, change in tries:
        if all(fight(dict(mine, **change), seed+k) for k in (1, 2)):
            return text+' 이겼을 거예요. 같은 싸움을 두 번 더 계산해 봤어요.'
    return ''


def pack(rec):
    return b64encode(zlib.compress(json.dumps(rec, ensure_ascii=False, separators=(',', ':')).encode(), 9)).decode()


def unpack(text):
    return json.loads(zlib.decompress(b64decode(text)))


def face(code):
    """화면에 보일 장수의 기본 체력, 공격, 기술 위력. 성장 배수를 곱하기 전이에요."""
    u = field.build(0, (code, 3*ranged(code), {}), 0, field.field('wuzhang'), UNITS, MOTIF, Random(0), (1, 1), None, 0)
    return [round(u.max, 1), round(70+u.basic/1.9, 1), round(u.m['pw']*(.7+u.stat/190), 1)]


def client_rules():
    """화면에 넘기는 명부와 규칙"""
    keep = ('code', 'name', 'hanja', 'group', 'tier', 'lead', 'war', 'intl', 'pol', 'female', 'note', 'artName', 'troop', 'rig',
            'hidden', 'no', 'acquire', 'skill', 'spec')
    slim = lambda units: {c: {k: g[k] for k in keep if g.get(k) is not None and g[k] is not False and g[k] != ''} for c, g in units.items()}
    roster = slim(OFFICERS)
    for c, g in roster.items():
        g.update(mk=MOTIF[c], face=face(c), far=int(ranged(c)))
        if c in PAS:
            g['passive'] = [PAS[c]['name'], passive_text(c), PAS[c]['hanja']]
    return dict(roster=roster, foes=slim(FOES), arts={mk: [*row, field.M[mk]['pw']] for mk, row in ART_TEXT.items()},
                kinds={skill: [p['name'], passive_text(skill), p['hanja']] for skill, p in KIND.items()}, chapters=[c['title'] for c in CHAPTERS], raidStage=RAID_STAGE,
                stages=[dict(title=title, mission=MISSIONS[n], style=STYLES[n], place=battlefield(n), **stage_side(n))
                        for n, (title, *_) in enumerate(STAGES)],
                styles=[name for name, _ in CONTESTS], weights=[weights(i) for i in range(4)], bonds=BONDS, places=PLACES,
                tactics=TACTICS, types=TYPES)
