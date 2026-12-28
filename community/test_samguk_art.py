"""그림 경로와 도감 공개 상태가 실제 납품 자산과 맞는지 확인해요."""
import json
import re
import shutil
import subprocess
from io import StringIO
from pathlib import Path

from PIL import Image
from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase

from community import samguk_campaign_battle as battle, samguk_data as D, samguk_field as field, samguk_legends as L
from community.templatetags.samguk_art import _portrait, sg_portrait


class SamgukArtTests(SimpleTestCase):
    def test_every_file_the_game_loads_is_there(self):
        """전투 그림, 전장, 소리, 이야기, 영지 그림을 배포 점검과 같은 목록으로 확인해요."""
        call_command('samguk_preflight', stdout=StringIO())

    def test_every_catalog_character_resolves_to_existing_portrait(self):
        folder = Path(settings.BASE_DIR) / 'static/samguk/officer'
        for code in set(D.GENERAL) | set(L.HIDDEN):
            art, name = _portrait(code)
            self.assertTrue(name, code)
            for size in ['', '160']:
                self.assertTrue((folder / size / f'{art}.webp').is_file(), code)

    def test_unknown_card_does_not_disclose_portrait_or_name(self):
        markup = str(sg_portrait('diaochan', 'unknown'))
        self.assertIn('_unknown.webp', markup)
        self.assertNotIn('diaochan', markup)
        self.assertNotIn('초선', markup)

    def test_female_and_hidden_portraits_are_distinct_assets(self):
        for code in ['daqiao', 'xiaoqiao', 'zhenji', 'diaochan', 'huangyueying', 'zhurong', 'himiko']:
            self.assertEqual(_portrait(code)[0], code)


