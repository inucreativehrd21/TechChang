"""천하도: 다른 성을 치고, 지키고, 찾아가요. 모든 일은 campaign.execute 의 행 잠금 안에서 서버가 정해요.

- 수비대는 장수 셋의 병종과 병사 비율, 전술, 대표, 전장이에요. 병사를 따로 묶지 않고 본채 단계의 출전 병력만큼 지켜요.
- 진 성은 군량만 조금 잃어요: 하루 한 번, 농장 3시간분까지. 본채가 두 단계 넘게 낮은 성은 칠 수 없어요(초심자 보호).
"""
from collections import Counter
from datetime import timedelta
import re
import secrets
import unicodedata

from django.db.models import Q, Sum, F

from . import (samguk, samguk_campaign_battle as battle, samguk_estate as estate, samguk_growth as growth,
               samguk_missions as missions, samguk_plaza as plaza, samguk_social as social)
from .models import SamgukCampaign, SamgukFort as Fort, SamgukSiege as Siege, SamgukFriend, SamgukGateRun as Gate
from .samguk_campaign import Conflict, chase, check_men, check_plan as check_team, grow_of, load, my_side, require, settle_battle
from .samguk_campaign_battle import OFFICERS, START, CONTESTS

NAMES = ('청하성', '운계성', '도원성', '월영성', '강릉성', '백운성', '소하성', '장림성')
LETTERS = ('좋은 승부였어요. 다음에 다시 겨뤄요!', '마지막까지 아슬아슬했어요.', '다음엔 함께 장안을 공략해요!')
REPLIES = ('한 수 배웠어요!', '다음엔 제가 이길게요.', '다음에는 한편으로 만나요!')
DAY = timedelta(days=1)
ZONE = 24
PAIR = {'attack', 'friend', 'unfriend', 'block', 'unblock', 'spar', 'reply', 'revenge', 'report', 'hide', 'read', 'watch', 'retry', 'arenaAttack',
        'visit', 'greet'}
ARENA = {'arena', 'arenaStation', 'arenaAttack', 'arenaWatch'}
GAP = 2                                                         # 이보다 본채가 낮은 성은 칠 수 없어요
LOOT_HOURS, LOOT_WINS = 3, 2                                    # 이긴 쪽 전리품(농장 시간)과 하루 횟수
LOSS_HOURS, LOSS_FARM, LOSS_STORE = 3, .5, .05                  # 진 쪽이 잃는 몫: 안 거둔 군량의 절반과 창고의 5%, 3시간분까지


def check(ok, message):
    if not ok:
        raise samguk.GameError(message)


def integer(v, high=2**31):
    require(type(v) is int and 0 <= v < high)
    return v


def arena_cpu(payload):
    target = payload.get('target')
    return payload.get('action') == 'arenaAttack' and type(target) is int and target < 0


def lock_pair(user, payload):
    """Every pair locks both campaign rows in PK order, before either fort is read for update."""
    op = payload.get('action')
    require(isinstance(op, str))
    if op not in PAIR or arena_cpu(payload):
        return None
    target = integer(payload.get('target'))
    if not target and op in ('read', 'watch', 'hide', 'retry'):
        return None  # anonymous archived battle
    ids = list(SamgukCampaign.objects.filter(
        Q(user=user) | Q(fort__id=target, user__is_active=True)).order_by('pk').values_list('pk', flat=True))
    check(len(ids) == 2, '상대 영지를 다시 확인해 주세요.')
    other = None
    for pk in ids:
        row = SamgukCampaign.objects.select_for_update().only('pk', 'user_id').filter(pk=pk).first()
        check(row, '거점이 사라졌어요.')
        if row.user_id != user.pk:
            other = row
    check(other, '상대 영지를 찾을 수 없어요.')
    return Fort.objects.select_for_update().get(campaign=other, pk=target)


def ensure(row):
    fort, created = Fort.objects.select_for_update().get_or_create(campaign=row)
    if created:
        fort.name_index = (fort.pk-1) % len(NAMES)
        fort.save(update_fields=['name_index'])
    return fort


