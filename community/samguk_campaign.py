"""Account-bound campaign. Clients submit choices, never balances or combat results."""
import math
import secrets
from django.conf import settings
from collections import Counter
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum, IntegerField
from django.db.models.functions import Cast
from django.utils import timezone

from common.game_controls import enabled
from common.models import SiteFeedback
from . import samguk, samguk_quests as quests
from .models import SamgukActivity, SamgukCampaign, SamgukCampaignEntry, SamgukCodex, SamgukFriend
from .samguk_campaign_battle import BONDS, OFFICERS, START, STAGES, fight as simulate
from .samguk_story import RAID_STAGE, MISSIONS, LAST, EPISODES
from .samguk_strategy import ORDERS, permits, preset
from . import samguk_duel as duels, samguk_rally as rally

REWARDS = (20, 100)


def reward_for(n):
    return REWARDS[n == 0 or MISSIONS[n] == LAST]


def engine():
    if getattr(settings, 'SAMGUK_SKILLS_V9', False):
        return 9
    return 8 if enabled('SAMGUK_BATTLE_V8') else 7


def support_power(guest):
    if not guest:
        return 0
    lead = OFFICERS[guest]['lead']
    return 3 + (lead/20 if engine()>=8 else lead//20)


def fight(*args, **kwargs):
    return simulate(*args, engine=engine(), **kwargs)


KINDS = ('창병', '방패병', '궁병')
CREDITS = (('checkin', 1, 60), ('column', 1, 40), ('column', 2, 40), ('comment', 1, 20))
POOL = {t: [k for k, g in OFFICERS.items() if not g.get('hidden') and g['tier'] == t] for t in range(1, 5)}


class Conflict(Exception):
    pass


def world_enabled():
    return enabled('SAMGUK_WORLD_ENABLED') and enabled('SAMGUK_CAMPAIGN_ENABLED') and samguk.public()


def require(ok):
    if not ok:
        raise samguk.GameError('선택한 항목이나 보유 수량을 확인해 주세요.')


def fresh(user, now):
    roster = dict.fromkeys(START, 1)
    seen = []
    for code, date, count in SamgukCodex.objects.filter(user=user).values_list(
            'general', 'first_recruited', 'times_recruited'):
        if code in OFFICERS and not OFFICERS[code].get('hidden'):
            seen.append(code)
            if date or count:
                roster[code] = max(1, count)
    return dict(team=START.copy(), owned=list(roster), seen=seen, recruits=roster, scenes=[],
                level=0, stage=0, pos=[0, 2, 4], aim=[-1]*3, t=2, captain=None,
                points=0, logs=[], first=True, count=0, target='guanyu', stamps=0, history=[], boss=None,
                scrolls=0, heroes=0, welcome=dict(claimed=0, last=None),
                estate=dict(level=[1]*5, stock=[36, 36, 36, 30], clock=[now]*4, grain=120, plots=list(range(5))))


def period(e, i):
    rates = (4000,3000,2000,1750,1500,1250) if i == 3 else (5000,4000,3000,2700,2400,2100)
    bonus = e.get('bonus', (0,0))[0 if i==3 else 1]
    return rates[e['level'][i]-1]*(100-bonus)//100


def grow(e, now):
    for i in range(4):
        cap = ((120,180,900,3000,7500,16000)[e['level'][3]-1] if i == 3 else
               36 + 12*e['level'][4] + 12*(e['level'][i]-1))
        step = period(e, i)
        if i < 3 and e.get('returning'):
            back = min(cap-e['stock'][i], e['returning'][i])
            e['returning'][i] -= back
            e['stock'][i] += back
        made = max(0, (now-e['clock'][i])//step)
        e['stock'][i] = min(cap, e['stock'][i]+made)
        e['clock'][i] = max(e['clock'][i], now) if e['stock'][i] == cap else e['clock'][i]+made*step


def remember_plan(s, plan):
    require(isinstance(plan, dict) and set(plan) == {'team','stage','t','pos','aim','captain','target','plots'})
    team = plan['team']
    require(isinstance(team, list) and len(team) == 3 and all(k in s['owned'] for k in team)
            and len(set(team)) == 3 and (plan['captain'] is None or plan['captain'] in team))
    for field, choices in [('stage', range(min(enabled('SAMGUK_CHAPTER_LIMIT'),s['level']//10+1)*10)), ('t', range(3))]:
        require(type(plan[field]) is int and plan[field] in choices)
    for field, choices, length in [('aim', (-1,0,2), 3), ('pos', range(6), 3), ('plots', range(5), 5)]:
        values = plan[field]
        require(isinstance(values, list) and len(values) == length and
                all(type(v) is int and v in choices for v in values))
        require(field == 'aim' or len(set(values)) == length)
    require(plan['plots'][4] == 4 and plan['target'] in POOL[4])
    s['estate']['plots'] = plan['plots']
    s.update({k: v for k, v in plan.items() if k != 'plots'})


def breakthrough(s, code):
    require(isinstance(code, str) and code in s['owned'])
    ranks = s.setdefault('ranks', {})
    level = ranks.get(code, 0)
    base = OFFICERS[code]['tier']
    cost = base + level
    spent = level * (2 * base + level - 1) // 2
    require(cost <= 5 and s['recruits'].get(code, 1) - 1 >= spent + cost)
    ranks[code] = level + 1
    return dict(code=code, level=level+1, spent=cost)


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
    cities = []
    public = friends(user).values_list('user_id','user__profile__nickname','user__username',
                                        'state__envoy','state__estate__level','state__estate__plots')
    for uid, nickname, username, envoy, level, plots in public:
        if envoy in OFFICERS:
            cities.append(dict(id=uid, name=nickname or username, envoy=envoy,
                               estate=dict(level=level, plots=plots)))
    return cities


def available_guest(s, user):
    if s['stage'] <= s['level'] and s.get('guest') and s.get('aided') != s['day']:
        return next((c['envoy'] for c in visits(user) if c['id']==s['guest']), None)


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
    require(isinstance(code, str) and code in s['owned'] and OFFICERS[code]['tier'] <= 2)
    require(OFFICERS[code]['tier'] + s.get('ranks', {}).get(code, 0) <= 5)
    claimed = s.get('cardClaims', 0)
    require(claimed < len(CARD_STAGES) and s['level'] >= CARD_STAGES[claimed])
    s['cardClaims'] = claimed + 1
    s['recruits'][code] = s['recruits'].get(code, 1) + 1
    return dict(code=code, milestone=CARD_STAGES[claimed])


def recommend(s, user, raid):
    """Bounded search using the same battle rules and stock as deployment."""
    used = s.get('recommendations', 0)
    stage = RAID_STAGE if raid else s['stage']
    guest = None if raid else available_guest(s, user)
    support = support_power(guest)
    ranks = s.get('ranks', {})
    key = 'raid' if raid else str(stage)
    cache = s.setdefault('suggestions', {})
    fields = ('team', 'pos', 'aim', 't', 'captain', 'cast')
    if engine()==9:
        s.setdefault('leader',-1)
        s.setdefault('policy','now')
        fields += ('leader','policy')
    s.setdefault('cast', 2)
    before = {k: s[k] for k in fields}
    # Only deployable squad counts matter, not individual replacement soldiers.
    stock = [] if raid or stage > s['level'] else [min(3, x//12) for x in s['estate']['stock'][:3]]
    context = [engine(), len(s['owned']), sum(ranks.values()), s.get('cast', 2), support, stock]
    last = cache.get(key)
    if last and last['context'] == context and before in (last['before'], last['choice']):
        s.update(last['choice'])
        return dict(changed=before != last['choice'], remaining=3-used, free=True)
    if used >= 3:
        return dict(reason='오늘 추천을 모두 사용했어요.')
    def strength(k):
        g = OFFICERS[k]
        if context[0] >= 8:
            return 2*g['lead']+g['war']+g['intl']+.5*g['pol']+6*g['tier']+10*ranks.get(k,0)
        return g['hp'] + 6*g['damage'] + g['pol']//3 + 18*ranks.get(k, 0)

    pool = sorted(s['owned'], key=strength, reverse=True)
    teams = [s['team'], pool[:3]]
    for k in [k for k in pool if k not in s['team']][:3]:
        for i in range(3):
            teams.append(s['team'][:i]+[k]+s['team'][i+1:])
    best = choice = None
    routes = ORDERS[stage] if context[0] >= 8 and not raid else ()
    rival = STAGES[stage][2]
    plans = [preset(route) for route in routes]
    seed=secrets.randbits(48) if s.get('duelGear') else 0

    def evaluate(team, pos, aim, tactic, captain, cast=None, leader=-1, policy='now'):
        nonlocal best, choice
        if not permits(routes, tactic, rival, pos, aim, cast or s['cast'],context[0]):
            return
        battle = simulate(stage, team, tactic, pos, aim, captain, support=support, engine=context[0],
                          ranks=ranks, cast=cast or s['cast'],leader=leader,policy=policy,
                          gear=s.get('duelGear'),duel_seed=seed)
        roles = battle['roles'][:3]
        if not raid and stage <= s['level'] and any(
                s['estate']['stock'][i] < 12*roles.count(kind) for i, kind in enumerate(KINDS)):
            return
        frames = battle['frames']
        first, last = frames[0]['hp'], frames[-1]['hp']
        damage = sum(first[3:])-sum(last[3:])
        losses = sum(12-math.ceil(12*last[i]/first[i]) for i in range(3))
        score = (damage if raid else battle['win'], damage, -losses, sum(last[:3]), -len(frames))
        if best is None or score > best:
            best = score
            choice = dict(team=team, pos=pos, aim=aim, t=tactic, cast=cast or s['cast'],
                          captain=team[captain] if captain >= 0 else None)
            if context[0]==9:
                choice.update(leader=leader,policy=policy,cast=s['cast'])

    evaluate(s['team'], s['pos'], s['aim'], s['t'], s['team'].index(s['captain']) if s['captain'] else -1,
             leader=s.get('leader',-1),policy=s.get('policy','now'))
    for team in dict.fromkeys(tuple(t) for t in teams):
        for pos, aim, cast in plans:
            for tactic in range(3):
                evaluate(list(team), pos, aim, tactic, -1, cast)
        for pos in ([0,2,4], [4,0,2], [2,4,0], [1,3,5], [3,1,5], [3,5,1], [0,1,2], [3,4,5]):
            for tactic in range(3):
                evaluate(list(team), pos, [-1]*3, tactic, -1)
    if choice is None:
        return dict(reason='출전할 병력이 부족해요. 충원 후 다시 시도해 주세요.')
    for captain in range(3):
        for lane in (-1, 0, 2):
            evaluate(choice['team'], choice['pos'], [lane]*3, choice['t'], captain, choice['cast'])
    if context[0]==9:
        candidate=choice
        for leader in range(3):
            for policy in ('now','wait'):
                evaluate(candidate['team'],candidate['pos'],candidate['aim'],candidate['t'],-1,
                         leader=leader,policy=policy)
    if context[0] >= 8 and not raid and not best[0]:
        # Concentrate fire and rotate the formation if the regular search found no win.
        from itertools import permutations
        for team in permutations(pool[:5],3):
            for pos, aim, cast in plans:
                for lanes in (aim, [0]*3, [2]*3, [0,2,0]):
                    evaluate(list(team),pos,lanes,(rival+2)%3,-1,cast)
            for pos in ([0,2,4], [3,4,5], [1,3,5], [0,1,2], [0,1,3], [0,1,5]):
                for lane in (0,2,-1):
                    evaluate(list(team),pos,[lane]*3,(STAGES[stage][2]+2)%3,-1,1)
                if pos[1]==1:
                    evaluate(list(team),pos,[2]*3,(STAGES[stage][2]+2)%3,-1,2)
            if best[0]:
                break
    changed = before != choice
    charge = changed and not (last and choice == last['choice'])
    cache[key] = dict(context=context, before=before, choice=choice)
    s.update(choice, recommendations=used+int(charge))
    return dict(changed=changed, remaining=3-s['recommendations'], free=not charge)


def deploy(s, user):
    n = s['stage']
    if engine() >= 8:
        require(permits(ORDERS[n], s['t'], STAGES[n][2], s['pos'], s['aim'], s.get('cast', 2),engine()))
    practice = n > s['level']
    captain = s['team'].index(s['captain']) if s['captain'] else -1
    guest = available_guest(s, user)
    if not practice and s.get('guest') and s.get('aided') != s['day']:
        s['guest'] = None
        if guest:
            s['aided'] = s['day']
    power = support_power(guest)
    a = fight(n, s['team'], s['t'], s['pos'], s['aim'], captain, advise=True, support=power,
              gear=s.get('duelGear'),duel_seed=secrets.randbits(48),
              ranks=s.get('ranks'), cast=s.get('cast', 2),leader=s.get('leader',-1),policy=s.get('policy','now'))
    a['guest'] = guest
    stock = s['estate']['stock']
    lost = [0]*3
    for i, kind in enumerate(a['roles'][:3]):
        j = KINDS.index(kind)
        require(practice or stock[j] >= a['roles'][:3].count(kind)*12)
        lost[j] += 12-math.ceil(12*a['frames'][-1]['hp'][i]/a['frames'][0]['hp'][i])
    support = n < 4 and n == s['level'] and a['win']
    if not practice and not support:
        for j, amount in enumerate(lost):
            stock[j] -= amount
    a['report'] = dict(practice=practice, lost=lost, support=support)
    reward = 0
    if a['win'] and n == s['level']:
        reward = reward_for(n)
        s['points'] += reward
        s['level'] += 1
        if MISSIONS[n] == LAST and n//10 == 0:
            s['boss'] = a
        if MISSIONS[n] == LAST and n//10 == 1:
            s['finale'] = a
    for k in a['ids']:
        if k in OFFICERS and k not in s['seen']:
            s['seen'].append(k)
    for part in (3, 4 if a['win'] else 5):
        for line in EPISODES[n][('before','win','loss')[part-3]]:
            if line[0] not in s['seen']:
                s['seen'].append(line[0])
        key = f'{n}-{part}'
        if key not in s['scenes']:
            s['scenes'].append(key)
    s['logs'] = [a, *s['logs'][:19]]
    if not practice:
        quests.advance(s, a)
    return dict(stage=n, reward=reward, win=a['win'], practice=practice)


def season_status(s):
    army = s.get('army')
    if army is None:
        return 0
    rows = SamgukCampaignEntry.objects.filter(action='raid', result__season=s['season'],
                                              result__army=army)
    return rows.aggregate(total=Sum(Cast('result__damage',IntegerField())))['total'] or 0


def raid(s):
    require(s.get('army') is not None and s.get('raidDay')!=s['day'])
    captain = s['team'].index(s['captain']) if s['captain'] else -1
    battle = fight(RAID_STAGE,s['team'],s['t'],s['pos'],s['aim'],captain,
                   gear=s.get('duelGear'),duel_seed=secrets.randbits(48),
                   ranks=s.get('ranks'), cast=s.get('cast', 2),leader=s.get('leader',-1),policy=s.get('policy','now'))
    first,last = battle['frames'][0],battle['frames'][-1]
    damage = sum(first['hp'][3:])-sum(last['hp'][3:])
    s['raidDay'] = s['day']
    s['contribution'] += damage
    battle['raid'] = damage
    s['logs'] = [battle,*s['logs'][:19]]
    return dict(army=s['army'],season=s['season'],damage=damage)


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


def command(s, op, value, ready, now, user):
    if op == 'savePreset':
        require(type(value) is int and value in range(3))
        # remember_plan has validated the current team and every slot.
        s.setdefault('presets', {})[str(value)] = {
            key: s[key] for key in ('team', 'pos', 'aim', 'captain')
        }
        return dict(tactic=value)
    e = s['estate']
    if op in ('duelRoll','duelEquip'):
        require(engine()==9)
        return duels.train(s,op,value)
    if op in ('legend','side','rumor'):
        return quests.action(s, op, value, engine())
    if op == 'feedback':
        return feedback(s, user, value)
    if op == 'card':
        return card_reward(s, value)
    if op == 'recommend':
        require(value in ('raid', 'stage'))
        return recommend(s, user, value == 'raid')
    if op == 'breakthrough':
        return breakthrough(s, value)
    if op == 'skill':
        require(engine()==9 and isinstance(value,list) and len(value)==2 and
                type(value[0]) is int and value[0] in (-1,0,1,2) and value[1] in ('now','wait'))
        s['leader'],s['policy']=value
        return dict(leader=value[0],policy=value[1])
    if op == 'cast':
        require(type(value) is int and value in (1, 2, 3))
        s['cast'] = value
        return dict(turn=value)
    if op == 'join':
        require(type(value) is int and value in range(3) and s.get('army') is None)
        s['army'] = value
        return dict(army=value,season=s['season'])
    if op == 'raid':
        return raid(s)
    if op == 'prize':
        require(s['contribution']>0 and not s['prize'] and season_status(s)>=1500)
        s.update(prize=True,points=s['points']+100)
        return dict(season=s['season'],army=s['army'],reward=100)
    if op == 'fight':
        return deploy(s,user)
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

    if op == 'claim':
        require(type(value) is int and value in range(4) and ready[value] and value not in s['claimed'])
        s['claimed'].append(value)
        s['points'] += CREDITS[value][2]
        return dict(slot=value, day=s['day'])
    if op == 'harvest':
        amount = e['stock'][3]
        require(amount > 0)
        e['grain'] += amount
        e['stock'][3] = 0
        return dict(grain=amount)
    if op == 'bond':
        require(type(value) is int and value in range(len(BONDS)))
        name, members, reward = BONDS[value]
        require(value not in s.setdefault('bonds',[]) and set(members)<=set(s['owned']))
        s['bonds'].append(value)
        s['points'] += reward
        return dict(bond=name, reward=reward)
    if op == 'appoint':
        require(isinstance(value,list) and len(value)==2 and
                all(k is None or k in s['owned'] for k in value) and
                (not value[0] or value[0]!=value[1]))
        old = [period(e,i) for i in range(4)]
        e['governors'] = value
        e['bonus'] = [OFFICERS[k]['pol']//5 if k else 0 for k in value]
        for i in range(4):
            e['clock'][i] = now-(now-e['clock'][i])*period(e,i)//old[i]
        return dict(governors=value)
    if op == 'upgrade':
        require(type(value) is int and value in range(5))
        price = (100 if value == 4 else 60)*(1,2,12,45,120,0)[e['level'][value]-1]
        require(e['level'][value] < 6 and e['grain'] >= price)
        e['grain'] -= price
        ms = period(e,value) if value!=4 else 0
        e['level'][value] += 1
        if ms:
            e['clock'][value] = now-(now-e['clock'][value])*period(e,value)//ms
        return dict(building=value, level=e['level'][value])
    if op == 'envoy':
        require(value is None or value in s['owned'])
        s['envoy'] = value
        return dict(envoy=value)
    if op == 'invite':
        require(value is None or (type(value) is int and s.get('aided')!=s['day']
            and any(c['id']==value for c in visits(user))))
        s['guest'] = value
        return dict(invited=value)
    if op == 'showcase':
        require(value is None or value in s['owned'] and OFFICERS[value]['tier'] >= 3)
        s['display'] = value
        return dict(display=value)
    require(op == 'plan')
    return {}


@transaction.atomic
def execute(user, data):
    require(isinstance(data, dict) and set(data) <= {'op','revision','plan','value'})
    op = data.get('op')
    require(isinstance(op, str))
    world = None
    other = None
    if world_enabled():
        from . import samguk_world as world
    if op == 'world':
        require(world and isinstance(data.get('value'), dict))
        other = world.lock_pair(user, data['value'])
    campaigns = SamgukCampaign.objects.select_for_update()
    row = campaigns.filter(user=user).first()
    if row is None:
        # A missing campaign has no row to lock. Serialize only first visits on
        # the existing user, then recheck after the other request commits.
        get_user_model().objects.select_for_update().only('pk').get(pk=user.pk)
        row, _ = campaigns.get_or_create(
            user=user, defaults={'state': lambda: fresh(user, int(timezone.now().timestamp()*1000))})
    stamp = timezone.now()
    now = int(stamp.timestamp()*1000)
    day = samguk.game_day(stamp)
    counts = Counter(SamgukActivity.objects.filter(user=user, day=day).values_list('source', flat=True))
    ready = [counts[source] >= threshold for source,threshold,_ in CREDITS]
    s = row.state
    if s.get('day') != day.isoformat():
        s.update(day=day.isoformat(), claimed=[], recommendations=0, suggestions={})
    season = (day-timedelta(days=day.weekday())).isoformat()
    if s.get('season')!=season:
        s.update(season=season,army=None,contribution=0,raidDay=None,prize=False)
    grow(s['estate'], now)
    result = {}
    refresh_fort = op in ('sync', 'draw', 'drawTen', 'passUse', 'redeem', 'hero', 'upgrade', 'breakthrough', 'legend')
    if world and (refresh_fort or op == 'world'):
        fort = world.ensure(row)
    if op == 'sync':
        previous = (len(s['owned']), 'legends' in s, s['stage'])
        quests.sync(s, user)
        s['stage'] = min(s['stage'], enabled('SAMGUK_CHAPTER_LIMIT')*10-1, (s['level']//10+1)*10-1)
        if previous != (len(s['owned']), True, s['stage']):
            row.save(update_fields=['state'])
    if op == 'final':
        key = data.get('value')
        require(isinstance(key,str) and key in s.get('finals',{}))
        result = dict(replay=row.entries.get(pk=s['finals'][key], action='fight').result['replay'])
    elif op == 'world':
        result = world.command(row, fort, other, data, stamp)
    elif op == 'recent':
        result = dict(items=recent_recruits(row))
    elif op not in ('sync', 'events'):
        if type(data.get('revision')) is not int or data['revision'] != row.revision:
            raise Conflict
        remember_plan(s, data.get('plan'))
        if 'legends' not in s:
            quests.sync(s,user)
        before = s['points']
        if op == 'eventClaim':
            result = rally.claim(s, user, stamp, data.get('value'))
        elif op == 'welcome':
            require('welcome' in s)
            result = rally.welcome(s, stamp)
        elif op == 'passUse':
            result = use_pass(s, data.get('value'), stamp)
        else:
            result = command(s, op, data.get('value'), ready, now, user)
        if op == 'fight':
            rally.record_battle(s, stamp)
        if op != 'plan':
            quests.advance(s)
        row.revision += 1
        final = op == 'fight' and result['reward'] and MISSIONS[s['stage']] == LAST
        if final:
            result['replay'] = s['logs'][0]
        row.save(update_fields=['state','revision','updated_at'])
        if op != 'plan':
            entry = row.entries.create(revision=row.revision, action=op, balance=s['points'],
                               delta=s['points']-before, result=result)
            if final:
                s.setdefault('finals', {})[str(s['stage']//10+1)] = entry.pk
                row.save(update_fields=['state'])
                result.pop('replay')
    if world and refresh_fort:
        world.refresh(fort, s)
        result['fort'] = world.summary(fort, s)
    if op in ('sync','join','raid','prize'):
        result['total'] = season_status(s)
    if op in ('sync','envoy','invite'):
        result['cities'] = visits(user)
    if op in ('events', 'eventClaim'):
        result['events'] = rally.board(s, user, stamp)
    # A drag already updated the board. Don't send twenty complete replays with each move.
    return dict(state=None if op == 'plan' else s, revision=row.revision, now=now, ready=ready, result=result)
