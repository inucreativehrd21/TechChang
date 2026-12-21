"""Server-authoritative asynchronous estate warfare. All operations run inside campaign.execute."""
from collections import Counter
from datetime import timedelta
import re
import secrets
import unicodedata

from django.db.models import Q, Sum, F

from . import samguk, samguk_social as social
from .models import SamgukCampaign, SamgukFort as Fort, SamgukSiege as Siege, SamgukFriend, SamgukGateRun as Gate
from .samguk_campaign import Conflict, KINDS, engine, grow, require
from .samguk_campaign_battle import OFFICERS, START, CONTESTS, commander, corps_role, siege

NAMES = ('청하성', '운계성', '도원성', '월영성', '강릉성', '백운성', '소하성', '장림성')
LETTERS = ('좋은 승부였어요. 다음에 다시 겨뤄요!', '마지막 합까지 아슬아슬했어요.', '다음엔 함께 장안을 공략해요!')
REPLIES = ('한 수 배웠어요!', '다음엔 제가 이길게요.', '다음에는 한편으로 만나요!')
DAY = timedelta(days=1)
ZONE = 24
PAIR = {'attack', 'friend', 'block', 'unblock', 'spar', 'reply', 'revenge', 'report', 'hide', 'read', 'watch', 'retry', 'arenaAttack'}
ARENA = {'arena', 'arenaStation', 'arenaAttack', 'arenaWatch'}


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
    best = sorted((OFFICERS[k]['hp'] + 4*OFFICERS[k]['damage'] + 14*s.get('ranks', {}).get(k, 0) for k in s['owned']), reverse=True)[:3]
    power, level = sum(best), s['estate']['level'][4]
    if (fort.power, fort.level) != (power, level):
        fort.power, fort.level = power, level
        fort.save(update_fields=['power', 'level'])


def region(fort):
    return (fort.pk-1)//ZONE


# Only composed Hangul is displayed. Map common spelling variants before matching.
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


def check_plan(plan, s):
    require(isinstance(plan, dict) and set(plan)=={'team','pos','t','aim','captain'})
    team = plan['team']
    require(isinstance(team, list) and len(team)==3 and
            all(isinstance(k, str) and k in s['owned'] for k in team) and len(set(team))==3)
    require(plan['captain'] is None or plan['captain'] in team)
    integer(plan['t'], 3)
    for key, options in (('pos', range(6)), ('aim', (-1,0,2))):
        values = plan[key]
        require(isinstance(values, list) and len(values)==3 and
                all(type(i) is int and i in options for i in values))
    require(len(set(plan['pos']))==3)
    return dict(plan, ranks={k: s.get('ranks', {}).get(k, 0) for k in team}, cast=s.get('cast', 2),
                **({'duelGear':{k:s['duelGear'][k] for k in team if k in s['duelGear']}}
                   if engine()==9 and s.get('duelGear') else {}),
                **{k:s[k] for k in ('leader','policy') if k in s})


def counts(plan):
    if not plan:
        return [0]*3
    roles = Counter(corps_role(OFFICERS[k], p) for k, p in zip(plan['team'], plan['pos']))
    return [roles[k]*12 for k in KINDS]


def station(fort, s, plan, now):
    if plan:
        check(s['level'] >= 3, '전역 1-3을 완료하면 교전할 수 있어요.')
        check(not fort.ceasefire or fort.ceasefire <= now, '휴전이 끝나면 다시 등록할 수 있어요.')
        plan = check_plan(plan, s)
    else:
        check(fort.defense, '등록한 수비대가 없어요.')
        fort.ceasefire = now + DAY
    e = s['estate']
    waiting = e.setdefault('returning', [0]*3)
    for i, (old, new) in enumerate(zip(counts(fort.defense), counts(plan))):
        need = new-old
        check(e['stock'][i] >= need, f'{KINDS[i]} {need * 100:,}명이 필요해요.')
        e['stock'][i] -= max(0, need)
        waiting[i] += max(0, -need)
    grow(e, ms(now))
    fort.defense = plan
    fort.version += 1
    fort.save()