def refresh(fort, s):
    """지도에 보일 전력과 본채 단계를 고치고, 등록한 수비대도 지금 장수들의 성장에 맞춰요."""
    best = sorted((strength(s, c) for c in s['owned']), reverse=True)[:3]
    now = dict(power=sum(best), level=estate.level(s['estate'], 'hall'))
    if fort.defense:
        now['defense'] = dict(fort.defense, **backing(s, fort.defense['team']))
    for row in fort.arenas.filter(defense__isnull=False):
        grow = grow_of(s, row.defense['team'])
        if grow != row.defense.get('grow'):
            row.defense['grow'] = grow
            row.save(update_fields=['defense'])
    changed = [key for key, value in now.items() if getattr(fort, key) != value]
    if changed:
        for key in changed:
            setattr(fort, key, now[key])
        fort.save(update_fields=changed)


def strength(s, code):
    """장수 한 명의 전력: 능력치에 성장을 곱한 값"""
    g, (star, level, limit, _) = OFFICERS[code], grow_of(s, [code])[0]
    return round((2*g['lead']+g['war']+g['intl'])*growth.power(g['tier'], star, level)*(1+.02*limit))


def backing(s, team):
    """수비대에 함께 적어 두는 장수의 성장, 병영과 성벽"""
    e = s['estate']
    return dict(grow=grow_of(s, team), camps=[estate.level(e, k) for k in estate.CAMPS], wall=round(estate.wall_level(e), 2))


def region(fort):
    return (fort.pk-1)//ZONE


# 성 이름과 방명록, 채팅에서 함께 쓰는 금칙어예요. 흔한 변형 철자까지 걸러요.
RESTRICTED = re.compile(
    r'시.?발|씨.?발|[시씨쉬쒸쓔씌슈십쌍][발팔벌펄빨바파방빵불블벨밤봉뻘]|[시씨]부[랄럴]|'
    r'[병븅빙등벼멍][신씬싄쉰]|[개깨강][새쌔세쉐색쎄][끼키퀴이기]|새끼|개같|개년|개놈|개소리|'
    r'좆|좃|[졷존죤][나내니만]|지랄|질알|염병|꺼져|닥쳐|닥치|미친|미쳣|미쳤|돌아이|'
    r'멍청|바보|무뇌|한심|쓰레기|찐따|찐타|찌질|호구|빡대가리|대가리|꼴통|못생|'
    r'느금|니엄|네엄|애미|애비|패드립|맘충|한남충|한녀|김치녀|된장녀|틀딱|급식충|잼민|'
    r'장애인|장애우|정신병|병자|저능|지체아|불구자|정박아|짱깨|짱개|쪽바리|깜둥|홍어|전라디언|'
    r'일베|메갈|페미충|외노자|똥꼬충|보지|자지|보빨|씹|섹스|섹수|강간|성폭행|창녀|걸레|'
    r'죽어|죽여|뒤져|뒤질|자살|운영자|관리자|테크창|공식계정|고객센터|어드민|운영진'
)


def fort_name(value):
    check(isinstance(value, str), '성 이름을 입력해 주세요.')
    value = unicodedata.normalize('NFC', value.strip())
    check(re.fullmatch('[가-힣]{2,8}', value), '성 이름은 띄어쓰기 없이 한글 2~8자로 입력해 주세요.')
    folded = re.sub(r'(.)\1+', r'\1', value)
    check(not RESTRICTED.search(value) and not RESTRICTED.search(folded),
          '욕설·비하 표현이나 운영진으로 오해할 이름은 사용할 수 없어요.')
    return value


def identity(fort):
    return (fort.custom_name or NAMES[fort.name_index]) + ' · ' + str(fort.pk) if fort else '떠난 성주'


def ms(stamp):
    return int(stamp.timestamp()*1000) if stamp else 0


def points(fort, s):
    return fort.honor.get('points', 0) if fort.honor.get('week') == s['season'] else 0


def award(fort, s, amount, cap=None):
    if fort.honor.get('week') != s['season']:
        fort.honor = dict(week=s['season'], points=0)
    if cap:
        if fort.honor.get(cap) == s['day']:
            return
        fort.honor[cap] = s['day']
    fort.honor['points'] += amount


DAILY_ATTACKS = 3


def tickets(fort, day):
    losses = fort.honor.get('attack_losses', 0) if str(fort.last_attack) == str(day) else 0
    return max(0, DAILY_ATTACKS - losses)


def summary(fort, s):
    return dict(id=fort.pk, name=identity(fort), zone=region(fort), version=fort.version,
                pending=fort.pending, shield=ms(fort.shield), truce=ms(fort.ceasefire),
                honor=points(fort, s), active=bool(fort.defense), used=not tickets(fort, s['day']),
                tickets=tickets(fort, s['day']), ticketMax=DAILY_ATTACKS)


