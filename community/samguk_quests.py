"""Campaign-only legend requests. Progress is derived from server battle frames."""
import secrets
from .samguk_legends import SERIES, SPACE_SERIES
from .samguk_story import EPISODES, HOLD, STANDARD, ESCORT, VANGUARD, CHASE
from .samguk_campaign_battle import OFFICERS, fight

# Each step has a display string and predicates. State checks can advance together,
# but an encounter only counts towards the active step.
def step(text, **checks):
    return dict(text=text, **checks)


def clear(level):
    return step(f'{(level-1)//10+1}-{(level-1)%10+1} 승리', level=level)


def side(title, mission=STANDARD, **options):
    return step(title+' · '+mission[2], side=dict(title=title, mission=mission, **options))


QUESTS = {
    'yuji': [clear(50), step('손책 보유', own=['sunce']), step('손책 없이 5장 3승', chapter=5, omit='sunce', n=3), side('강동의 부적', HOLD)],
    'simahui': [clear(96), step('제갈량과 방통 보유', own=['zhugeliang','pangtong']), side('수경 선생의 문답', ('duel',0,'수싸움 일기토 승리'), style=2)],
    'huangyueying': [step('사마휘 영입', own=['simahui']), step('대전 3단계', estate=(4,3)), clear(189), step('제갈량과 호위 3승', mission='ESCORT', include='zhugeliang', n=3)],
    'zuoci': [clear(140), step('교란 10승', tactic=1, n=10), side('빈 귤', tactic=1, intelligence=90)],
    'guanlu': [clear(150), step('객잔에서 소문 다섯 개 듣기', rumors=5), step('예언의 전투에서 전 부대 생존', prophecy=True)],
    'huatuo': [clear(156), step('관우와 버티기 3승', mission='HOLD', include='guanyu', n=3), step('농장 4단계', estate=(3,4))],
    'menghuo': [clear(175), step('18-5~18-10 남만군과 일기토 7승', chapter=18, first=174, duel=True, n=7), clear(180)],
    'zhurong': [step('맹획 영입', own=['menghuo']), step('무력 85 이상 대표로 18장 일기토 승리', chapter=18, war=85, duel=True), step('궁병 셋으로 18장 승리', chapter=18, archers=True)],
    'eulpaso': [clear(40), step('정치 85 이상 태수 임명', governor=85), step('농장 5단계', estate=(3,5))],
    'dongcheon': [clear(181), dict(side('환도성 · 통솔 80 이상 대표', HOLD, lead=80), days=True, n=2)],
    'milu': [step('환도성 1승', previous='dongcheon'), step('일기토 1승', duel=True), step('교란 1승', tactic=1)],
    'seokuro': [step('수군 대표로 10장 3승', chapter=10, skill='navy', n=3), side('우로의 출정')],
    'goi': [step('건물 두 곳 5단계', buildings=2), side('한강의 율령', ESCORT)],
    'himiko': [clear(190), side('낙양의 사신 · 정치 80 이상 대표', ESCORT, pol=80)],
    'eulji': [side('살수', enemy_scale=200)],
    'yangmanchun': [side('안시성', ('hold',8,'수비로 8합 생존'), tactic=2)],
    'gyebaek': [side('황산벌 · 병력 70%', start_hp=70)],
    'kimyusin': [dict(side('삼국의 꿈 · 병력 이월', enemy_scale=55), n=3, carry=True)],
    'gwanggaeto': [step('최종전 네 곳 재승리 · 전술 세 종류 사용', finals=True, n=4), side('사방')],
    'gangamchan': [side('귀주', CHASE)],
    'yisunsin': [side('한산도 · 수군 대표', ('hold',6,'6합 생존'), skill='navy', enemy_scale=250)],
    'musashi': [step('일기토 누적 30승', tally=('duel_wins',30)), side('간류지마', ('duel',0,'일기토 승리'))],
    'yoshitsune': [step('기병 대표로 선봉 5승', skill='cavalry', mission='VANGUARD', n=5), side('절벽')],
    'kenshin': [step('정규전 누적 150승', tally=('wins',150)), side('숙명의 맞수')],
    'shingen': [step('겐신 영입', own=['kenshin']), side('거울전', mirror='kenshin')],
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
    e = s['estate']
    if 'level' in rule:
        return s['level'] >= rule['level']
    if 'own' in rule:
        return set(rule['own']) <= set(s['owned'])
    if 'estate' in rule:
        index, level = rule['estate']
        return e['level'][index] >= level
    if 'governor' in rule:
        return any(k and OFFICERS[k]['pol'] >= rule['governor'] for k in e.get('governors',[]))
    if 'buildings' in rule:
        return sum(v>=5 for v in e['level']) >= rule['buildings']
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
    n = a['stage']
    team = a['ids'][:3]
    slot = a['duel']['pair'][0]
    chief = OFFICERS[team[slot]]
    hp = a['frames'][-1]['hp'][:3]
    mission = EPISODES[n]['mission']
    if not all((
        (a['duel']['winner']==0 if rule.get('duel') else a['win']),
        n>=rule.get('first',0),
        rule.get('chapter',n//10+1)==n//10+1, rule.get('stage',n)==n,
        rule.get('mission',mission)==mission, rule.get('tactic',a['tactic'])==a['tactic'],
        rule.get('omit') not in team, rule.get('include',team[0]) in team,
        chief['war']>=rule.get('war',0), rule.get('skill',chief['skill'])==chief['skill'],
        not rule.get('archers') or a['roles'][:3]==['궁병']*3,
        not rule.get('survive') or hp[slot],
        not rule.get('prophecy') or (s['prophecy']==n and all(hp)),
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
        tally['duel_wins'] += int(battle['duel']['winner']==0)
        if battle['win']:
            tally['wins'] += 1
            if battle['tactic'] >= 0:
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


def action(s, op, key, engine):
    from .samguk_campaign import require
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
    options = rule['side']
    progress = row['progress']
    require(not rule.get('days') or progress.get('day')!=s['day'])
    runs = progress.get('count',0)
    team = s['team']
    if rule.get('carry') and runs:
        if progress['team']!=team:
            from .samguk import GameError
            raise GameError('연전은 첫 전투와 같은 장수와 순서로 편성해 주세요.')
    enemy = [options.get('mirror',key),'liaohua','zhoucang']
    side_rule = dict(options, enemy=enemy, rival=0, id=f'side:{key}:{runs+1}', carry=progress.get('hp'))
    captain = team.index(s['captain']) if s['captain'] else -1
    a = fight(options.get('style',0), team, options.get('tactic',s['t']), s['pos'], s['aim'], captain,
              ranks=s.get('ranks'), cast=s.get('cast',2), engine=engine, side=side_rule,
              leader=s.get('leader',-1),policy=s.get('policy','now'),
              gear=s.get('duelGear'),duel_seed=secrets.randbits(48))
    chief = OFFICERS[team[a['duel']['pair'][0]]]
    if any(chief[k]<options.get(k,0) for k in ('lead','pol')) or options.get('skill',chief['skill'])!=chief['skill']:
        from .samguk import GameError
        raise GameError('편성에서 의뢰 조건에 맞는 대표를 선택해 주세요.')
    s['logs'] = [a,*s['logs'][:19]]
    if a['win']:
        progress.update(day=s['day'],count=runs+1)
        if rule.get('carry'):
            progress.update(team=team.copy(),hp=a['frames'][-1]['hp'][:3])
        if runs+1 >= rule.get('n',1):
            row.update(step=row['step']+1, progress={})
    elif rule.get('carry'):
        row['progress'] = {}
    return dict(side=a['side'], win=a['win'])
