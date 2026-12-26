"""One ordered source for campaign rules and the chapter reader."""
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

DIRECTORY = Path(__file__).resolve().parents[1] / 'static/samguk/rpg/story'
CHAPTERS = [json.loads(p.read_text(encoding='utf8')) for p in sorted(DIRECTORY.glob('ch*.json'))]
EPISODES = [e for ch in CHAPTERS for e in ch['episodes']]
STYLES = [e['style'] for e in EPISODES]
DUELISTS = [e.get('duelist') for e in EPISODES]
RAID_STAGE = 19

# 임무: (판정, 제한 시간, 화면 설명)
STANDARD = ('clear', 50, '50초 안에 이기기')
HOLD = ('hold', 40, '40초 동안 한 명이라도 버티기')
CHASE = ('chase', 36, '36초 안에 적을 모두 꺾기')
ESCORT = ('escort', 50, '대표 장수를 지키며 이기기')
VANGUARD = ('head', 50, '우리가 무너지기 전에 적 선봉 꺾기')
LAST = ('boss', 50, '병사 절반을 이끄는 적 대표와 겨뤄 이기기')
RULES = dict(STANDARD=STANDARD, HOLD=HOLD, CHASE=CHASE, ESCORT=ESCORT, VANGUARD=VANGUARD, LAST=LAST)
MISSIONS = [RULES[e['mission']] for e in EPISODES]
# 장마다 싸우는 전장. 첫 번째가 그 장의 마지막 전투가 벌어지는 곳이에요.
MAPS = ('wuzhang yiling guandu', 'hulao guandu wuzhang', 'guandu wuzhang yiling', 'changban hulao wuzhang',
        'hefei yiling wuzhang', 'fancheng guandu hefei', 'guandu', 'dingjun guandu fancheng', 'changban yiling',
        'chibi changban', 'hulao hefei chibi changban', 'hulao wuzhang fancheng', 'dingjun hulao yiling', 'hefei wuzhang',
        'dingjun', 'fancheng', 'yiling changban', 'yiling dingjun changban', 'wuzhang dingjun hulao', 'chibi hulao hefei dingjun')


# 산채에 숨어 있는 도적: (이름, 능력치를 빌리는 장수)
BANDITS = (('산적 두목', 'bocai'), ('산채 문지기', 'zhoucang'), ('산적 궁수', 'zhangbao_yt'), ('떠돌이 무사', 'guosi'),
           ('수적 두령', 'zhangliang'), ('도망 병사', 'liaohua'))


def battlefield(stage):
    maps = MAPS[stage//10].split()
    return maps[(9-stage%10) % len(maps)]


def load_stages(officers):
    foes, stages = {}, []
    martial = lambda g: g['war'] >= max(g['intl'], g['pol'])

    def body(g, group, name):
        """이름 없는 지휘관이 빌려 쓰는 몸. 같은 특기를 쓰는 1·2성 장수 가운데 이름에 따라 늘 같은 사람이에요."""
        pool = [k for k, o in officers.items() if o['tier'] <= 2 and not o['female']]
        for same in (lambda o: o['skill'] == g['skill'], lambda o: martial(o) == martial(g), lambda o: o['group'] == group):
            pool = [k for k in pool if same(officers[k])] or pool
        return pool[int(sha256(name.encode()).hexdigest(), 16) % len(pool)]

    def banner(code, name, base, group, bonus=0):
        g = officers[base].copy()
        if bonus:
            for key in ('lead','war','intl'):
                g[key] = min(95, g[key]+bonus)
        if group not in ('shu','wei','wu','yi','qun'):
            group = 'qun'
        foes[code] = dict(g, code=code, name=name, group=group, hanja='', tier=1,
                          rig=body(g, group, name),
                          note='전역에 등장하는 부대 지휘관이에요.')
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
    for i, (name, base) in enumerate(BANDITS):
        banner(f'npc_bandit_{i}', name, base, 'qun')
    return stages, foes
