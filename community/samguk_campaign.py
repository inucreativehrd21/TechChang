"""계정 전역. 화면은 고른 것만 보내고, 재화와 전투 결과는 모두 여기서 정해요.

execute() 가 한 요청을 캠페인 행 잠금 안에서 처리해요. 상태는 SamgukCampaign.state 하나이고, 옛 저장은 samguk_convert 가 옮겨요.
전투 기록(rec)은 상태에 두지 않고 처리 기록(SamgukCampaignEntry.result.replay)에 눌러 담아요. 최근 스무 판과 장 마지막 전투만 남겨요.
"""
import secrets
from datetime import timedelta
from random import Random

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum, IntegerField
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast
from django.utils import timezone

from common.game_controls import enabled
from common.models import SiteFeedback
from . import (samguk, samguk_campaign_battle as battle, samguk_convert as convert, samguk_duel as duels, samguk_estate as estate,
               samguk_growth as growth, samguk_missions as missions, samguk_quests as quests, samguk_rally as rally)
from .models import SamgukCampaign, SamgukCampaignEntry, SamgukCodex, SamgukFriend
from .samguk_campaign_battle import BONDS, OFFICERS, POOL, START
from .samguk_story import EPISODES, LAST, MISSIONS, RAID_STAGE

REWARDS = (20, 100)
CAMPS_A_DAY = 3
LOGS = 20
# 장수마다 얻는 경험치
EXP_CAMP, EXP_JOIN = 150, 150


def reward_for(n):
    return REWARDS[n == 0 or MISSIONS[n] == LAST]


class Conflict(Exception):
    pass


def world_enabled():
    return enabled('SAMGUK_WORLD_ENABLED') and enabled('SAMGUK_CAMPAIGN_ENABLED') and samguk.public()


def require(ok, message='선택한 항목이나 보유 수량을 확인해 주세요.'):
    if not ok:
        raise samguk.GameError(message)


def whole(value, high, low=0):
    """화면이 보낸 정수. 참·거짓은 정수로 치지 않아요."""
    require(type(value) is int and low <= value < high)
    return value


def owned(s, code):
    require(isinstance(code, str) and code in s['owned'], '보유한 장수를 골라 주세요.')
    return code


def fresh(user, now):
    roster = dict.fromkeys(START, 1)
    seen = []
    for code, date, count in SamgukCodex.objects.filter(user=user).values_list(
            'general', 'first_recruited', 'times_recruited'):
        if code in OFFICERS and not OFFICERS[code].get('hidden'):
            seen.append(code)
            if date or count:
                roster[code] = max(1, count)
    return dict(v=convert.VERSION, team=START.copy(), types=[battle.natural(c) for c in START], men=[1500]*3, t=2, captain=None,
                presets={}, owned=list(roster), seen=seen, recruits=roster, cards={}, stars={}, exp={}, limits={}, scenes=[],
                level=0, stage=0, points=0, logs=[], first=True, count=0, target='guanyu', stamps=0, history=[],
                scrolls=0, heroes=0, welcome=dict(claimed=0, last=None), estate=estate.fresh(now))


