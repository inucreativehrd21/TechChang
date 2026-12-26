"""2026-12 전면 개편 전의 저장을 새 규칙으로 옮겨요. 한 번 옮긴 계정(v=2)은 다시 건드리지 않아요.

배포할 때 `manage.py samguk_convert` 로 모두 옮기고, 빠진 계정은 처음 접속할 때 samguk_campaign.load 가 옮겨요.
- 돌파: 타고난 별로 되돌리고, 그때 쓴 카드를 한 장에 경험치 2,700으로 바꿔요. 남은 카드는 새 한계돌파에 써요.
- 병사: 창·방패·궁 창고와 수비대에 묶인 병사를 하나로 합쳐요. 건물 단계와 군량은 그대로예요.
- 위치·공격 방향·스킬 담당·옛 전투 기록은 새 규칙에 없어서 옮기지 않아요.
"""
from . import samguk_campaign_battle as battle, samguk_estate as estate

VERSION = 2
EXP_PER_CARD = 2_700
KEEP = ('owned', 'seen', 'recruits', 'points', 'scrolls', 'heroes', 'selectors', 'unseen', 'brothers', 'lessons', 'stamps', 'count',
        'target', 'history', 'first', 'bonds', 'legends', 'tally', 'rumors', 'prophecy', 'honors', 'welcome', 'rally', 'arenaPrizes',
        'scenes', 'cardClaims', 'feedbackRewarded', 'display', 'duelBook', 'duelGear', 'day', 'season', 'army', 'contribution',
        'raidDay', 'prize', 'level', 'stage', 'team', 't', 'captain', 'envoy', 'guest', 'aided')


def used_cards(tier, rank):
    """옛 돌파 rank 단계까지 쓴 카드 수: 별 수만큼에서 한 장씩 늘었어요."""
    return rank*(2*tier+rank-1)//2


def garrison(plan):
    """옛 수비대에 묶여 있던 병사(백 명 단위). 부대마다 열두 칸이었어요."""
    return 36 if plan else 0


def defence(plan, places='wuzhang'):
    """옛 수비 편성 → 새 수비 편성. 병종은 장수에게 어울리는 것으로, 병사는 똑같이 나눠요."""
    if not plan or 'types' in plan:
        return plan
    return dict(team=plan['team'], types=[battle.natural(c) for c in plan['team']], men=[1000]*3, t=plan.get('t', 0),
                captain=plan.get('captain'), map=places)


def state(old, now, away=0):
    s = {key: old[key] for key in KEEP if key in old}
    tier, ranks = {c: g['tier'] for c, g in battle.OFFICERS.items()}, old.get('ranks', {})
    used = {c: used_cards(tier[c], n) for c, n in ranks.items() if n}
    e = estate.convert(old['estate'], now, away)
    plan = lambda p: dict(team=p['team'], types=[battle.natural(c) for c in p['team']],
                          men=battle.spread(estate.send_cap(e), [1]*3), t=p.get('t', old['t']), captain=p.get('captain'))
    s.update(plan(old), v=VERSION, estate=e, stars={}, limits={}, logs=[], finals={}, daily={},
             exp={c: EXP_PER_CARD*n for c, n in used.items()},
             cards={c: n for c in old['owned'] if (n := old['recruits'].get(c, 1)-1-used.get(c, 0)) > 0},
             presets={key: dict(plan(p), t=int(key)) for key, p in old.get('presets', {}).items()})
    s['moved'] = len(used)                                      # 돌아온 회원에게 바뀐 점을 한 번 알려 줘요(realm/main.js)
    if old.get('day'):                                          # 그날 이미 받은 활동 보상은 다시 주지 않아요
        s.update(site={old['day']: list(old.get('claimed', []))}, siteFrom=old['day'])
    for row in s.get('legends', {}).values():                   # 병력을 이어 가는 의뢰는 첫 전투부터 다시 해요
        if 'hp' in row.get('progress', {}):
            row['progress'] = {}
    return s


def campaign(row, now):
    """계정 하나의 전역·성·결투장 수비를 옮겨요. 캠페인 행을 잠근 채 불러요."""
    from . import samguk_world as world
    from .models import SamgukArena, SamgukFort
    fort = SamgukFort.objects.select_for_update().filter(campaign=row).first()
    old = fort.defense if fort else None
    row.state = state(row.state, now, 0 if not old or 'types' in old else garrison(old))
    row.save(update_fields=['state', 'updated_at'])
    if not fort:
        return
    fort.defense = defence(old)
    fort.version += 1
    fort.save(update_fields=['defense', 'version'])
    for arena in SamgukArena.objects.select_for_update().filter(fort=fort, defense__isnull=False):
        team = arena.defense['team']
        arena.defense = dict(team=team, map='wuzhang', **(dict(t=arena.defense.get('t', 0), captain=arena.defense.get('captain'))
                                                          if arena.mode == 0 else dict(t=[battle.OFFICERS[c]['spec'] for c in team])))
        arena.version += 1
        arena.save(update_fields=['defense', 'version'])
    world.refresh(fort, row.state)                              # 전력, 본채 단계와 수비 장수들의 성장을 함께 적어요
