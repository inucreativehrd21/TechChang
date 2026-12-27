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

from community import samguk_data as D, samguk_field as field, samguk_legends as L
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


class SamgukFieldDrawTests(SimpleTestCase):
    def test_running_officer_is_never_hidden(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node 가 없어요')
        field = Path(settings.BASE_DIR)/'static/samguk/field'
        done = subprocess.run([node, '--experimental-detect-module', '--input-type=module', '-e', RUN, (field/'show.js').as_uri()],
                              cwd=field, capture_output=True, text=True, encoding='utf-8', timeout=60)
        if 'bad option' in done.stderr:
            self.skipTest('node 가 오래된 판이에요')
        self.assertEqual(done.returncode, 0, done.stderr)
        seen = json.loads(done.stdout)
        self.assertGreater(seen['least'], 700)
        self.assertLess(seen['leaf'], .4)
