"""One ordered source for campaign rules and the chapter reader."""
import json
from collections import Counter
from pathlib import Path

DIRECTORY = Path(__file__).resolve().parents[1] / 'static/samguk/rpg/story'
CHAPTERS = [json.loads(p.read_text(encoding='utf8')) for p in sorted(DIRECTORY.glob('ch*.json'))]
EPISODES = [e for ch in CHAPTERS for e in ch['episodes']]
STYLES = [e['style'] for e in EPISODES]
SCALES = [e.get('scale', 100) for e in EPISODES]
DUELISTS = [e.get('duelist') for e in EPISODES]
RAID_STAGE = 19

STANDARD = ('clear',8,'8합 안에 적 전멸')
HOLD = ('hold',4,'4합까지 아군 생존 또는 적 전멸')
CHASE = ('clear',5,'5합 안에 적 전멸')
ESCORT = ('escort',8,'대표 부대 생존과 적 전멸')
VANGUARD = ('head',3,'3합 안에 적 왼쪽 선봉 격파')
LAST = ('boss',8,'적 마지막 부대 공격력 +10% · 적 전멸')
RULES = dict(STANDARD=STANDARD, HOLD=HOLD, CHASE=CHASE, ESCORT=ESCORT, VANGUARD=VANGUARD, LAST=LAST)
MISSIONS = [RULES[e['mission']] for e in EPISODES]


def load_stages(officers):
    foes, stages = {}, []

    def banner(code, name, base, group, bonus=0):
        g = officers[base].copy()
        if bonus:
            for key in ('lead','war','intl'):
                g[key] = min(95, g[key]+bonus)
        kind = 'martial' if g['war'] >= max(g['intl'], g['pol']) else 'civil'
        if group not in ('shu','wei','wu','yi','qun'):
            group = 'qun'
        foes[code] = dict(g, code=code, name=name, group=group, hanja='', tier=1,
                          art=f'_campaign_{group}_{kind}', artName='', hp=100+g['lead'],
                          damage=20+g['war']//4+g['intl']//10, note='전역에 등장하는 부대 지휘관이에요.')
        return code

    for i, ep in enumerate(EPISODES):
        groups = Counter(officers[k]['group'] for k in ep['enemy'] if isinstance(k, str))
        default = max(groups, key=groups.get, default='qun')
        team = []
        for slot, unit in enumerate(ep['enemy']):
            if isinstance(unit, dict):
                key = unit.get('code', f'npc_{i//10+1}_{i%10+1}_{slot}')
                unit = banner(key, unit['banner'], unit['base'], unit.get('group', default),
                              2*(i//10) if i >= 20 else 0)
            elif unit:
                g = officers[unit]
                banner('npc_sub_'+unit, g['name']+'군 부장', unit, g['group'])
            team.append(unit)
        stages.append((ep['title'], team, ep['rival']))
    return stages, foes
