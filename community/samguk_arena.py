"""결투장 — 등록한 수비대에 비동기로 도전하는 레이팅 사다리.

world.command 안(캠페인 행 잠금 아래)에서만 실행돼요. 삼영전은 장수 셋이 함께 싸우고, 대장전은 한 명씩 나와
이긴 장수가 이어 싸워요. 둘 다 병사 없이 장수만 나서고, 전장은 수비하는 쪽이 골라요.
시즌은 2027-01-01부터 달마다 바뀌고(게임일 기준, 오전 6시), 그 전은 보상 없는 프리시즌이에요.
"""
from datetime import date, timedelta
import re
import secrets

from django.db.models import Case, F, IntegerField, Q, Value, When

from . import samguk, samguk_campaign_battle as rules, samguk_missions as missions
from .models import SamgukArena as Arena, SamgukArenaMatch as Match
from .samguk_campaign import Conflict, grow_of, require, whole
from .samguk_campaign_battle import OFFICERS, PLACES
from .samguk_plaza import blocked_ids
from . import samguk_world as world

MODES = ('삼영전', '대장전')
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


def lineup(mode, value, s, guard=False):
    """화면이 보낸 편성을 확인하고 지금 성장을 함께 적어요. 전장은 수비할 때만 골라요."""
    require(isinstance(value, dict) and set(value) == {'team', 't', *(['captain'] if mode == 0 else []), *(['map'] if guard else [])})
    team, t = value['team'], value['t']
    require(isinstance(team, list) and len(team) == 3 and all(isinstance(c, str) and c in s['owned'] for c in team)
            and len(set(team)) == 3, '서로 다른 보유 장수 셋을 골라 주세요.')
    if mode == 0:
        whole(t, 3)
        require(value['captain'] is None or value['captain'] in team)
    else:
        require(isinstance(t, list) and len(t) == 3 and all(type(x) is int and x in range(3) for x in t))
    require(not guard or value['map'] in PLACES, '싸울 전장을 골라 주세요.')
    return dict(value, grow=grow_of(s, team))


def computer(target):
    """컴퓨터 수비대. 타고난 별 그대로이고 전술과 전장은 번호로 정해요."""
    team, maps = CPU[target][2], [*PLACES]
    return dict(team=team, t=[(i-target) % 3 for i in range(3)], captain=team[0], map=maps[-target % len(maps)],
                grow=[[OFFICERS[c]['tier'], 0, 0, None] for c in team])


def fight(mode, mine, theirs, day):
    seed, title = secrets.randbits(48), MODES[mode]
    if mode:
        return rules.relay(mine, theirs, seed=seed, place=theirs['map'], title=title)
    side = lambda p: dict(p, t=p['t'][0] if isinstance(p['t'], list) else p['t'],
                          captain=p['team'].index(p['captain']) if p['captain'] else None)
    return rules.melee(side(mine), side(theirs), seed=seed, place=theirs['map'], title=title, style=day.toordinal() % 4)


def left(row, day):
    return DAILY - row.used if row.day == day else DAILY


def played(fort, day):
    start, end = season_days(day)
    return Match.objects.filter(attacker__fort=fort, day__gte=start, day__lt=end).count()