def unavailable(me, target, day, now, recent, load):
    if not me.defense or not target.defense:
        return '중립'
    if me.shield and me.shield > now:
        return '내 성 보호 중'
    if not tickets(me, day):
        return '출정권 소진'
    if target.pending or (target.shield and target.shield > now):
        return '보호 중'
    if target.last_defense and target.last_defense > now-timedelta(hours=2) or load>=3:
        return '수비 휴식'
    if recent:
        return '재대결 대기'
    if abs(me.power-target.power)*5 > me.power:
        return '전력 차이'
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
    load = Counter(Siege.objects.filter(created__gt=now-DAY, defender_id__gt=zone*ZONE,
        defender_id__lte=(zone+1)*ZONE).values_list('defender_id', flat=True))
    cities = []
    for f in base.filter(pk__gt=zone*ZONE, pk__lte=(zone+1)*ZONE).select_related(
            'campaign').defer('campaign__state').order_by('pk'):
        p = f.defense
        city = dict(id=f.pk, name=identity(f), level=f.level if p or f==me else 1,
                    flag=points(f,s)>=5, relation=relations.get(f.campaign.user_id, ''),
                    status=unavailable(me,f,day,now,f.pk in recent,load[f.pk]),
                    protected=f.pending or bool(f.shield and f.shield>now), version=f.version)
        if p:
            city.update(captain=commander(p), troops=counts(p), power=f.power//100*100)
        cities.append(city)
    candidates = [c for c in cities if c['id']!=me.pk and not c['status']]
    recommended = sorted(candidates,key=lambda c:load[c['id']])[:3]
    inbox = []
    history = Siege.objects.filter(pair).select_related('attacker__campaign','defender__campaign').defer(
        'battle','plans','revenge','attacker__campaign__state','defender__campaign__state').annotate(
            outcome=F('revenge__success'))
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
                          result=item.outcome if not silent else None))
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



def fort_battle(attack, defense, style, attacker, defender):
    # On exact ties the daily priority belongs to a fort, not to the attacker.
    tie_first = (int(attacker.pk > defender.pk) if attacker else 0) ^ (style % 2)
    return siege(attack, defense, style, tie_first=tie_first, engine=engine())


def encounter(me, other, s, v, now):
    action = v['action']
    day = samguk.game_day(now)
    style = day.toordinal()%4
    if action=='attack':
        nonce = v.get('nonce')
        require(isinstance(nonce,str) and re.fullmatch(r'[a-zA-Z0-9_-]{12,64}',nonce))
        previous = me.outgoing.filter(nonce=nonce).first()
        if previous:
            require(previous.defender_id==other.pk)
            return previous.battle
    plan = check_plan(v.get('plan'),s)
    if engine()==9:
        plan['duelSeed']=secrets.randbits(48)
    if action in ('training','gate'):
        enemy = dict(team=START, pos=[0,2,4], t=style%3, aim=[-1]*3, captain=None)
        battle = siege(plan, enemy, style, engine=engine())
        battle['title'] = '훈련 거점'
        if action=='gate':
            check(s['army'] is not None, '영지의 연합에서 먼저 소속을 정해 주세요.')
            check(not Gate.objects.filter(fort=me,day=day).exists(), '오늘은 이미 관문전에 참여했어요.')
            zone = integer(v.get('zone',region(me)))
            require(Fort.objects.filter(pk__gt=zone*ZONE,pk__lte=(zone+1)*ZONE).exists())
            score = sum(battle['frames'][0]['hp'][3:])-sum(battle['frames'][-1]['hp'][3:])
            Gate.objects.create(fort=me,day=day,region=zone,army=s['army'],score=score)
            battle['title'] = f'관문 공헌 +{score}'
        return battle
    if action=='drill':
        check(me.defense,'먼저 수비대를 등록해 주세요.')
        return dict(siege(plan, me.defense, style, engine=engine()),title='모의 방어',defending=True)
    check(other.defense and integer(v.get('version'))==other.version,
          '수비대가 바뀌었어요. 다시 정찰해 주세요.')
    if action=='spar':
        check(other.campaign.user_id in social.friend_ids(me.campaign.user), '친구와 친선전을 할 수 있어요.')
        return dict(fort_battle(plan,other.defense,style,me,other), title='친선전')
    recent = Siege.objects.filter(Q(attacker=me,defender=other)|Q(attacker=other,defender=me),
                                  created__gt=now-3*DAY).exists()
    reason = unavailable(me,other,day,now,recent,other.incoming.filter(created__gt=now-DAY).count())
    check(not reason, reason+' 상태라 출정할 수 없어요.')
    for kind, have, need in zip(KINDS,s['estate']['stock'],counts(plan)):
        check(have>=need, f'{kind} {need * 100:,}명이 필요해요. 충원 후 다시 출정해 주세요.')
    letter = integer(v.get('letter',0),len(LETTERS))
    battle = fort_battle(plan,other.defense,style,me,other)
    won = battle['win']
    Siege.objects.create(attacker=me,defender=other,created=now,nonce=nonce,letter=letter,
                         victory=won,plans=[plan,other.defense],battle=battle)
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
    return battle


