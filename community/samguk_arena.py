"""결투장 — 등록한 수비대에 비동기로 도전하는 레이팅 사다리.

world.command 안(캠페인 행 잠금 아래)에서만 실행돼요. 전투 결투는 영지전과 같은 전투를,
대장전은 장수 셋이 차례로 일기토만 겨뤄요. 병력·영입점은 쓰지 않아요.
시즌은 2027-01-01부터 달마다 바뀌고(게임일 기준, 오전 6시), 그 전은 보상 없는 프리시즌이에요.
"""
from datetime import date, timedelta
import re
import secrets

from django.db.models import Case, F, IntegerField, Q, Value, When

from . import samguk, samguk_duel as duels
from .models import SamgukArena as Arena, SamgukArenaMatch as Match, SamgukFriend
from .samguk_campaign import Conflict, engine, require
from .samguk_campaign_battle import CONTESTS, OFFICERS, score
from . import samguk_world as world

MODES = ('전투 결투', '대장전')
K = 32
DAILY = 5
START = 1000
CPU_LIMIT = 1100
RIVAL_COUNT = 5
# 음수는 성 ID와 겹치지 않는 결투장 전용 번호예요. 전적에 남으므로 재사용하지 않아요.
CPU = {
    -1: ('보급대', 880, ['jianyong', 'bocai', 'zhangbao_yt']),
    -2: ('정찰대', 910, ['bocai', 'jianyong', 'zhangliang']),
    -3: ('황건대', 940, ['zhangliang', 'zhangbao_yt', 'bocai']),
    -4: ('의용대', 970, ['liaohua', 'zhoucang', 'jianyong']),
    -5: ('순찰대', 990, ['luzhi', 'liaohua', 'zhangliang']),
    -6: ('수문대', 1010, ['zhujun', 'luzhi', 'liaohua']),
    -7: ('기병대', 1040, ['guosi', 'zhangliang', 'zhoucang']),
    -8: ('선봉대', 1070, ['huaxiong', 'guosi', 'liaohua']),
}
# 대장전은 무력 위주인 '기세' 가중치로 겨뤄요.
ROUNDS = CONTESTS[0][1]
# 대장전 돌파 1단계마다 무력·시작 체력이 올라요. 전투 결투는 영지전처럼 병력으로 반영돼요.
RANK_WAR, RANK_HP = 3, 8
SEASON_ONE = date(2027, 1, 1)
PRIZE_GAMES = 50
PRIZE = dict(heroes=1, scrolls=10)


def season(day):
    return 'pre' if day < SEASON_ONE else f'{day.year}-{day.month:02d}'


def season_days(day):
    """[시작, 끝) 게임일."""
    if day < SEASON_ONE:
        return date(2000, 1, 1), SEASON_ONE
    start = day.replace(day=1)
    return start, (start + timedelta(days=32)).replace(day=1)


def roll(row, key):
    """지난 시즌 줄은 처음 만질 때 새 시즌 점수로 바꿔요. 수비대는 그대로 둬요."""
    if row.season != key:
        row.season, row.rating, row.wins, row.losses = key, START, 0, 0


def delta(mine, theirs, won):
    """Elo. 높은 상대를 이기면 많이, 낮은 상대를 이기면 적게 올라요. 승패마다 최소 1점은 움직여요."""
    change = round(K*(int(won) - 1/(1 + 10**((theirs-mine)/400))))
    return max(1, change) if won else min(-1, change)


def ladder(fort, mode, key):
    row = Arena.objects.select_for_update().get_or_create(fort=fort, mode=mode, defaults=dict(season=key))[0]
    if row.season != key:
        roll(row, key)
        row.save(update_fields=['season', 'rating', 'wins', 'losses'])
    return row


def lineup(team, s):
    require(isinstance(team, list) and len(team) == 3 and len(set(team)) == 3 and
            all(isinstance(k, str) and k in s['owned'] for k in team))
    gear = s.get('duelGear', {}) if engine() == 9 else {}
    return dict(team=team, gear={k: gear[k] for k in team if k in gear},
                ranks={k: s.get('ranks', {}).get(k, 0) for k in team})


def plan(mode, value, s):
    return world.check_plan(value, s) if mode == 0 else lineup(value, s)


def fighter(code, side):
    level = side.get('ranks', {}).get(code, 0)
    return dict(OFFICERS[code], war=OFFICERS[code]['war'] + RANK_WAR*level), 100 + RANK_HP*level, level