def shape(plan):
    """도전하기 전에 보이는 것: 장수와 성급, 전장. 전술과 돌파는 싸워 봐야 알아요."""
    return dict(team=plan['team'], stars=[g[0] for g in plan['grow']], map=plan['map'])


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
            bots[target] = dict(id=target, version=day.toordinal(), name='[컴퓨터] ' + name, rating=rating, wins=0, losses=0,
                                **shape(computer(target)),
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
                cpu_name=F('battle__cpuName'), kept=Q(battle__has_key='replay')).order_by('-created', '-pk')[:10]:
        defend = m.defender_id == me.pk
        peer = m.attacker if defend else m.defender
        log.append(dict(id=m.pk, defend=defend, won=m.win != defend, delta=-m.delta if defend else m.delta,
                        name=world.identity(peer.fort) if peer else m.cpu_name or '떠난 성주', time=world.ms(m.created),
                        kept=bool(m.kept)))                     # 다시 보기는 한 달 동안만 남아요
    fresh = lambda r: r.season == key
    rivals = [dict(id=r.fort_id, version=r.version, name=world.identity(r.fort), rating=r.score,
                   wins=r.wins if fresh(r) else 0, losses=r.losses if fresh(r) else 0,
                   **shape(r.defense), done=r.pk in faced,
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
    hidden = blocked_ids(fort.campaign.user)
    day = samguk.game_day(now)
    key = season(day)
    end = season_days(day)[1]
    return dict(daily=DAILY, start=START, modes=[board(fort, m, day, hidden) for m in range(2)],
                season=dict(key=key, first=SEASON_ONE.isoformat(), last=(end - timedelta(days=1)).isoformat(),
                            games=played(fort, day), goal=PRIZE_GAMES, reward=PRIZE,
                            paid=key in s.get('arenaPrizes', [])))


def mode_of(v):
    return whole(v.get('mode'), 2)


def station(fort, s, v, now):
    world.check(s['level'] >= 3, '전역 1-3을 완료하면 결투장에 참가할 수 있어요.')
    mode = mode_of(v)
    row = ladder(fort, mode, season(samguk.game_day(now)))
    if v.get('version') != row.version:
        raise Conflict
    row.defense = lineup(mode, v.get('plan'), s, guard=True)
    row.version += 1
    row.save(update_fields=['defense', 'version'])


def attack(fort, other, s, v, now):
    """(전투, 새로 싸웠는지). 이번 판으로 시즌 보상을 받으면 prize 를 함께 적어요. 같은 요청을 다시 보내면 저장한 결과만 돌려줘요."""
    mode = mode_of(v)
    nonce = v.get('nonce')
    require(isinstance(nonce, str) and re.fullmatch(r'[a-zA-Z0-9_-]{12,64}', nonce))
    day = samguk.game_day(now)
    key = season(day)
    me = ladder(fort, mode, key)
    previous = Match.objects.filter(attacker=me, nonce=nonce).first()
    if previous:
        return world.shown(previous.battle, delta=previous.delta), False
    world.check(me.defense, '내 수비대를 먼저 등록해 주세요.')
    world.check(left(me, day) > 0, '오늘의 도전을 모두 썼어요. 오전 6시에 다시 열려요.')
    today = Match.objects.filter(attacker=me, day=day)
    bot = None
    if world.arena_cpu(v):
        rival = None
        _, _, bots = opponents(me, day, blocked_ids(fort.campaign.user))
        bot = bots.get(v['target'])
        world.check(bot and bot['version'] == v.get('version'), '도전 상대가 바뀌었어요. 목록을 다시 열어 주세요.')
        today = today.filter(battle__cpuId=bot['id'])
        rating = bot['rating']
        defense = computer(bot['id'])
    else:
        rival = Arena.objects.select_for_update().filter(fort=other, mode=mode).first()
        world.check(rival and rival.defense and v.get('version') == rival.version,
                    '상대 수비대가 바뀌었어요. 목록을 새로 불러와 주세요.')
        today = today.filter(defender=rival)
        roll(rival, key)
        rating, defense = rival.rating, rival.defense
    world.check(not today.exists(), '같은 상대에게는 하루 한 번 도전할 수 있어요.')
    battle = fight(mode, lineup(mode, v.get('plan'), s), defense, day)
    won = battle['win']
    change = delta(me.rating, rating, won)
    battle.update(arena=mode, elo=[me.rating, rating])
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
    Match.objects.create(attacker=me, defender=rival, day=day, created=now, nonce=nonce, win=won, delta=change,
                         battle=world.stored(battle))
    missions.count(s, 'arena')
    result = dict(battle, delta=change)
    if key != 'pre' and key not in s.get('arenaPrizes', []) and played(fort, day) >= PRIZE_GAMES:
        s.setdefault('arenaPrizes', []).append(key)
        s['heroes'] = s.get('heroes', 0) + PRIZE['heroes']
        s['scrolls'] = s.get('scrolls', 0) + PRIZE['scrolls']
        result['prize'] = dict(PRIZE, season=key)
    return result, True


def watch(fort, v):
    item = Match.objects.filter(pk=world.integer(v.get('id'))).filter(
        Q(attacker__fort=fort) | Q(defender__fort=fort)).first()
    world.check(item, '결투 기록을 찾을 수 없어요.')
    defend = item.defender is not None and item.defender.fort_id == fort.pk
    return world.shown(item.battle, delta=-item.delta if defend else item.delta, defending=defend)