def letter_action(me, other, s, v, now, blocked):
    action = v['action']
    item = Siege.objects.select_for_update().filter(pk=integer(v.get('id'))).filter(
        Q(defender=me)|Q(attacker=me)).first()
    check(item,'전투 기록을 찾을 수 없어요.')
    defend = item.defender_id==me.pk
    require((item.attacker_id if defend else item.defender_id)==(other.pk if other else None))
    if action=='watch':
        return dict(item.battle,defending=defend)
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
            defense = check_plan(v.get('plan'),s)
            if action=='revenge':
                check(not blocked and item.opened and now<deadline(item),'복수 기한이 끝났어요.')
                check(not item.revenge,'이미 복수한 전투예요.')
            battle = fort_battle(item.plans[0], defense, item.battle['stage'], other, me)
            battle.update(defending=True, title='복수전' if action=='revenge' else '패전 연습')
            if action=='revenge':
                item.revenge = dict(success=not battle['win'], battle=battle)
                if not battle['win']:
                    award(me,s,1,'revenge')
                    me.save(update_fields=['honor'])
                item.save(update_fields=['revenge'])
            return battle
        else:
            require(False)
    item.save(update_fields=['opened','hidden','reported','reply'])


def command(row, me, other, data, now):
    v, s, user = data['value'], row.state, row.user
    op = v['action']
    zone = integer(v.get('zone',region(me)))
    battle = None
    blocked = other is None or social.blocked_between(user,other.campaign.user_id)
    if op in PAIR and not arena_cpu(v) and op not in ('read','hide','watch','retry','unblock','report'):
        check(not blocked,'교류할 수 없는 상대예요.')
    if op in ARENA:
        from . import samguk_arena as arena
        if op=='arenaStation':
            arena.station(me,s,v,now)
        elif op=='arenaAttack':
            battle = arena.attack(me,other,s,v,now)
            if battle.get('prize'):
                row.revision += 1
                row.save(update_fields=['state','revision','updated_at'])
                row.entries.create(revision=row.revision, action='arenaPrize', balance=s['points'], delta=0,
                                   result=battle['prize'])
        elif op=='arenaWatch':
            battle = arena.watch(me,v)
        result = arena.view(me,s,now)
        if battle:
            result['battle'] = battle
        return result
    if op in ('station','retire','name'):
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
            row.revision += 1
            row.save(update_fields=['state','revision','updated_at'])
    elif op in ('training','attack','drill','spar','gate'):
        battle = encounter(me,other,s,v,now)
    elif op in ('friend','block','unblock'):
        fn = {'friend':social.friend_request,'block':social.block,'unblock':social.unblock}[op]
        fn(user,other.campaign.user)
    elif op in ('read','reply','hide','report','watch','revenge','retry'):
        battle = letter_action(me,other,s,v,now,blocked)
    elif op=='recall':
        item = me.incoming.filter(pk=integer(v.get('id')), victory=True).first()
        require(item)
        return dict(plan=item.plans[1],style=CONTESTS[item.battle['stage']][0])
    else:
        require(op=='map')
    result = map_data(me,s,now,zone)
    if op=='read':
        result['firstOpen'] = battle is not False
    if battle:
        result['battle'] = battle
    return result
