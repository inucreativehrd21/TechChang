"""인연 의뢰. 진행은 서버가 계산한 전투 결과에서만 올라가요."""
import secrets
from . import samguk_campaign_battle as battle, samguk_estate as estate
from .samguk_legends import SERIES, SPACE_SERIES
from .samguk_story import EPISODES, HOLD, STANDARD, ESCORT, CHASE
from .samguk_campaign_battle import BOW, OFFICERS

# Each step has a display string and predicates. State checks can advance together,
# but an encounter only counts towards the active step.
def step(text, **checks):
    return dict(text=text, **checks)


def clear(level):
    return step(f'{(level-1)//10+1}-{(level-1)%10+1} 승리', level=level)


def side(title, mission=STANDARD, **options):
    return step(title+' · '+mission[2], side=dict(title=title, mission=mission, **options))


QUESTS = {
    'yuji': [clear(50), step('손책 보유', own=['sunce']), step('손책 없이 5장 3승', chapter=5, omit='sunce', n=3), side('강동의 부적', HOLD, enemy_scale=135, place='hefei')],
    'simahui': [clear(96), step('제갈량과 방통 보유', own=['zhugeliang','pangtong']), side('수경 선생의 문답', ('duel',18,'수싸움 일기토 승리'), style=2, place='yiling')],
    'huangyueying': [step('사마휘 영입', own=['simahui']), step('본채 3단계', estate=(4,3)), clear(189), step('제갈량과 호위 3승', mission='ESCORT', include='zhugeliang', n=3)],
    'zuoci': [clear(140), step('교란 10승', tactic=1, n=10), side('빈 귤', tactic=1, rival=2, enemy_scale=150)],
    'guanlu': [clear(150), step('객잔에서 소문 다섯 개 듣기', rumors=5), step('예언의 전투에서 전 부대 생존', prophecy=True)],
    'huatuo': [clear(156), step('관우와 버티기 3승', mission='HOLD', include='guanyu', n=3), step('농장 4단계', estate=(3,4))],
    'menghuo': [clear(175), step('18-5~18-10 남만군과 일기토 7승', chapter=18, first=174, duel=True, n=7), clear(180)],
    'zhurong': [step('맹획 영입', own=['menghuo']), step('무력 85 이상 대표로 18장 일기토 승리', chapter=18, war=85, duel=True), step('궁병 셋으로 18장 승리', chapter=18, archers=True)],
    'eulpaso': [clear(40), step('정치 85 이상 장수에게 벼슬 맡기기', governor=85), step('농장 5단계', estate=(3,5))],
    'dongcheon': [clear(181), dict(side('환도성 · 통솔 80 이상 대표', HOLD, lead=80, enemy_scale=150, place='dingjun'), days=True, n=2)],
    'milu': [step('환도성 1승', previous='dongcheon'), step('일기토 1승', duel=True), step('교란 1승', tactic=1)],
    'seokuro': [step('수군 대표로 10장 3승', chapter=10, skill='navy', n=3), side('우로의 출정', enemy_scale=160, place='changban')],
    'goi': [step('건물 두 곳 5단계', buildings=2), side('한강의 율령', ESCORT, place='changban')],
    'himiko': [clear(190), side('낙양의 사신 · 정치 80 이상 대표', ESCORT, pol=80, enemy_scale=135, place='hulao')],
    'eulji': [side('살수', enemy_scale=160, place='fancheng')],
    'yangmanchun': [side('안시성', ('hold',45,'수비 전술로 45초 버티기'), tactic=2, enemy_scale=230, place='guandu')],
    'gyebaek': [side('황산벌 · 병력 70%', start_hp=70, enemy_scale=150)],
    'kimyusin': [dict(side('삼국의 꿈 · 병력 이월', enemy_scale=85, place='hefei'), n=3, carry=True)],
    'gwanggaeto': [step('최종전 네 곳 재승리 · 전술 세 종류 사용', finals=True, n=4), side('사방', enemy_scale=180, place='dingjun')],
    'gangamchan': [side('귀주', CHASE, enemy_scale=135, place='changban')],
    'yisunsin': [side('한산도 · 수군 대표', ('hold',40,'40초 버티기'), skill='navy', enemy_scale=160, place='chibi')],
    'musashi': [step('일기토 누적 30승', tally=('duel_wins',30)), side('간류지마', ('duel',18,'일기토 승리'), place='fancheng')],
    'yoshitsune': [step('기병 대표로 선봉 5승', skill='cavalry', mission='VANGUARD', n=5), side('절벽', enemy_scale=180, place='hulao')],
    'kenshin': [step('정규전 누적 150승', tally=('wins',150)), side('숙명의 맞수', enemy_scale=185, place='hefei')],
    'shingen': [step('겐신 영입', own=['kenshin']), side('거울전', mirror='kenshin', enemy_scale=170)],
    'yukimura': [step('대표를 지켜 20-10 재승리', survive=True, stage=199)],
}
for key in SPACE_SERIES:
    QUESTS[key].insert(0, clear(200))