class SamgukScreenTests(SimpleTestCase):
    realm = Path(settings.BASE_DIR)/'static/samguk/realm'

    def setUp(self):
        self.code = {p.name: p.read_text(encoding='utf-8') for p in self.realm.glob('*.js')}

    def test_every_button_has_exactly_one_deed(self):
        """두 화면이 같은 이름을 쓰면 나중 것이 앞의 단추를 가로채요. 객잔과 관문이 그랬어요."""
        deeds = [name for text in self.code.values() for name in re.findall(r"(?<![\w.$])on\('([\w-]+)'", text)]
        self.assertEqual(sorted(deeds), sorted(set(deeds)))
        page = (Path(settings.BASE_DIR)/'templates/community/samguk/realm.html').read_text(encoding='utf-8')
        used = re.findall(r'''button\('([\w-]+)'|data-do="([\w-]+)"''', page+''.join(self.code.values()))
        self.assertLessEqual({a or b for a, b in used}, set(deeds))

    def test_every_name_has_its_picture(self):
        """그림판은 이름의 차례로 칸을 찾아요. 이름이 빠지면 빈 칸이 나와요."""
        sheet = {k: v.split() for k, v in re.findall(r"export const (THINGS|TILES|SEALS) = '([^']+)'", self.code['core.js'])}
        for names in sheet.values():
            self.assertEqual(len(names), len(set(names)))
        self.assertLessEqual({n for text in self.code.values() for n in re.findall(r"\b(?:art|bit)\('([\w-]+)'", text)}, set(sheet['THINGS']))
        self.assertLessEqual(set(field.M), set(sheet['TILES']))
        self.assertLessEqual({p['hanja'] for p in [*field.PAS.values(), *field.KIND.values()]}, set(sheet['SEALS']))

    def test_every_officer_has_a_face_cell(self):
        """얼굴 그림판도 차례로 칸을 찾아요. 장수를 더하고 그림판을 다시 그리지 않으면 엉뚱한 얼굴이 나와요."""
        field = self.realm.parent/'field'
        code, css = (field/'faces.js').read_text(encoding='utf-8'), (self.realm/'realm.css').read_text(encoding='utf-8')
        names, cols = re.search(r"LIST = '([^']+)'", code)[1].split(), int(re.search(r'COLS = (\d+)', code)[1])
        rows = -(-len(names)//cols)
        self.assertEqual(names, sorted(p.stem for p in (field/'rigs').glob('*.json')))
        self.assertIn(f'background-size:{cols}00% {rows}00%;background-position:calc(var(--c)/{cols-1}*100%) calc(var(--r)/{rows-1}*100%)', css)
        with Image.open(self.realm/'ui/faces.webp') as sheet:
            self.assertEqual(sheet.size, (cols*48, rows*48))

    def test_every_painted_file_is_used(self):
        css = (self.realm/'realm.css').read_text(encoding='utf-8')+(self.realm.parent/'field/player.css').read_text(encoding='utf-8')
        self.assertEqual({p.name for p in (self.realm/'ui').iterdir()}, set(re.findall(r'ui/([\w-]+\.webp)', css)))
        # 예전 사파리는 그림 주소를 변수와 한 줄에 쓰면 페이지를 기준으로 찾아서 그림이 모두 빠져요.
        self.assertEqual([d for d in re.findall(r'[{;]([\w-]+:[^;{}]*url\([^;{}]*)', css) if d.startswith('--') or 'var(' in d], [])


# 900칸을 한 번에 달리는 장수를 그려서, 어느 장면에서도 몸이 잘리거나 앞의 나무에 묻히지 않는지 봐요.
RUN = """
import fs from 'fs';
const {Show} = await import(process.argv[1]), names = ['guanyu', 'lubu'], res = {};
for (const c of names) { const def = JSON.parse(fs.readFileSync(`rigs/${c}.json`, 'utf8')), [w, h] = def.atlas; res[c] = {def, atlas: {px: new Uint32Array(w*h).fill(0xff8080ff), w, h}} }
const LEAF = 0xff00ff00, tree = {px: new Uint32Array(1e4).fill(LEAF), w: 100, h: 100, ax: 50, ay: 100};
const W = new Show(res, {px: new Uint32Array(720*405), w: 720, h: 405, k: .6, props: [{x: 640, y: 480, im: tree}]}, {ss: 1}), ev = [];
for (let t = 0; t <= 4; t += .2) ev.push([+t.toFixed(1), 'pos', [[100+900*Math.min(1, t/3), 450, 1, 100, 0], [1080, 450, -1, 100, 0]]]);
W.fight({units: names.map((code, side) => ({code, side, slot: 0, max: 100, name: code, art: '', group: ''})), ev, t: 4, win: true});
let least = 1e9, leaf = 0;
for (let T = .6; T < 4; T += .1) { W.frame(T, .1); const who = W.S.who, a = W.A[0], x = Math.round(W.S.under(a)); let n = 0, k = 0; for (let i = 0; i < who.length; i++) if (who[i] && Math.abs(i%640-x) < 60) { n++; k += W.S.fb[i] === LEAF } least = Math.min(least, n); leaf = Math.max(leaf, k/n) }
console.log(JSON.stringify({least, leaf}));
"""

# 고유 장수의 기술 동작이 규칙의 시각과 거리를 지키고 겨눔 자세로 돌아오는지 재고, 여포가 도약하는 판을 끝까지 그려요.
ACT = """
import fs from 'fs';
const [{Actor}, {Show}, {GESTURE}] = await Promise.all(['actor.js', 'show.js', 'forms.js'].map(f => import(new URL(f, process.argv[1])))), {codes, recs} = JSON.parse(fs.readFileSync(0, 'utf8')), [rec] = recs;
const load = c => { const def = JSON.parse(fs.readFileSync(`rigs/${c}.json`, 'utf8')), [w, h] = def.atlas; return {def, atlas: {px: new Uint32Array(w*h), w, h}} };
const acts = {}, bad = [], fine = (P, why) => Object.values(P).every(Number.isFinite) || bad.push(why);
for (const c of codes) { const {def, atlas} = load(c), A = new Actor(def, atlas, def.style, {code: c}), m = A.m.sig, P = m.at(m.dur);
  for (let t = 0; t <= m.dur; t += .05) fine(m.at(t), c);
  if (GESTURE[c] && !['trail', 'rush'].includes(GESTURE[c])) { A.gesture(GESTURE[c], 1); for (let t = .9; t < 2.6; t += .05) fine(A.sample(t).P, c + ' ' + GESTURE[c]); }
  acts[c] = {hit: m.hit, dx: m.dx || 0, off: Math.max(...['px', 'py', 'lean', 'frx', 'fry', 'flx', 'fly', 'gf', 'gu', 'gr'].map(k => Math.abs(P[k]-A.g[k]-(['px', 'frx', 'flx'].includes(k) ? m.dx || 0 : 0))))}; }
const res = {}; for (const u of rec.units) res[u.rig || u.code] = load(u.rig || u.code);
const show = rec => new Show(res, {px: new Uint32Array(720*405), w: 720, h: 405, k: .6}, {ss: 1}).fight(rec), W = show(rec);
for (let T = 0; T < W.len; T += .15) { W.frame(T, .15); for (const a of W.A) fine(a.s.P, a.code + ' ' + T.toFixed(1)); }
const [, , i, , , , x, , land] = rec.ev.find(e => e[1] === 'leap');
const over = says => { const big = says.find(s => s.kind === 'word'); return says.filter(s => s.kind === 'talk' && s.i !== big.i && s.t < big.end && s.end > big.t).length };
console.log(JSON.stringify({acts, bad, gap: Math.abs(W.A[i].posAt(W.TM(land)).x - x), over: recs.map(r => over(show(r).says)), extra: Object.keys(GESTURE).filter(c => !codes.includes(c))}));
"""

# 고유 장수마다 상징 그림을 때를 나눠 그리고, 찍힌 점을 세요. me 기술을 쓰는 장수, aid 도움을 받는 장수, left 끝난 뒤에 남은 점
SIGNS = """
import fs from 'fs';
const [{Show, SIG}, {SIGN, sign}, {sample}] = await Promise.all(['show.js', 'signs.js', 'sample.js'].map(f => import(new URL(f, process.argv[1])))), {codes} = JSON.parse(fs.readFileSync(0, 'utf8')), dots = {};
const load = c => { const def = JSON.parse(fs.readFileSync(`rigs/${c}.json`, 'utf8')), [w, h] = def.atlas; return {def, atlas: {px: new Uint32Array(w*h), w, h}} }, foe = load('caoren');
for (const c of Object.keys(SIGN)) { const me = load(c), W = new Show({[c]: me, caoren: foe}, {px: new Uint32Array(720*405), w: 720, h: 405, k: .6}, {ss: 1}).fight(sample({code: c}, {code: 'caoren'}, me.def.style)), S = W.S; W.frame(1, .1);
  const count = (e, t) => { S.fb.fill(0); sign(S, t, e, -1); sign(S, t, e, 1); return S.fb.reduce((n, v) => n + (v !== 0), 0) }, L = W.fx.filter(e => e.type === 'sign');
  const most = ally => Math.max(0, ...L.filter(e => !!e.ally === ally).flatMap(e => [.1, .3, .5, .7, .9, 1.1, 1.3, 1.6].map(t => count(e, e.t0 + t))));
  dots[c] = {me: most(false), aid: SIG[me.def.style.s].aid ? most(true) : null, left: L.reduce((n, e) => n + count(e, e.end + .01), 0)}; }
console.log(JSON.stringify({dots, bare: codes.filter(c => !SIGN[c])}));
"""


class SamgukFieldDrawTests(SimpleTestCase):
    def node(self, script, given=''):
        node = shutil.which('node')
        if not node:
            self.skipTest('node 가 없어요')
        folder = Path(settings.BASE_DIR)/'static/samguk/field'
        done = subprocess.run([node, '--experimental-detect-module', '--input-type=module', '-e', script, (folder/'show.js').as_uri()],
                              cwd=folder, input=given, capture_output=True, text=True, encoding='utf-8', timeout=60)
        if 'bad option' in done.stderr:
            self.skipTest('node 가 오래된 판이에요')
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_every_signature_keeps_the_rule_clock(self):
        """안무는 보는 맛일 뿐이라, 맞는 때와 나아간 거리가 규칙과 다르면 안 돼요."""
        side = lambda *team: dict(team=[*team], types=[0]*3, men=[1500]*3, t=0, captain=None)
        fights = [battle.melee(side('lubu', 'liaohua', 'zhoucang'), side('zhangfei', 'guanyu', 'zhaoyun'), seed=n, place='wuzhang', title='시험')['rec'] for n in range(16)]
        seen = self.node(ACT, json.dumps(dict(codes=[*field.PAS], recs=[r for r in fights if any(e[1] == 'leap' for e in r['ev'])])))
        self.assertEqual((seen['bad'], seen['extra']), ([], []))
        self.assertLess(seen['gap'], 3)
        self.assertEqual(sum(seen['over']), 0)                      # 이름을 크게 띄우는 동안은 그 장수만 말해요
        for code, act in seen['acts'].items():
            rule = field.M[battle.MOTIF[code]]
            with self.subTest(code=code):
                self.assertIn(rule['cast'], act['hit'])
                self.assertEqual(act['dx'], rule.get('dx', 0))
                self.assertLess(act['off'], 1.5)

    def test_every_signature_brings_its_own_picture(self):
        """고유 기술에는 장수마다 다른 상징이 함께 나와요. 관우의 청룡과 제갈량의 비바람은 따로 그려요."""
        seen = self.node(SIGNS, json.dumps(dict(codes=[*field.PAS])))
        self.assertEqual(sorted(seen['bare']), ['guanyu', 'zhugeliang'])
        self.assertLessEqual(set(seen['dots']), set(field.PAS))
        for code, dots in seen['dots'].items():
            with self.subTest(code=code):
                self.assertGreater(dots['me'], 1000)
                self.assertTrue(dots['aid'] is None or dots['aid'] > 1000, dots)
                self.assertEqual(dots['left'], 0)

    def test_running_officer_is_never_hidden(self):
        seen = self.node(RUN)
        self.assertGreater(seen['least'], 700)
        self.assertLess(seen['leaf'], .4)