def bouts(attack, defense):
    """선봉·중견·대장 순서로 일기토. 먼저 2승하면 끝나고, 승수가 같으면 수비가 지켜요."""
    rows, wins = [], [0, 0]
    for a, b in zip(attack['team'], defense['team']):
        (ga, ha, ra), (gb, hb, rb) = fighter(a, attack), fighter(b, defense)
        ratings = [[score(g, w) for w in ROUNDS] for g in (ga, gb)]
        bout = duels.mounted(dict(codes=[a, b], max=[ha, hb], ranks=[ra, rb]), ratings,
                             (attack['gear'].get(a), defense['gear'].get(b)), secrets.randbits(48),
                             bout=True, health=(ha, hb))
        if bout['winner'] is not None:
            wins[bout['winner']] += 1
        rows.append(bout)
        if 2 in wins:
            break
    return dict(bouts=rows, wins=wins, win=wins[0] > wins[1])


def left(row, day):
    return DAILY - row.used if row.day == day else DAILY


def played(fort, day):
    start, end = season_days(day)
    return Match.objects.filter(attacker__fort=fort, day__gte=start, day__lt=end).count()


def blocked(user_id):
    pairs = SamgukFriend.objects.filter(status='blocked').filter(
        Q(from_user_id=user_id) | Q(to_user_id=user_id)).values_list('from_user_id', 'to_user_id')
    return {b if a == user_id else a for a, b in pairs}


def opponents(me, day, hidden):
    key = season(day)
    mode = me.mode
    base = Arena.objects.filter(mode=mode, defense__isnull=False, fort__campaign__user__is_active=True).exclude(
        fort__campaign__user_id__in=hidden).select_related('fort')
    # 이번 시즌에 아직 겨루지 않은 수비대는 시작 점수로 봐요.
    others = base.exclude(pk=me.pk).annotate(score=Case(
        When(season=key, then=F('rating')), default=Value(START), output_field=IntegerField()))
    near = sorted([*others.filter(score__gte=me.rating).order_by('score', 'pk')[:RIVAL_COUNT],
                   *others.filter(score__lt=me.rating).order_by('-score', '-pk')[:RIVAL_COUNT]],
                  key=lambda r: (abs(r.score-me.rating), r.pk))[:RIVAL_COUNT]
    bots = {}
    if me.rating < CPU_LIMIT:
        # 게임일마다 편성을 바꾸되, 같은 날 점수가 바뀌어도 상대 번호는 유지해요.
        offset = (day.toordinal() + mode) % len(CPU)
        ids = list(CPU)
        for target in (ids[offset:] + ids[:offset])[:RIVAL_COUNT-len(near)]:
            name, rating, team = CPU[target]
            bots[target] = dict(id=target, version=day.toordinal(), name='[컴퓨터] ' + name,
                                rating=rating, team=team, ranks={}, wins=0, losses=0,
                                gain=min(CPU_LIMIT-me.rating, delta(me.rating, rating, True)),
                                risk=delta(me.rating, rating, False))
    return base, near, bots


def board(fort, mode, day, hidden):
    key = season(day)
    me = ladder(fort, mode, key)
    base, near, bots = opponents(me, day, hidden)
    current = base.filter(season=key)
    faced = {peer or cpu for peer, cpu in Match.objects.filter(attacker=me, day=day).values_list(
        'defender_id', 'battle__cpuId')}
    log = []
    for m in Match.objects.filter(Q(attacker=me) | Q(defender=me)).select_related(
            'attacker__fort', 'defender__fort').defer('battle').annotate(
                cpu_name=F('battle__cpuName')).order_by('-created', '-pk')[:10]:
        defend = m.defender_id == me.pk
        peer = m.attacker if defend else m.defender
        log.append(dict(id=m.pk, defend=defend, won=m.win != defend, delta=-m.delta if defend else m.delta,
                        name=world.identity(peer.fort) if peer else m.cpu_name or '떠난 성주', time=world.ms(m.created)))
    fresh = lambda r: r.season == key
    rivals = [dict(id=r.fort_id, version=r.version, name=world.identity(r.fort), rating=r.score,
                   wins=r.wins if fresh(r) else 0, losses=r.losses if fresh(r) else 0,
                   team=r.defense['team'], ranks=r.defense.get('ranks', {}), done=r.pk in faced,
                   gain=delta(me.rating, r.score, True), risk=delta(me.rating, r.score, False))
              for r in near]
    rivals.extend(dict(bot, done=target in faced) for target, bot in bots.items())
    rivals.sort(key=lambda r: abs(r['rating'] - me.rating))
    return dict(mode=mode, name=MODES[mode], rating=me.rating, wins=me.wins, losses=me.losses,
                left=left(me, day), version=me.version, defense=me.defense,
                rank=current.filter(rating__gt=me.rating).count()+1 if me.defense else None,
                rivals=rivals,
                top=[dict(name=world.identity(r.fort), rating=r.rating, wins=r.wins, losses=r.losses, me=r.pk == me.pk)
                     for r in current.order_by('-rating', 'pk')[:10]],
                log=log)