# ── 편성 ──
def remember_plan(s, plan):
    """화면의 편성을 확인하고 저장해요. 병사는 백 명 단위이고 한 장수가 6분의 1에서 절반까지 맡아요."""
    require(isinstance(plan, dict) and set(plan) <= {'team', 'types', 'men', 't', 'captain', 'stage', 'target'})
    s.update(check_plan(s, {**{k: s[k] for k in ('team', 'types', 'men', 't', 'captain')}, **plan}))
    if 'stage' in plan:
        s['stage'] = whole(plan['stage'], min(enabled('SAMGUK_CHAPTER_LIMIT'), s['level']//10+1)*10)
    if 'target' in plan:
        require(plan['target'] in POOL[4])
        s['target'] = plan['target']


def check_plan(s, plan):
    require(isinstance(plan, dict) and {'team', 'types', 'men', 't', 'captain'} <= set(plan))
    team, types, men = plan['team'], plan['types'], plan['men']
    require(isinstance(team, list) and len(team) == 3 and all(isinstance(c, str) and c in s['owned'] for c in team)
            and len(set(team)) == 3, '서로 다른 보유 장수 셋을 골라 주세요.')
    require(isinstance(types, list) and len(types) == 3 and all(type(t) is int and t in range(3) for t in types))
    require(isinstance(men, list) and len(men) == 3 and all(type(m) is int and 100 <= m <= 99_900 and m % 100 == 0 for m in men))
    total = sum(men)
    require(all(total <= 6*m+500 and 2*m <= total+100 for m in men), '한 장수는 출전 병력의 6분의 1에서 절반까지 맡을 수 있어요.')
    require(plan['captain'] is None or plan['captain'] in team)
    return dict(team=team, types=types, men=men, t=whole(plan['t'], 3), captain=plan['captain'])


def grow_of(s, team):
    """장수마다 [성급, 레벨, 돌파, 일기토 기술]"""
    rows = []
    for c in team:
        star = growth.star_of(OFFICERS[c], s, c)
        rows.append([star, growth.progress(star, s['exp'].get(c, 0))[0], s['limits'].get(c, 0), s.get('duelGear', {}).get(c)])
    return rows


def my_side(s, plan=None):
    p = plan or s
    return dict(team=p['team'], types=p['types'], men=p['men'], t=p['t'], captain=p['team'].index(p['captain']) if p['captain'] else None,
                grow=grow_of(s, p['team']), camps=[estate.level(s['estate'], k) for k in estate.CAMPS])


def check_men(s, practice):
    total, e = sum(s['men']), s['estate']
    require(total <= estate.send_cap(e), f'한 판에 {estate.send_cap(e):,}명까지 데려갈 수 있어요.')
    require(practice or total <= e['army']['n'], '병사가 모자라요. 징병하거나 데려갈 인원을 줄여 주세요.')


def learn(s, gains, cap=False):
    """경험치를 더해요. cap 이면 승급에 필요한 만큼까지만 쌓여요(훈련장)."""
    for code, amount in gains.items():
        star = growth.star_of(OFFICERS[code], s, code)
        if star < growth.STAR_MAX:
            have = s['exp'].get(code, 0)
            s['exp'][code] = round(max(have, min(growth.NEED[star], have+amount)) if cap else have+amount, 2)


def promote(s, code):
    star = growth.star_of(OFFICERS[owned(s, code)], s, code)
    require(star < growth.STAR_MAX and s['exp'].get(code, 0) >= growth.NEED[star], '경험치를 다 채우면 승급할 수 있어요.')
    s['exp'][code] = round(s['exp'][code]-growth.NEED[star], 2)
    s['stars'][code] = star+1
    if star+1 == growth.STAR_MAX:
        s['exp'].pop(code)
        s['estate']['yard'] = [None if seat and seat['c'] == code else seat for seat in s['estate']['yard']]
    return dict(code=code, star=star+1)


def limit_break(s, code):
    step = s['limits'].get(owned(s, code), 0)+1
    require(step <= growth.LIMIT_MAX, '이미 마지막 돌파까지 마쳤어요.')
    require(s['cards'].get(code, 0) >= step, f'{step}돌파에는 같은 장수 카드 {step}장이 필요해요.')
    s['cards'][code] -= step
    s['limits'][code] = step
    return dict(code=code, limit=step, spent=step)


# ── 객잔 ──
def hero_pick(s):
    """영웅패: 보유하지 않은 3·4성 중 한 명. 객잔 확률 3성 12 : 4성 3 을 그대로 80 : 20 으로 나눠요."""
    first = 4 if secrets.randbelow(5) == 0 else 3
    for tier in (first, 7 - first):
        pool = [k for k in POOL[tier] if k not in s['owned']]
        if pool:
            return secrets.choice(pool)
    raise samguk.GameError('보유하지 않은 3성 이상 장수가 없어요. 영웅패는 그대로 남아요.')


def obtain(s, ticket, item=None):
    if ticket is not None:
        require(ticket in POOL[1]+POOL[2] and ticket not in s['owned'] and s['stamps'] >= 5)
        s['stamps'] -= 5
        code = ticket
    elif item == 'hero':
        require(s.get('heroes', 0) >= 1)
        code = hero_pick(s)
        s['heroes'] -= 1
        if code == s['target']:
            s['count'] = 0
    elif s['first']:
        # 노식은 초빙서, 영입점, 지정 횟수를 소모하지 않아요.
        code = 'luzhi'
        s['first'] = False
        if s['stage'] == 0 and s['level'] == 1:
            s['stage'] = 1
    else:
        if item == 'scroll':
            require(s.get('scrolls', 0) >= 1)
            s['scrolls'] -= 1
        else:
            require(s['points'] >= 100)
            s['points'] -= 100
        roll = secrets.randbelow(100)
        tier = 1 + (roll >= 50) + (roll >= 85) + (roll >= 97)
        code = s['target'] if s['count'] >= 29 else secrets.choice(POOL[tier])
        s['count'] = 0 if code == s['target'] else s['count'] + 1
    return recruit(s, code)


def recruit(s, code):
    dup = code in s['owned']
    if dup:
        s['stamps'] += 1
        s['cards'][code] = s['cards'].get(code, 0)+1
    else:
        s['owned'].append(code)
    s['recruits'][code] = s['recruits'].get(code, int(dup))+1
    s['history'] = [code, *s['history'][:19]]
    return dict(code=code, dup=dup)


def draw_ten(s, item):
    require(item in (None, 'scroll'))
    require(s.get('scrolls', 0) >= 10 if item == 'scroll' else s['points'] >= 1000)
    bonus = obtain(s, None) if s['first'] else None
    return dict(cards=[obtain(s, None, item) for _ in range(10)], bonus=bonus, item=item)


def use_pass(s, value, stamp):
    require(isinstance(value, list) and len(value) == 2)
    kind, code = value
    require(kind in ('selectors', 'unseen', 'brothers') and s.get(kind, 0) > 0)
    if kind == 'unseen':
        pool = [k for k in POOL[4] if k not in s['owned']]
        require(code is None and pool)
        code = secrets.choice(pool)
    elif kind == 'brothers':
        require(stamp >= rally.LAUNCH and code in rally.BROTHERS and not s.get('rally', {}).get('brother'))
        s.setdefault('rally', {})['brother'] = code
    else:
        require(code in POOL[4])
    s[kind] -= 1
    return dict(recruit(s, code), item=kind)


@transaction.atomic
def grant(user, scrolls=0, heroes=0, reason=''):
    """운영 이벤트 지급. 캠페인을 시작하지 않은 계정은 건너뛰어요(False)."""
    row = SamgukCampaign.objects.select_for_update().filter(user=user).first()
    if row is None:
        return False
    s = row.state
    s['scrolls'] = s.get('scrolls', 0) + scrolls
    s['heroes'] = s.get('heroes', 0) + heroes
    row.revision += 1
    row.save(update_fields=['state', 'revision', 'updated_at'])
    row.entries.create(revision=row.revision, action='grant', balance=s['points'], delta=0,
                       result=dict(scrolls=scrolls, heroes=heroes, reason=reason))
    return True


def friends(user):
    # Both directions must still be accepted. Only a designated envoy is public.
    accepted = SamgukFriend.objects.filter(status='accepted')
    outgoing = accepted.filter(from_user=user).values('to_user_id')
    incoming = accepted.filter(to_user=user).values('from_user_id')
    return SamgukCampaign.objects.filter(user_id__in=outgoing, user__is_active=True).filter(
        user_id__in=incoming).exclude(user=user)


def visits(user):
    """지원군을 보내 줄 수 있는 친구의 성과 대표 장수"""
    from .samguk_world import identity
    rows = friends(user).filter(fort__isnull=False).select_related('fort').annotate(envoy=KeyTextTransform('envoy', 'state')).defer('state')
    return [dict(id=row.fort.pk, name=identity(row.fort), envoy=row.envoy) for row in rows if row.envoy in OFFICERS]


def helper(s, user):
    """불러 둔 지원군(장수 코드). 하루 한 번만 오고, 그사이 친구가 아니게 됐으면 오지 않아요."""
    if s.get('guest') and s.get('aided') != s['day']:
        code = next((c['envoy'] for c in visits(user) if c['id'] == s['guest']), None)
        s['guest'] = None
        if code:
            s['aided'] = s['day']
        return code


def aid_of(code):
    """지원군의 크기: 데려간 병사의 몇 %가 더 따라오는지"""
    return round(3+OFFICERS[code]['lead']/20, 1) if code else 0


CARD_STAGES = (3, 6, 10, 15, 20, 30, 50, 100, 150, 200)
FEEDBACK_REWARD = 300
FEEDBACK_LIMIT = 200


def feedback_text(value):
    if (not isinstance(value, str) or len(value) > FEEDBACK_LIMIT or
            sum(ch.isalnum() for ch in value) < 2 or '\x00' in value or
            any(0xd800 <= ord(ch) <= 0xdfff for ch in value)):
        raise samguk.GameError(f'글자나 숫자를 2자 이상 포함해 {FEEDBACK_LIMIT}자 이내로 적어 주세요.')
    return value.strip()


def feedback(s, user, value):
    text = feedback_text(value)
    # execute() holds the campaign lock. Never copy the message into the game ledger.
    inbox = SiteFeedback.objects.filter(user=user, source=SiteFeedback.Source.GAME, page='samguk_home')
    if inbox.filter(text=text).exists():
        raise samguk.GameError('이미 받은 의견이에요. 다른 내용을 적어 주세요.')
    SiteFeedback.objects.create(user=user, source=SiteFeedback.Source.GAME, page='samguk_home', text=text)
    reward = 0 if s.get('feedbackRewarded') else FEEDBACK_REWARD
    s['feedbackRewarded'] = True
    s['points'] += reward
    return dict(reward=reward)


def card_reward(s, code):
    require(OFFICERS[owned(s, code)]['tier'] <= 2 and s['limits'].get(code, 0) < growth.LIMIT_MAX)
    claimed = s.get('cardClaims', 0)
    require(claimed < len(CARD_STAGES) and s['level'] >= CARD_STAGES[claimed])
    s['cardClaims'] = claimed + 1
    s['recruits'][code] = s['recruits'].get(code, 1) + 1
    s['cards'][code] = s['cards'].get(code, 0) + 1
    return dict(code=code, milestone=CARD_STAGES[claimed])


# ── 전투 ──
def settle_battle(s, a, *, free=False, exp=0, loot=0, sent=None):
    """전투 뒤처리: 쓰러진 병사, 경험치, 군량. 결과를 a['report'] 에 적어요."""
    lost, back = estate.spend(s['estate'], sent or sum(s['men']), sum(a['left'][:3]), a['win'], free)
    learn(s, dict.fromkeys(a['ids'][:3], exp))
    grain = estate.gain(s['estate'], estate.loot(s['estate'], loot)) if loot else 0
    a['report'] = dict(practice=False, lost=lost, back=back, exp=exp, grain=grain)


def deploy(s, user, practice):
    n = s['stage']
    practice = practice or n > s['level']
    check_men(s, practice)
    first = not practice and n == s['level']
    guest = helper(s, user) if first else None                  # 지원군은 아직 이기지 못한 전투에만 와요
    me, seed = my_side(s), secrets.randbits(48)
    a = battle.stage_war(n, me, seed=seed, aid=aid_of(guest))
    a.update(stage=n, guest=guest)
    reward = 0
    if practice:
        a['report'] = dict(practice=True, lost=0, back=0, exp=0, grain=0)
    else:
        win, chapter = a['win'], n//10+1
        settle_battle(s, a, free=n < 4 and first and win, loot=4 if first and win else 0,
                      exp=(100+20*chapter if first else 30+3*chapter) if win else 30)
        missions.count(s, 'fight')
        if first and win:
            reward = reward_for(n)
            s['points'] += reward
            s['level'] += 1
    if not a['win']:
        a['advice'] = battle.advice(lambda side, k: battle.stage_war(n, side, seed=seed+k, aid=aid_of(guest), log=False),
                                    me, battle.stage_side(n, me['team']), a, seed)
    for k in a['ids']:
        if k in OFFICERS and k not in s['seen']:
            s['seen'].append(k)
    for part in (3, 4 if a['win'] else 5):
        for line in EPISODES[n][('before', 'win', 'loss')[part-3]]:
            if line[0] not in s['seen']:
                s['seen'].append(line[0])
        key = f'{n}-{part}'
        if key not in s['scenes']:
            s['scenes'].append(key)
    return dict(stage=n, reward=reward, win=a['win'], practice=practice, battle=a)


def camp_side(s, run):
    """산채의 도적 셋. 날마다, 판마다 편성이 바뀌고 병사는 내 본채 단계에 맞춰요."""
    rng = Random(f'{s["day"]}:{run}')
    team = rng.sample([c for c in battle.FOES if c.startswith('npc_bandit')], 3)
    hall = estate.level(s['estate'], 'hall')
    return dict(team=team, types=[rng.randrange(3) for _ in team], t=rng.randrange(3), captain=0,
                men=battle.spread(estate.send_cap(s['estate'])*(1.3+.05*hall), [1]*3))


def camp(s):
    run = s['daily'].get('camp', 0)
    require(run < CAMPS_A_DAY, '오늘은 산채를 세 번 모두 쳤어요. 오전 6시에 다시 나타나요.')
    check_men(s, False)
    foe = camp_side(s, run)
    a = battle.war(my_side(s), foe, seed=secrets.randbits(48), place='dingjun' if run else 'yiling', title='산채 토벌', style=run % 4)
    settle_battle(s, a, exp=EXP_CAMP if a['win'] else EXP_CAMP//3, loot=3 if a['win'] else 0)
    missions.count(s, 'camp')
    missions.count(s, 'fight')
    return dict(win=a['win'], battle=a)


def chase(s, foe, title, place, style):
    """토벌과 관문: 병사를 쓰지 않고, 적 병사를 얼마나 쓰러뜨렸는지로 0~500점을 매겨요."""
    a = battle.war(my_side(s), foe, seed=secrets.randbits(48), place=place, title=title, style=style)
    learn(s, dict.fromkeys(a['ids'][:3], EXP_JOIN))
    score = round(500*(1-sum(a['left'][3:])/sum(a['men'][3:])))
    a.update(score=score, report=dict(practice=True, lost=0, back=0, exp=EXP_JOIN, grain=0))
    return a


def season_status(s):
    army = s.get('army')
    if army is None:
        return 0
    rows = SamgukCampaignEntry.objects.filter(action='raid', result__season=s['season'],
                                              result__army=army)
    return rows.aggregate(total=Sum(Cast('result__damage', IntegerField())))['total'] or 0


def raid(s):
    require(s.get('army') is not None and s.get('raidDay') != s['day'])
    foe = battle.stage_side(RAID_STAGE, s['team'])
    foe['men'] = battle.spread(2*estate.send_cap(s['estate']), foe['men'])
    a = chase(s, foe, '장안 토벌', battle.battlefield(RAID_STAGE), 3)
    s['raidDay'] = s['day']
    s['contribution'] += a['score']
    return dict(army=s['army'], season=s['season'], damage=a['score'], battle=a)


def recent_recruits(row):
    """Read existing transactions in reverse draw order, including free recruits."""
    entries = row.entries.filter(action__in=('draw', 'drawTen', 'passUse', 'hero', 'redeem'))
    items = []
    for stamp, result in entries.order_by('-revision').values_list('created_at', 'result')[:20]:
        cards = result.get('cards', [result])
        if result.get('bonus'):
            cards = [result['bonus'], *cards]
        for card in reversed(cards):
            items.append(dict(code=card['code'], at=int(stamp.timestamp()*1000)))
            if len(items) == 20:
                return items
    return items


# ── 명령 ──
def pair(value):
    require(isinstance(value, list) and len(value) == 2)
    return value


def on_estate(s, op, value, now):
    e = s['estate']
    if op == 'build':
        require(isinstance(value, list) and len(value) == 3 and isinstance(value[0], str))
        return estate.build(e, *value, now)
    if op == 'raise':
        return estate.upgrade(e, value, now)
    if op == 'wall':
        return estate.wall(e, value)
    if op == 'move':
        require(isinstance(value, list) and len(value) == 3)
        return estate.move(e, *value)
    if op == 'remove':
        return estate.remove(e, value)
    if op == 'collect':
        missions.count(s, 'collect')
        return estate.collect(e, value)
    if op == 'levy':
        return estate.levy(e, value)
    if op == 'train':
        slot, code = pair(value)
        if code is not None:
            require(growth.star_of(OFFICERS[owned(s, code)], s, code) < growth.STAR_MAX, '5성 장수는 더 배울 것이 없어요.')
            missions.count(s, 'train')
        return estate.seat(e, slot, code, now)
    # appoint: 농관과 병관
    farm, camp_ = pair(value)
    for code in (farm, camp_):
        require(code is None or owned(s, code))
    require(not farm or farm != camp_, '한 장수는 한 자리만 맡을 수 있어요.')
    e['gov'] = [farm, camp_]
    e['bonus'] = [OFFICERS[c]['pol']//5 if c else 0 for c in e['gov']]
    return dict(governors=value)


ESTATE = {'build', 'raise', 'wall', 'move', 'remove', 'collect', 'levy', 'train', 'appoint'}


def command(s, op, value, now, user):
    if op in ESTATE:
        return on_estate(s, op, value, now)
    if op == 'savePreset':
        s['presets'][str(whole(value, 3))] = {key: s[key] for key in ('team', 'types', 'men', 't', 'captain')}
        return dict(preset=value)
    if op == 'promote':
        return promote(s, value)
    if op == 'limit':
        return limit_break(s, value)
    if op in ('duelRoll', 'duelEquip'):
        return duels.train(s, op, value)
    if op in ('legend', 'side', 'rumor'):
        return quests.action(s, op, value)
    if op == 'feedback':
        return feedback(s, user, value)
    if op == 'card':
        return card_reward(s, value)
    if op == 'mission':
        require(value is None or isinstance(value, str))
        return missions.claim(s, value)
    if op == 'join':
        require(s.get('army') is None)
        s['army'] = whole(value, 3)
        return dict(army=value, season=s['season'])
    if op == 'raid':
        return raid(s)
    if op == 'camp':
        return camp(s)
    if op == 'prize':
        require(s['contribution'] > 0 and not s['prize'] and season_status(s) >= 1500)
        s.update(prize=True, points=s['points']+100)
        return dict(season=s['season'], army=s['army'], reward=100)
    if op == 'fight':
        require(value in (None, 'practice'))
        return deploy(s, user, value == 'practice')
    if op == 'redeem':
        require(isinstance(value, str))
        return obtain(s, value)
    if op == 'draw':
        require(value in (None, 'scroll') and not (s['first'] and value == 'scroll'))
        return obtain(s, None, value)
    if op == 'drawTen':
        return draw_ten(s, value)
    if op == 'hero':
        return obtain(s, None, 'hero')
    if op == 'bond':
        name, members, reward = BONDS[whole(value, len(BONDS))]
        require(value not in s.setdefault('bonds', []) and set(members) <= set(s['owned']))
        s['bonds'].append(value)
        s['points'] += reward
        return dict(bond=name, reward=reward)
    if op == 'envoy':
        s['envoy'] = None if value is None else owned(s, value)
        return dict(envoy=value)
    if op == 'invite':
        require(value is None or (type(value) is int and s.get('aided') != s['day']
                                  and any(c['id'] == value for c in visits(user))))
        s['guest'] = value
        return dict(invited=value)
    if op == 'showcase':
        require(value is None or OFFICERS[owned(s, value)]['tier'] >= 3)
        s['display'] = value
        return dict(display=value)
    require(op == 'plan')
    return {}


def replay(row, value):
    entry = row.entries.filter(revision=whole(value, 2**63)).first()
    require(entry and entry.result.get('replay'), '보관 기간이 지난 전투예요. 최근 스무 판까지 다시 볼 수 있어요.')
    return dict(id=value, rec=battle.unpack(entry.result['replay']))


def keep_log(row, s, op, result):
    """전투 요약은 상태에, 화면용 기록은 처리 기록에 둬요. 목록에서 밀려난 기록은 지워 자리를 비워요."""
    a = result.pop('battle')
    rec = a.pop('rec')
    stage, finals = a.get('stage'), s.setdefault('finals', {})
    final = op == 'fight' and a['win'] and MISSIONS[stage] == LAST and str(stage//10+1) not in finals
    if final:
        finals[str(stage//10+1)] = row.revision
    old = [log['id'] for log in s['logs'][LOGS-1:] if log['id'] not in finals.values()]
    s['logs'] = [dict(a, id=row.revision, op=op), *s['logs'][:LOGS-1]]
    for entry in row.entries.filter(revision__in=old):
        entry.result.pop('replay', None)
        entry.save(update_fields=['result'])
    return dict(a, id=row.revision, op=op, rec=rec), dict(result, replay=battle.pack(rec))


def load(row, user, stamp):
    """날짜가 바뀐 일과 그동안 흐른 시간을 반영해요. 저장할 것이 생겼으면 True 를 돌려줘요."""
    now, day, s = int(stamp.timestamp()*1000), samguk.game_day(stamp), row.state
    if s.get('v') != convert.VERSION:
        convert.campaign(row, now)
        s = row.state
    if s.get('day') != day.isoformat():
        s.update(day=day.isoformat(), daily={})
    season = (day-timedelta(days=day.weekday())).isoformat()
    if s.get('season') != season:
        s.update(season=season, army=None, contribution=0, raidDay=None, prize=False)
    learn(s, estate.settle(s['estate'], now), cap=True)
    return now, day


@transaction.atomic
def execute(user, data):
    require(isinstance(data, dict) and set(data) <= {'op', 'revision', 'plan', 'value'})
    op, value = data.get('op'), data.get('value')
    require(isinstance(op, str))
    world = other = None
    if world_enabled():
        from . import samguk_world as world
    if op == 'world':
        require(world and isinstance(value, dict))
        other = world.lock_pair(user, value)
    campaigns = SamgukCampaign.objects.select_for_update()
    row = campaigns.filter(user=user).first()
    if row is None:
        # 아직 잠글 행이 없으니, 첫 방문끼리는 회원 행으로 줄을 세워요.
        get_user_model().objects.select_for_update().only('pk').get(pk=user.pk)
        row, _ = campaigns.get_or_create(
            user=user, defaults={'state': lambda: fresh(user, int(timezone.now().timestamp()*1000))})
    stamp = timezone.now()
    now, day = load(row, user, stamp)
    s, result, fort = row.state, {}, None
    if world:
        fort = world.ensure(row)
    if op == 'sync':
        quests.sync(s, user)
        s['stage'] = min(s['stage'], enabled('SAMGUK_CHAPTER_LIMIT')*10-1, (s['level']//10+1)*10-1)
        before = s['points']
        paid = missions.pay_site(s, user, day)
        if paid:
            row.revision += 1
            row.entries.create(revision=row.revision, action='claim', balance=s['points'], delta=s['points']-before,
                               result=dict(site=[list(p) for p in paid]))
        row.save(update_fields=['state', 'revision', 'updated_at'])
    elif op == 'replay':
        result = replay(row, value)
    elif op == 'recent':
        result = dict(items=recent_recruits(row))
    elif op == 'suggest':
        result = recommend(s, value)
    elif op == 'world':
        result = world.command(row, fort, other, data, stamp)
    elif op != 'events':
        if type(data.get('revision')) is not int or data['revision'] != row.revision:
            raise Conflict
        s.pop('moved', None)                                    # 새 규칙 안내는 첫 행동을 하면 그만 보여요
        if data.get('plan') is not None:
            remember_plan(s, data['plan'])
        if 'legends' not in s:
            quests.sync(s, user)
        before = s['points']
        if op == 'eventClaim':
            result = rally.claim(s, user, stamp, value)
        elif op == 'passUse':
            result = use_pass(s, value, stamp)
        else:
            result = command(s, op, value, now, user)
        row.revision += 1
        stored = result
        if 'battle' in result:
            if op == 'fight':
                rally.record_battle(s, result['battle'], stamp)
                if not result['practice']:
                    quests.advance(s, result['battle'])
            played, stored = keep_log(row, s, op, result)
            result = dict(result, battle=played)
        if op != 'plan':
            quests.advance(s)
            row.entries.create(revision=row.revision, action=op, balance=s['points'], delta=s['points']-before, result=stored)
        row.save(update_fields=['state', 'revision', 'updated_at'])
    if fort and op not in ('world', 'plan', 'replay', 'recent', 'suggest'):
        world.refresh(fort, s)
        result['fort'] = world.summary(fort, s)
    if op in ('sync', 'join', 'raid', 'prize'):
        result['total'] = season_status(s)
    if op in ('sync', 'envoy', 'invite'):
        result['cities'] = visits(user)
    if op in ('events', 'eventClaim'):
        result['events'] = rally.board(s, user, stamp)
    if op in ('replay', 'recent', 'suggest', 'plan'):
        return dict(state=None, revision=row.revision, now=now, result=result)
    return dict(state=s, revision=row.revision, now=now, missions=missions.board(s), result=result)


def recommend(s, value):
    """추천대로 나누기. 상대의 병종과 인원만 보고 정해요."""
    require(isinstance(value, dict) and set(value) == {'team', 'types', 'men', 'total'})
    team, types, men = value['team'], value['types'], value['men']
    require(isinstance(team, list) and len(team) == 3 and all(isinstance(c, str) and c in s['owned'] for c in team))
    require(isinstance(types, list) and isinstance(men, list) and 1 <= len(types) == len(men) <= 3
            and all(type(t) is int and t in range(3) for t in types) and all(type(m) is int and 0 < m < 10**6 for m in men))
    total = whole(value['total'], estate.send_cap(s['estate'])+1, 300)
    return battle.suggest(team, dict(types=types, men=men), total//100*100)
