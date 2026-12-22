"""그림 경로와 도감 공개 상태가 실제 납품 자산과 맞는지 확인해요."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from community import samguk_data as D, samguk_legends as L
from community.templatetags.samguk_art import _portrait, sg_portrait


class SamgukArtTests(SimpleTestCase):
    def test_mounted_sprites_cover_the_roster(self):
        from community.samguk_campaign_battle import FOES, OFFICERS

        base = {'guanyu', 'lubu', 'liubei', 'caocao', 'zhangfei', 'zhaoyun'}
        self.check_sprites('men', 'men.js', {k for k, g in OFFICERS.items() if not g['female']} - base)
        self.check_sprites('women', 'fighters.js', {k for k, g in OFFICERS.items() if g['female']})
        self.check_sprites('foes', 'foes.js', {g['art'] for g in FOES.values()})

    def check_sprites(self, directory, profile, expected):
        from PIL import Image

        folder = Path(settings.BASE_DIR) / 'static/samguk/rpg'
        profiles = (folder / profile).read_text(encoding='utf8')
        keys = re.findall(r"^ (\w+):\[\d+,\d+,'#[0-9a-f]{6}','(?:axe|glaive|spear|sword)'\],$", profiles, re.M)
        self.assertCountEqual(keys, expected)
        self.assertEqual({p.stem for p in (folder / directory).glob('*.webp')}, expected)
        for key in keys:
            with self.subTest(code=key), Image.open(folder / directory / f'{key}.webp') as sprite:
                self.assertEqual(sprite.mode, 'RGBA')
                self.assertGreaterEqual(min(sprite.size), 180)
                self.assertIsNotNone(sprite.getbbox())

    def test_hidden_women_have_their_own_silk_tiles(self):
        source = (Path(settings.BASE_DIR) / 'static/samguk/rpg/officers.js').read_text(encoding='utf8')
        styles = dict(re.findall(r"(\w+):\['(\w+)','#", source))
        women = {k for k,officer in L.HIDDEN.items() if officer.female}
        self.assertEqual(women, {'zhurong','huangyueying','himiko'})
        for k in women:
            self.assertEqual(list(styles.values()).count(styles[k]),1)
            self.assertIn(f"style==='{styles[k]}'",source)

    def test_rare_campaign_officers_have_distinct_sprite_designs(self):
        from community.samguk_campaign_battle import OFFICERS

        source = (Path(settings.BASE_DIR) / 'static/samguk/rpg/regalia.js').read_text(encoding='utf8')
        designs = dict(re.findall(r"(\w+):'([a-z]+(?: [a-z]+){4})'", source))
        rare = {code for code, officer in OFFICERS.items() if officer['tier'] >= 3}
        self.assertFalse(rare - designs.keys())
        self.assertEqual(len({designs[code] for code in rare}), len(rare))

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