def view(fort, s, now):
    hidden = blocked(fort.campaign.user_id)
    day = samguk.game_day(now)
    key = season(day)
    end = season_days(day)[1]
    return dict(daily=DAILY, start=START, modes=[board(fort, m, day, hidden) for m in range(2)],
                season=dict(key=key, first=SEASON_ONE.isoformat(), last=(end - timedelta(days=1)).isoformat(),
                            games=played(fort, day), goal=PRIZE_GAMES, reward=PRIZE,
                            paid=key in s.get('arenaPrizes', [])),
                rankWar=RANK_WAR, rankHp=RANK_HP)


def mode_of(v):
    mode = v.get('mode')
    require(type(mode) is int and mode in (0, 1))
    return mode


def station(fort, s, v, now):
    world.check(s['level'] >= 3, '전역 1-3을 완료하면 결투장에 참가할 수 있어요.')
    mode = mode_of(v)
    row = ladder(fort, mode, season(samguk.game_day(now)))
    if v.get('version') != row.version:
        raise Conflict
    row.defense = plan(mode, v.get('plan'), s)
    row.version += 1
    row.save(update_fields=['defense', 'version'])


def attack(fort, other, s, v, now):
    """결과와 함께 이번 판으로 받은 시즌 보상(prize)을 돌려줘요. 보상은 기록에 남기지 않아 재시도에 다시 주지 않아요."""
    mode = mode_of(v)
    nonce = v.get('nonce')
    require(isinstance(nonce, str) and re.fullmatch(r'[a-zA-Z0-9_-]{12,64}', nonce))
    day = samguk.game_day(now)
    key = season(day)
    me = ladder(fort, mode, key)
    previous = Match.objects.filter(attacker=me, nonce=nonce).first()
    if previous:
        return dict(previous.battle, delta=previous.delta)
    world.check(me.defense, '내 수비대를 먼저 등록해 주세요.')
    world.check(left(me, day) > 0, '오늘의 도전을 모두 썼어요. 오전 6시에 다시 열려요.')
    today = Match.objects.filter(attacker=me, day=day)
    bot = None
    if world.arena_cpu(v):
        rival = None
        _, _, bots = opponents(me, day, blocked(fort.campaign.user_id))
        bot = bots.get(v['target'])
        world.check(bot and bot['version'] == v.get('version'), '도전 상대가 바뀌었어요. 목록을 다시 열어 주세요.')
        today = today.filter(battle__cpuId=bot['id'])
        rating = bot['rating']
        defense = dict(team=bot['team'], ranks={}, gear={}, pos=[0, 2, 4], t=-bot['id'] % 3,
                       aim=[-1]*3, captain=bot['team'][0])
    else:
        rival = Arena.objects.select_for_update().filter(fort=other, mode=mode).first()
        world.check(rival and rival.defense and v.get('version') == rival.version,
                    '상대 수비대가 바뀌었어요. 목록을 새로 불러와 주세요.')
        today = today.filter(defender=rival)
        roll(rival, key)
        rating, defense = rival.rating, rival.defense
    world.check(not today.exists(), '같은 상대에게는 하루 한 번 도전할 수 있어요.')
    mine = plan(mode, v.get('plan'), s)
    if mode == 0:
        if engine() == 9:
            mine['duelSeed'] = secrets.randbits(48)
        battle = world.fort_battle(mine, defense, day.toordinal() % 4, None if bot else fort, other)
    else:
        battle = bouts(mine, defense)
    won = battle['win']
    change = delta(me.rating, rating, won)
    battle.update(title=MODES[mode], arena=mode, elo=[me.rating, rating])
    if bot:
        change = bot['gain'] if won else bot['risk']
        battle.update(cpuId=bot['id'], cpuName=bot['name'])
    me.rating += change
    me.wins += won
    me.losses += not won
    me.used = DAILY - left(me, day) + 1
    me.day = day
    me.save(update_fields=['rating', 'wins', 'losses', 'used', 'day'])
    if rival:
        rival.rating -= change
        rival.wins += not won
        rival.losses += won
        rival.save(update_fields=['season', 'rating', 'wins', 'losses'])
    Match.objects.create(attacker=me, defender=rival, day=day, created=now, nonce=nonce, win=won,
                         delta=change, battle=battle)
    result = dict(battle, delta=change)
    if key != 'pre' and key not in s.get('arenaPrizes', []) and played(fort, day) >= PRIZE_GAMES:
        s.setdefault('arenaPrizes', []).append(key)
        s['heroes'] = s.get('heroes', 0) + PRIZE['heroes']
        s['scrolls'] = s.get('scrolls', 0) + PRIZE['scrolls']
        result['prize'] = dict(PRIZE, season=key)
    return result


def watch(fort, v):
    item = Match.objects.filter(pk=world.integer(v.get('id'))).filter(
        Q(attacker__fort=fort) | Q(defender__fort=fort)).first()
    world.check(item, '결투 기록을 찾을 수 없어요.')
    defend = item.defender is not None and item.defender.fort_id == fort.pk
    return dict(item.battle, delta=-item.delta if defend else item.delta, defending=defend)