def defence_of(s, plan):
    """화면이 보낸 수비 편성을 확인하고 지금 성장을 함께 적어요."""
    require(isinstance(plan, dict) and set(plan) == {'team', 'types', 'men', 't', 'captain', 'map'})
    require(plan['map'] in battle.PLACES, '싸울 전장을 골라 주세요.')
    p = check_team(s, {k: v for k, v in plan.items() if k != 'map'})
    return dict(p, map=plan['map'], **backing(s, p['team']))


def guard_side(fort, plan=None):
    """수비대: 비율대로 본채 단계의 출전 병력을 나눠요."""
    d = plan or fort.defense
    return dict(d, men=battle.spread(estate.SEND[0]+estate.SEND[1]*fort.level, d['men']),
                captain=d['team'].index(d['captain']) if d['captain'] else None)


def station(fort, s, plan, now):
    if plan:
        check(s['level'] >= 3, '전역 1-3을 완료하면 교전할 수 있어요.')
        check(not fort.ceasefire or fort.ceasefire <= now, '휴전이 끝나면 다시 등록할 수 있어요.')
        plan = defence_of(s, plan)
    else:
        check(fort.defense, '등록한 수비대가 없어요.')
        fort.ceasefire = now + DAY
    fort.defense = plan
    fort.version += 1
    fort.save()


def guarded(fort):
    """새 규칙의 수비대를 세웠는지. 개편 전 형식은 성주가 들어와 옮길 때까지 없는 셈이에요."""
    return 'types' in fort.defense


def unavailable(me, target, day, now, recent, busy):
    if not guarded(me) or not guarded(target):
        return '중립'
    if me.shield and me.shield > now:
        return '내 성 보호 중'
    if not tickets(me, day):
        return '출정권 소진'
    if target.pending or (target.shield and target.shield > now):
        return '보호 중'
    if target.last_defense and target.last_defense > now-timedelta(hours=2) or busy>=3:
        return '수비 휴식'
    if recent:
        return '재대결 대기'
    if me.level-target.level > GAP:
        return '초심자 보호'
    return ''


def deadline(item):
    return min(item.created + 7*DAY, item.opened + DAY) if item.opened else item.created + 7*DAY