def cost(key):
    return 200 if key in SPACE_SERIES else 100 if SERIES[key]['kind']=='gaiden' else 150


def catalog():
    return {k: dict(names=' · '.join(OFFICERS[c]['name'] for c in SERIES[k]['grants']),
                    codes=SERIES[k]['grants'], cost=cost(k), hints=SERIES[k]['rumors'],
                    steps=[dict(text=r['text'], side='side' in r,
                                n=r['tally'][1] if 'tally' in r else r.get('n',1)) for r in steps])
            for k, steps in QUESTS.items()}


def grant(s, key):
    for code in SERIES[key]['grants']:
        if code not in s['owned']:
            s['owned'].append(code)
            s['recruits'][code] = 1
    s['legends'][key].update(recruited=True, done=True, step=len(QUESTS[key]))


def sync(s, user):
    from .models import SamgukLegend
    s.setdefault('prophecy', 20+(user.pk*73+17)%130)
    advance(s)
    for key in SamgukLegend.objects.filter(user=user, recruited_at__isnull=False).values_list('series', flat=True):
        if key in QUESTS and not s['legends'][key].get('recruited'):
            grant(s,key)
    advance(s)


def satisfied(s, rule, row, a):
    levels = estate.classic(s['estate'])                         # 창·방패·궁 병영, 농장, 본채, 군량창고
    if 'level' in rule:
        return s['level'] >= rule['level']
    if 'own' in rule:
        return set(rule['own']) <= set(s['owned'])
    if 'estate' in rule:
        index, level = rule['estate']
        return levels[index] >= level
    if 'governor' in rule:
        return any(k and OFFICERS[k]['pol'] >= rule['governor'] for k in s['estate']['gov'])
    if 'buildings' in rule:
        return sum(v>=5 for v in levels[:5]) >= rule['buildings']
    if 'previous' in rule:
        other = s['legends'][rule['previous']]
        return other.get('done') or other['progress'].get('count',0)>0
    if 'rumors' in rule:
        return s.get('rumors',0) >= rule['rumors']
    if 'tally' in rule:
        field, minimum = rule['tally']
        row['progress']['count'] = s['tally'].get(field,0)
        return row['progress']['count'] >= minimum
    if not a or 'side' in rule:
        return False
    n, team, left = a['stage'], a['ids'][:3], a['left'][:3]
    slot = a['caps'][0]
    chief = OFFICERS[team[slot]]
    mission = EPISODES[n]['mission']
    if not all((
        (a['open']==0 if rule.get('duel') else a['win']),
        n>=rule.get('first',0),
        rule.get('chapter',n//10+1)==n//10+1, rule.get('stage',n)==n,
        rule.get('mission',mission)==mission, rule.get('tactic',a['tactic'])==a['tactic'],
        rule.get('omit') not in team, rule.get('include',team[0]) in team,
        chief['war']>=rule.get('war',0), rule.get('skill',chief['skill'])==chief['skill'],
        not rule.get('archers') or a['types'][:3]==[BOW]*3,
        not rule.get('survive') or left[slot],
        not rule.get('prophecy') or (s['prophecy']==n and all(left)),
    )):
        return False
    progress = row['progress']
    if rule.get('finals'):
        if mission != 'LAST':
            return False
        wins = progress.setdefault('wins',{})
        wins[str(n)] = a['tactic']
        progress['count'] = len(wins)
        return len(wins)>=4 and len(set(wins.values()))==3
    progress['count'] = progress.get('count',0)+1
    return progress['count'] >= rule.get('n',1)


def advance(s, battle=None):
    tally = s.setdefault('tally', dict(wins=0, duel_wins=0, tactic_wins=[0]*3, mission_wins={}))
    if battle:
        tally['duel_wins'] += int(battle['open']==0)
        if battle['win']:
            tally['wins'] += 1
            tally['tactic_wins'][battle['tactic']] += 1
            kind = EPISODES[battle['stage']]['mission']
            counts = tally['mission_wins']
            counts[kind] = counts.get(kind,0)+1
    for key, steps in QUESTS.items():
        row = s.setdefault('legends',{}).setdefault(key,dict(step=0,progress={},done=False,recruited=False))
        event = battle
        while row['step'] < len(steps) and satisfied(s,steps[row['step']],row,event):
            row.update(step=row['step']+1, progress={})
            event = None
        row['done'] = row['step']==len(steps)


def side_foe(key, options, cap):
    """의뢰 상대. scale 은 내 출전 한도에 견준 병사(%)예요."""
    team = [options.get('mirror', key), 'liaohua', 'zhoucang']
    return dict(team=team, types=[battle.natural(c) for c in team], t=options.get('rival', 0), captain=0,
                men=battle.spread(cap*options.get('enemy_scale', 100)/100, [1.4, 1, 1]))


def action(s, op, key):
    from . import samguk_campaign as campaign
    require = campaign.require
    require(isinstance(key,str) and key in QUESTS)
    row = s['legends'][key]
    require(not row['recruited'])
    if op == 'legend':
        require(row['done'] and s['points'] >= cost(key))
        s['points'] -= cost(key)
        grant(s,key)
        return dict(codes=SERIES[key]['grants'])
    require(not row['done'])
    rule = QUESTS[key][row['step']]
    if op == 'rumor':
        require('rumors' in rule and s.get('rumors',0)<5)
        s['rumors'] = s.get('rumors',0)+1
        return dict(hint=SERIES[key]['rumors'][s['rumors']-1])
    require('side' in rule)
    options, progress = rule['side'], row['progress']
    require(not rule.get('days') or progress.get('day')!=s['day'], '오늘은 이미 이겼어요. 내일 다시 겨뤄요.')
    runs = progress.get('count',0)
    me, style = campaign.my_side(s), options.get('style',0)
    chief = OFFICERS[me['team'][battle.chief(me, style)]]
    require(all(chief[k]>=options.get(k,0) for k in ('lead','pol')) and options.get('skill',chief['skill'])==chief['skill'],
            '편성에서 의뢰 조건에 맞는 대표를 선택해 주세요.')
    me['t'] = options.get('tactic', me['t'])
    cap = estate.send_cap(s['estate'])
    me['men'] = [m*options.get('start_hp',100)//100 for m in battle.spread(cap, me['men'])]
    if rule.get('carry') and runs:                              # 연전: 앞 싸움에서 남은 병사로 이어 싸워요
        require(progress['team']==me['team'], '연전은 첫 전투와 같은 장수와 순서로 편성해 주세요.')
        me['men'] = [max(1,round(m*part)) for m,part in zip(me['men'],progress['hp'])]
    fight = dict(seed=secrets.randbits(48), place=options.get('place','wuzhang'), title=options['title'], style=style)
    a = (battle.duel(me, side_foe(key,options,cap), **fight) if options['mission'][0]=='duel' else
         battle.war(me, side_foe(key,options,cap), mission=options['mission'], **fight))
    a['report'] = dict(practice=True, lost=0, back=0, exp=0, grain=0)
    if a['win']:
        progress.update(day=s['day'],count=runs+1)
        if rule.get('carry'):
            progress.update(team=me['team'],hp=[left/max(1,m) for left,m in zip(a['left'],me['men'])])
        if runs+1 >= rule.get('n',1):
            row.update(step=row['step']+1, progress={})
    elif rule.get('carry'):
        row['progress'] = {}
    return dict(side=f'side:{key}:{runs+1}', win=a['win'], battle=a)