def map_data(me, s, now, zone):
    day = samguk.game_day(now)
    user_id = me.campaign.user_id
    links = SamgukFriend.objects.filter(Q(from_user_id=user_id)|Q(to_user_id=user_id))
    blocked, relations, mine = set(), {}, set()
    for a,b,status in links.values_list('from_user_id','to_user_id','status'):
        uid = b if a==user_id else a
        if status=='blocked':
            blocked.add(uid)
            if a==user_id:
                mine.add(uid)
        else:
            relations[uid] = 'friend' if status=='accepted' else 'sent' if a==user_id else 'received'
    base = Fort.objects.filter(campaign__user__is_active=True).exclude(campaign__user_id__in=blocked)
    last = base.order_by('-pk').values_list('pk', flat=True).first() or me.pk
    zone = min(zone, (last-1)//ZONE)
    pair = Q(attacker=me)|Q(defender=me)
    past = Siege.objects.filter(pair, created__gt=now-3*DAY)
    recent = {b if a==me.pk else a for a,b in past.values_list('attacker_id','defender_id')}
    busy = Counter(Siege.objects.filter(created__gt=now-DAY, defender_id__gt=zone*ZONE,
        defender_id__lte=(zone+1)*ZONE).values_list('defender_id', flat=True))
    cities = []
    for f in base.filter(pk__gt=zone*ZONE, pk__lte=(zone+1)*ZONE).select_related(
            'campaign').defer('campaign__state').order_by('pk'):
        p = guarded(f) and f.defense
        city = dict(id=f.pk, name=identity(f), level=f.level if p or f==me else 1,
                    flag=points(f,s)>=5, relation=relations.get(f.campaign.user_id, ''), far=me.level-f.level,
                    status=unavailable(me,f,day,now,f.pk in recent,busy[f.pk]),
                    protected=f.pending or bool(f.shield and f.shield>now), version=f.version)
        if p:
            side = guard_side(f)
            city.update(captain=p['captain'] or max(p['team'], key=lambda c: OFFICERS[c]['war']), power=f.power//10*10,
                        team=p['team'], types=p['types'], men=side['men'], map=p['map'], stars=[g[0] for g in p['grow']])
        cities.append(city)
    candidates = [c for c in cities if c['id']!=me.pk and not c['status']]
    recommended = sorted(candidates,key=lambda c:busy[c['id']])[:3]
    inbox = []
    history = Siege.objects.filter(pair).select_related('attacker__campaign','defender__campaign').defer(
        'battle','plans','revenge','attacker__campaign__state','defender__campaign__state').annotate(
            outcome=F('revenge__success'), robbed=F('battle__robbed'), kept=Q(battle__has_key='replay'))
    for item in history.order_by('-created','-id')[:30]:
        defend = item.defender_id == me.pk
        peer = item.attacker if defend else item.defender
        silent = not peer or peer.campaign.user_id in blocked
        lost = defend and item.victory
        inbox.append(dict(id=item.pk, target=peer.pk if peer else 0, name=identity(peer) if not silent else '상대 성주',
                          time=ms(item.created), defend=defend, won=item.victory!=defend,
                          pending=lost and not item.opened, hidden=item.hidden or silent, reported=item.reported,
                          letter=LETTERS[item.letter] if lost and not silent and not item.hidden else '',
                          reply=REPLIES[item.reply] if not silent and item.reply is not None else '',
                          expires=ms(deadline(item)) if lost and not silent else 0,
                          robbed=item.robbed or 0, result=item.outcome if not silent else None, kept=bool(item.kept)))
    week = day - timedelta(days=day.weekday())
    runs = Gate.objects.filter(region=zone, day__gte=week, day__lte=day)
    last_week = Gate.objects.filter(region=zone, day__gte=week-7*DAY, day__lt=week)
    leaders = list(last_week.values('army').annotate(score_sum=Sum('score')).order_by('-score_sum')[:2])
    owner = leaders[0]['army'] if leaders and (len(leaders)==1 or leaders[0]['score_sum']>leaders[1]['score_sum']) else None
    scores = [0]*3
    for r in runs.values('army').annotate(total=Sum('score')):
        scores[r['army']] = r['total']
    return dict(fort=summary(me,s), defense=me.defense, zone=zone, zones=(last-1)//ZONE+1,
                letters=LETTERS, replies=REPLIES, cities=cities, inbox=inbox,
                blocked=[dict(id=f.pk,name=identity(f)) for f in Fort.objects.filter(campaign__user_id__in=mine)],
                friends=[dict(id=f.pk,name=identity(f),relation=relations[f.campaign.user_id])
                         for f in base.filter(campaign__user_id__in=relations).select_related('campaign').defer('campaign__state')],
                picks=[c['id'] for c in recommended], owner=owner, scores=scores, gate=Gate.objects.filter(fort=me,day=day).exists(),
                style=CONTESTS[day.toordinal()%4][0])



def fort_battle(attack, defender, style, title, place=None, plan=None, log=True):
    side = guard_side(defender, plan)
    return battle.war(attack, side, seed=secrets.randbits(48), place=place or side['map'], title=title, style=style, log=log)


def plunder(row, now, day):
    """진 성이 잃는 군량. 하루 한 번, 농장 3시간분까지예요."""
    load(row, row.user, now)
    e = row.state['estate']
    if row.state.get('robbed') == str(day):
        return 0
    farms = [b for b in estate.of(e, 'farm') if b['l']]
    want = sum(b['s'] for b in farms)*LOSS_FARM+e['grain']*LOSS_STORE
    loss = left = int(min(want, estate.loot(e, LOSS_HOURS)))
    for b in farms:
        part = min(left, int(b['s']*LOSS_FARM))
        b['s'] -= part
        left -= part
    e['grain'] = max(0, e['grain']-left)
    row.state['robbed'] = str(day)
    row.revision += 1
    row.save(update_fields=['state', 'revision', 'updated_at'])
    return loss


def encounter(me, other, s, v, now):
    """공격·친선전·관문·모의 방어. 화면이 보낸 plan 으로 싸워요. (전투, 새로 싸웠는지)"""
    action = v['action']
    day = samguk.game_day(now)
    style = day.toordinal()%4
    if action=='attack':
        nonce = v.get('nonce')
        require(isinstance(nonce,str) and re.fullmatch(r'[a-zA-Z0-9_-]{12,64}',nonce))
        previous = me.outgoing.filter(nonce=nonce).first()
        if previous:
            require(previous.defender_id==other.pk)
            return shown(previous.battle), False
    plan = check_team(s, v.get('plan') or {})
    side = my_side(s, plan)
    if action=='gate':
        check(s['army'] is not None, '연합에서 먼저 소속을 정해 주세요.')
        check(not Gate.objects.filter(fort=me,day=day).exists(), '오늘은 이미 관문전에 참여했어요.')
        zone = integer(v.get('zone',region(me)))
        require(Fort.objects.filter(pk__gt=zone*ZONE,pk__lte=(zone+1)*ZONE).exists())
        a = chase(dict(s, **plan), dict(team=START, types=[0,1,2], t=style%3, captain=None,
                                        men=battle.spread(2*estate.send_cap(s['estate']), [1]*3)), '관문전', 'hulao', style)
        Gate.objects.create(fort=me,day=day,region=zone,army=s['army'],score=a['score'])
        return a, True
    if action=='drill':
        check(guarded(me),'먼저 수비대를 등록해 주세요.')
        return dict(fort_battle(side, me, style, '모의 방어'), defending=True), True
    check(guarded(other) and integer(v.get('version'))==other.version,
          '수비대가 바뀌었어요. 다시 정찰해 주세요.')
    if action=='spar':
        check(other.campaign.user_id in social.friend_ids(me.campaign.user), '친구와 친선전을 할 수 있어요.')
        return fort_battle(side, other, style, '친선전'), True
    recent = Siege.objects.filter(Q(attacker=me,defender=other)|Q(attacker=other,defender=me),
                                  created__gt=now-3*DAY).exists()
    reason = unavailable(me,other,day,now,recent,other.incoming.filter(created__gt=now-DAY).count())
    check(not reason, reason+' 상태라 출정할 수 없어요.')
    check_men(dict(s, men=plan['men']), False)
    letter = integer(v.get('letter',0),len(LETTERS))
    a = fort_battle(side, other, style, identity(other)+' 공략')
    won = a['win']
    wins = s['daily'].get('siege', 0)
    settle_battle(s, a, exp=400 if won else 60, loot=LOOT_HOURS if won and wins < LOOT_WINS else 0, sent=sum(plan['men']))
    missions.count(s, 'fight')
    if won:
        missions.count(s, 'siege')
        victim = SamgukCampaign.objects.select_for_update().get(pk=other.campaign_id)
        a['robbed'] = plunder(victim, now, day)
    Siege.objects.create(attacker=me,defender=other,created=now,nonce=nonce,letter=letter,
                         victory=won,plans=[side,other.defense],battle=stored(a))
    remaining = tickets(me, day)
    award(me,s,3 if won else 1)
    me.last_attack = day
    me.honor['attack_losses'] = DAILY_ATTACKS - remaining + int(not won)
    other.last_defense = now
    if won:
        other.shield = now+DAY
        other.pending = True
    else:
        award(other,s,1,'guard')
    me.save()
    other.save()
    return a, True


def stored(a):
    """기록은 눌러 담아 저장해요."""
    return dict({k: x for k, x in a.items() if k != 'rec'}, replay=battle.pack(a['rec']))


def shown(saved, **extra):
    """저장한 전투를 화면용으로 풀어요."""
    check(saved.get('replay'), '보관 기간이 지났거나 개편 전의 전투라 다시 볼 수 없어요.')
    return dict({k: x for k, x in saved.items() if k != 'replay'}, rec=battle.unpack(saved['replay']), **extra)


def letter_action(me, other, s, v, now, blocked):
    action = v['action']
    item = Siege.objects.select_for_update().filter(pk=integer(v.get('id'))).filter(
        Q(defender=me)|Q(attacker=me)).first()
    check(item,'전투 기록을 찾을 수 없어요.')
    defend = item.defender_id==me.pk
    require((item.attacker_id if defend else item.defender_id)==(other.pk if other else None))
    if action=='watch':
        return shown(item.battle, defending=defend)
    if action=='report':
        item.reported = True
    else:
        require(defend and item.victory)
        if action=='read':
            if item.opened:
                return False
            item.opened = now
            me.pending = False
            me.save(update_fields=['pending'])
        elif action=='hide':
            item.hidden = True
        elif action=='reply':
            require(item.opened and item.reply is None and not item.hidden)
            item.reply = integer(v.get('reply'),len(REPLIES))
        elif action in ('revenge','retry'):
            defense = defence_of(s, v.get('plan'))
            check('types' in item.plans[0], '개편 전의 전투라 다시 겨룰 수 없어요.')
            if action=='revenge':
                check(not blocked and item.opened and now<deadline(item),'복수 기한이 끝났어요.')
                check(not item.revenge,'이미 복수한 전투예요.')
            style = samguk.game_day(item.created).toordinal()%4
            a = dict(fort_battle(item.plans[0], me, style, '복수전' if action=='revenge' else '패전 연습', plan=defense), defending=True)
            if action=='revenge':
                held = not a['win']
                back = item.battle.get('robbed', 0) if held else 0
                item.revenge = dict(success=held, back=back)
                if held:                                        # 막아 내면 잃은 군량을 그대로 돌려받아요
                    s['estate']['grain'] += back
                    a['back'] = back
                    award(me,s,1,'revenge')
                    me.save(update_fields=['honor'])
                item.save(update_fields=['revenge'])
            return a
        else:
            require(False)
    item.save(update_fields=['opened','hidden','reported','reply'])


def command(row, me, other, data, now):
    v, s, user = data['value'], row.state, row.user
    op = v['action']
    zone = integer(v.get('zone',region(me)))
    a = extra = None
    blocked = other is None or social.blocked_between(user,other.campaign.user_id)
    if op in PAIR and not arena_cpu(v) and op not in ('read','hide','watch','retry','unblock','report'):
        check(not blocked,'교류할 수 없는 상대예요.')
    before = s['points']
    changed = False                                             # 내 캠페인 상태가 바뀌었으면 처리 번호를 올리고 저장해요
    if op in ARENA:
        from . import samguk_arena as arena
        if op=='arenaStation':
            arena.station(me,s,v,now)
        elif op=='arenaAttack':
            a, changed = arena.attack(me,other,s,v,now)
        elif op=='arenaWatch':
            a = arena.watch(me,v)
    elif op in ('station','retire','name'):
        if integer(data.get('revision'),2**63)!=row.revision or integer(v.get('version'))!=me.version:
            raise Conflict
        if op=='name':
            me.custom_name = fort_name(v.get('name'))
            me.version += 1
            me.save(update_fields=['custom_name', 'version'])
        else:
            if op=='station':
                require(v.get('plan'))
            station(me,s,v['plan'] if op=='station' else {},now)
    elif op in ('attack','drill','spar','gate'):
        a, fresh = encounter(me,other,s,v,now)
        changed = fresh and op in ('attack', 'gate')
    elif op in ('friend','unfriend','block','unblock'):
        fn = {'friend':social.friend_request,'unfriend':social.friend_remove,'block':social.block,'unblock':social.unblock}[op]
        fn(user,other.campaign.user)
    elif op in ('read','reply','hide','report','watch','revenge','retry'):
        a = letter_action(me,other,s,v,now,blocked)
        changed = op=='revenge'
    elif op=='recall':
        item = me.incoming.filter(pk=integer(v.get('id')), victory=True).first()
        check(item and 'types' in item.plans[1], '개편 전의 전투라 다시 겨룰 수 없어요.')
        extra = dict(plan=item.plans[1])
    elif op=='visit':
        extra = dict(visit=plaza.visit(other, user))
    elif op=='greet':
        extra = dict(visit=plaza.greet(other, me, user, v.get('text')))
        missions.count(s, 'guest')
        changed = True
    elif op=='guestbook':
        extra = dict(visit=plaza.visit(me, user))
    elif op=='tidy':
        extra = dict(visit=plaza.tidy(me, user, v))
    else:
        require(op=='map')
    if changed:
        row.revision += 1
        light = {k: x for k, x in a.items() if k in ('win', 'delta', 'score', 'report', 'prize')} if a else {}
        row.entries.create(revision=row.revision, action=op, balance=s['points'], delta=s['points']-before, result=light)
    row.save(update_fields=['state','revision','updated_at'])
    result = extra or (arena.view(me,s,now) if op in ARENA else map_data(me,s,now,zone))
    if op=='read':
        result['firstOpen'] = a is not False
    if a:
        result['battle'] = a
    return result
