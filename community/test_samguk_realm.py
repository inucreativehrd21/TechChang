"""영지·성장·전투 규칙과 옛 저장 옮기기. 앞의 넷은 DB 없이 규칙만 봐요."""
from copy import deepcopy
from io import StringIO
from itertools import combinations
from random import Random
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings

from . import (samguk_campaign as campaign, samguk_campaign_battle as battle, samguk_convert as convert, samguk_estate as estate,
               samguk_field as field, samguk_growth as growth, samguk_passive as passive, samguk_world as world)
from .management.commands.samguk_tune_officers import HIGH, LOW
from .models import SamgukArena, SamgukCampaign, SamgukFort
from .samguk import GameError
from .test_samguk import verified

HOUR, MINUTE = estate.HOUR, 60_000
OFFICERS = battle.OFFICERS


def town(hall=1, grain=10**6, **levels):
    """본채와 건물 단계를 정한 영지. 자리는 겹치지 않게 놓아요."""
    e = dict(estate.fresh(0), grain=grain, b=[dict(i=1, k='hall', x=8, y=7, l=hall)])
    for n, (kind, level) in enumerate(levels.items(), 2):
        e['b'].append(dict(i=n, k=kind, x=4*(n % 5), y=0 if n < 7 else 16, l=level, **(dict(s=0, at=0) if kind == 'farm' else {})))
    e['seq'] = len(e['b'])
    e['yard'] = [None]*max(1, estate.slots(e))
    e['army'] = dict(n=0, at=0)
    return e


class EstateTests(SimpleTestCase):
    def refuse(self, message, fn, *args):
        with self.assertRaisesRegex(GameError, message):
            fn(*args)

    def test_building_rules(self):
        e = town(grain=1_000)
        for spot in ((8, 7), (6, 5), (-1, 0), (18, 0), (0.5, 0), (True, 0), ('0', 0)):
            self.refuse('빈자리', estate.build, e, 'farm', *spot, 0)
        self.refuse('본채가 2단계', estate.build, e, 'clinic', 0, 0, 0)
        self.refuse('지을 수 없는', estate.build, e, 'castle', 0, 0, 0)
        farm = estate.build(e, 'farm', 0, 0, 0)
        self.assertEqual((e['grain'], farm['end']), (700, MINUTE))
        self.refuse('본채가 3단계', estate.build, e, 'farm', 4, 0, 0)
        self.refuse('올릴 수 없는', estate.upgrade, e, farm['i'], 0)     # 아직 짓는 중이에요
        estate.build(e, 'store', 4, 0, 0)
        self.refuse('일꾼', estate.build, e, 'spear', 0, 4, 0)
        self.refuse('일꾼', estate.wall, e, None)
        estate.settle(e, 2*MINUTE)
        self.refuse('군량이 200', estate.build, e, 'spear', 0, 4, 2*MINUTE)
        self.refuse('더 지을 수 없어요', estate.build, town(hall=9, store=1), 'store', 0, 4, 0)
        self.refuse('본채를 먼저', estate.upgrade, town(hall=2, farm=2), 2, 0)
        self.refuse('가장 높은', estate.upgrade, town(hall=10), 1, 0)
        self.assertEqual([estate.workers(town(hall=n)) for n in (1, 4, 8)], [2, 3, 4])

    def test_decorations_are_instant_and_sell_for_half(self):
        e = town(grain=1_000)
        estate.build(e, 'farm', 0, 0, 0)
        estate.build(e, 'store', 4, 0, 0)                       # 일꾼이 모두 바빠도 장식은 놓을 수 있어요
        lamp = estate.build(e, 'flag', 19, 19, 0)['i']
        self.refuse('빈자리', estate.build, e, 'path', 19, 19, 0)
        estate.move(e, lamp, 19, 18)
        self.refuse('빈자리', estate.move, e, lamp, 0, 0)
        self.assertEqual(estate.remove(e, lamp), dict(grain=100))
        self.assertEqual(e['grain'], 1_000-300-400-200+100)
        self.refuse('허물 수 없어요', estate.remove, e, 1)

    def test_time_passes_the_same_in_one_step_or_many(self):
        """며칠 만에 들어와도, 자주 들어와도 결과가 같아야 해요."""
        e = town(hall=3, farm=2, spear=1, yard=2, store=2)
        estate.seat(e, 0, 'liaohua', 0)
        estate.upgrade(e, 2, 0)
        estate.upgrade(e, 3, 10*MINUTE)
        once, often = deepcopy(e), deepcopy(e)
        drill = estate.settle(once, 9*HOUR)
        steps = {}
        for n in range(1, 109):
            for code, amount in estate.settle(often, n*5*MINUTE).items():
                steps[code] = steps.get(code, 0)+amount
        self.assertAlmostEqual(drill['liaohua'], steps['liaohua'], places=4)
        self.assertAlmostEqual(once['b'][1]['s'], often['b'][1]['s'], places=4)
        self.assertAlmostEqual(once['army']['n'], often['army']['n'], places=4)
        self.assertEqual([b['l'] for b in once['b']], [3, 3, 2, 2, 2])
        # 30분 뒤에 끝난 공사는 그때부터 더 많이 거둬요.
        rate = lambda n: estate.HARVEST[n-1]*estate.FARM_SHARE
        self.assertAlmostEqual(once['b'][1]['s'], rate(2)*.5+rate(3)*8.5, places=4)
        self.assertFalse(once['jobs'])

    def test_farms_and_stores_have_limits(self):
        e = town(farm=1, grain=0)
        self.refuse('아직 거둘', estate.collect, e)
        estate.settle(e, 100*HOUR)
        full = estate.HARVEST[0]*estate.FARM_SHARE*estate.FARM_HOURS
        self.assertAlmostEqual(e['b'][1]['s'], full)
        self.assertEqual(estate.collect(e)['grain'], estate.CELLAR)     # 군량창고가 없으면 곳간만큼만 담아요
        self.assertAlmostEqual(e['b'][1]['s'], full-estate.CELLAR)
        self.refuse('가득', estate.collect, e)
        self.assertEqual(estate.gain(dict(e, grain=99_999), 500), 0)
        self.refuse('거둘 농장이 없어요', estate.collect, town())

    def test_walls(self):
        e = town(hall=2, grain=950)
        self.assertEqual(estate.wall(e, None), dict(walls=[0, 1, 2], spent=900))
        self.assertEqual(e['walls'], [1]*3+[0]*9)
        e['grain'] = 10**6
        self.assertEqual(estate.wall(e, None)['walls'], [*range(3, 12)])    # 낮은 칸부터 채워요
        estate.wall(e, 5)
        self.refuse('본채 단계', estate.wall, e, 5)
        self.assertAlmostEqual(estate.wall_level(e), 13/12)
        for bad in (12, -1, True, '1'):
            self.refuse('칸을', estate.wall, e, bad)

    def test_soldiers(self):
        e = town(hall=1, grain=5_000)
        self.assertEqual((estate.army_cap(e), estate.send_cap(e)), (10_800, 4_500))
        estate.levy(e, 3_000)
        self.assertEqual((e['army']['n'], e['grain']), (3_000, 2_000))
        self.refuse('모자라요', estate.levy, e, 2_100)
        self.refuse('가득', estate.levy, dict(e, grain=10**6), 8_000)
        self.assertEqual(estate.spend(e, 2_000, 1_000, True), (400, 600))
        self.assertEqual(estate.spend(e, 2_000, 1_000, False), (700, 300))
        self.assertEqual(estate.spend(e, 2_000, 1_000, True, free=True), (0, 1_000))
        self.assertEqual(e['army']['n'], 1_900)
        self.assertEqual(estate.spend(town(hall=3, clinic=5), 1_000, 0, True), (300, 700))
        estate.settle(e, estate.REFILL_HOURS*HOUR)
        self.assertEqual(e['army']['n'], estate.army_cap(e))

    def test_training_seats(self):
        e = town(hall=3, yard=3)
        self.assertEqual(estate.slots(e), 2)
        estate.seat(e, 0, 'liaohua', 0)
        self.refuse('이미 훈련', estate.seat, e, 1, 'liaohua', 0)
        self.refuse('자리', estate.seat, e, 2, 'zhoucang', 0)
        self.assertAlmostEqual(estate.settle(e, HOUR)['liaohua'], estate.DRILL*(1+2*estate.DRILL_STEP))
        estate.seat(e, 0, None, HOUR)
        self.assertEqual(estate.settle(e, 2*HOUR), {})

    def test_tables_only_grow(self):
        for table in (estate.HARVEST, estate.STORE, estate.HALL_COST, estate.COST, estate.HALL_TIME, estate.TIME, estate.WALL_COST):
            self.assertEqual((len(table), sorted(set(table))), (estate.LEVEL_MAX, [*table]))


class GrowthTests(SimpleTestCase):
    def test_limit_break_adds_the_same_number_to_everyone_in_a_class(self):
        for kind, (name, step, *_) in enumerate(growth.LIMIT):
            gains = set()
            for code, g in OFFICERS.items():
                if g['troop'] == kind:
                    before, after = (growth.mods(code, g, g['tier'], 0, n) for n in (0, 10))
                    gains.add(round(after.get(name, 0)-before.get(name, 1 if name in ('cd', 'rate') else 0), 6))
                    self.assertEqual((before['hp'], before['atk']), (after['hp'], after['atk']))
            self.assertEqual(gains, {round(10*step, 6)}, growth.CLASSES[kind])

    def test_every_pair_of_classes_has_its_own_effect(self):
        self.assertEqual(set(growth.PAIRS), set(combinations(range(6), 2)))
        self.assertEqual(len({text for _, text, _ in growth.PAIRS.values()}), 15)
        self.assertEqual([len(growth.synergy(kinds)) for kinds in ([0, 0, 0], [0, 0, 1], [0, 1, 2])], [0, 1, 3])
        team = ['guanyu', 'zhaoyun', 'zhugeliang']
        effect = growth.team_mods(team, OFFICERS, [4]*3, [0]*3, [0]*3)
        alone = [growth.mods(c, OFFICERS[c], 4) for c in team]
        self.assertTrue(all(a != b for a, b in zip(effect, alone)))     # 셋이 모두 받아요

    def test_stars_and_levels(self):
        self.assertEqual(sorted(growth.NEED.values()), [*growth.NEED.values()])
        for tier in range(1, 5):
            steps = [growth.power(tier, star, level) for star in range(tier, 6) for level in range(0, 11, 2 if star < 5 else 11)]
            self.assertEqual(steps, sorted(steps))
            self.assertEqual(steps[0], 1)
        self.assertEqual(growth.progress(1, 0), (0, 0, False))
        self.assertEqual(growth.progress(1, growth.NEED[1])[::2], (10, True))
        self.assertEqual(growth.progress(5, 0), (10, 1, False))

    def test_officer_adjustments_reach_the_right_battle(self):
        self.assertEqual(set(battle.FIT), set(OFFICERS))
        for code, row in battle.FIT.items():
            plain = growth.mods(code, battle.UNITS[code], 5)
            for kind in (battle.MELEE, battle.WAR, battle.SOLO):
                self.assertTrue(LOW <= row[kind] <= HIGH, code)
                mod = battle.mods(dict(team=[code], grow=[[5, 0, 0, None]]), kind)[0]
                self.assertAlmostEqual(mod['hp'], plain['hp']*row[kind])
                self.assertAlmostEqual(mod['atk'], plain['atk']*row[kind])
        five, two = (battle.mods(dict(team=[c], grow=[[star, 0, 0, None]]), battle.SOLO)[0]
                     for c, star in (('guanyu', 5), ('luzhi', 2)))
        rng = Random(11)                                        # 보정이 없을 때는 5성 관우가 2성 노식에게 열에 한 번쯤만 이겼어요
        won = [battle.bout(('guanyu', n % 3, five), ('luzhi', n//3 % 3, two), place, rng, log=False)['win']
               for n, place in enumerate([*battle.PLACES]*3)]
        self.assertGreater(sum(won), len(won)/3)                # 보정하면 열에 여섯 번쯤 이겨요. 스물일곱 판이라 셋에 하나를 넘는지만 봐요

    def test_every_officer_has_a_passive_with_readable_text(self):
        self.assertLessEqual(set(passive.PAS), set(OFFICERS))
        self.assertEqual({g['skill'] for g in OFFICERS.values()}, set(passive.KIND))
        for code in [*passive.PAS, *passive.KIND]:
            with self.subTest(code=code):
                self.assertRegex(passive.text(code), r'^[^{}<>→—]{8,}$')
        self.assertEqual(len({p['name'] for p in passive.PAS.values()}), len(passive.PAS))
        rare = [g['artName'] for g in OFFICERS.values() if g['tier'] >= 3]
        self.assertEqual(len(rare), len(set(rare)))             # 3성부터는 저마다의 기술이 있어요


class FieldTests(SimpleTestCase):
    def test_nobody_walks_through_water_or_walls(self):
        """아홉 전장에서 3대3과 병사 전투를 한 판씩 하고, 기록에 남은 자리를 모두 확인해요.

        기록은 0.2초마다라, 모퉁이를 돌 때 두 자리를 이은 선이 벽 끝을 스칠 수 있어요. 그런 걸음은 천에 하나도 안 돼요."""
        roster = [c for c, g in OFFICERS.items() if g['tier'] >= 3]
        steps = cuts = 0
        for n, name in enumerate(field.MAPS):
            ground = field.field(name)
            sides = [dict(team=roster[6*n+k:6*n+k+3], types=[0, 1, 2], men=[1500]*3) for k in (0, 3)]
            fights = [[[(c, i+3*battle.ranged(c), m) for i, (c, m) in enumerate(zip(s['team'], battle.mods(s, 0)))] for s in sides],
                      [[(c, i, i, 150, m) for i, (c, m) in enumerate(zip(s['team'], battle.mods(s, 1)))] for s in sides]]
            for teams in fights:
                r = field.run(teams, battle.UNITS, battle.MOTIF, 7+n, name, log=True)
                last = {}
                for event in r['ev']:
                    for i, p in enumerate(event[2]) if event[1] == 'pos' else ():
                        x, y, hp = p[0], p[1], p[3]
                        if hp <= 0:
                            last.pop(i, None)
                            continue
                        steps += 1
                        self.assertTrue(ground.free(x, y) or ground.at(min(1199, max(1, x)), y) not in '~#f', (name, event[0], x, y))
                        cuts += i in last and not ground.line(*last[i], x, y, '~#f')
                        last[i] = x, y
        self.assertGreater(steps, 5_000)
        self.assertLess(cuts, steps/1_000)

    def test_lubu_leaps_slams_and_spins(self):
        """인중여포는 한 판에 한 번: 포효하고 뛰어들어 내리찍고 돌려 베요. 그동안 쓰러지지 않고, 설 수 있는 땅에 내려서요."""
        side = lambda *team: dict(team=[*team], types=[0]*3, men=[1500]*3, t=0, captain=None)
        done = ended = 0
        for seed, (place, fight) in enumerate([(p, f) for p in field.MAPS for f in (battle.war, battle.melee)]):
            ev = fight(side('lubu', 'liaohua', 'zhoucang'), side('zhangfei', 'guanyu', 'zhaoyun'), seed=seed, place=place, title='시험')['rec']['ev']
            self.assertTrue(all(0 < e[10] <= 150 for e in ev if e[1] == 'hit' and len(e) > 10))
            leaps = [e for e in ev if e[1] == 'leap']
            self.assertLessEqual(len(leaps), 1)
            for t, _, me, _, _, _, x, y, land, spin in leaps:
                roar = next(e for e in ev if e[1] == 'pas' and e[2] == me)
                self.assertTrue(roar[0] < t < land < spin < roar[5])
                self.assertFalse([e for e in ev if e[1] == 'ko' and e[3] == me and e[0] < roar[5]])
                self.assertTrue(field.field(place).free(x, y), (place, x, y))
                blows = [(e[0], e[3]) for e in ev if e[1] == 'crash']
                self.assertEqual(blows, [(land, 0), (spin, 1)][:len(blows)])
                done += len(blows) == 2
                if fight is battle.melee:                           # 떠 있는 동안 전투가 끝나도 겨눈 자리에 내려서요
                    with patch.dict(field.P, limit=t+.2):
                        cut = fight(side('lubu', 'liaohua', 'zhoucang'), side('zhangfei', 'guanyu', 'zhaoyun'), seed=seed, place=place, title='시험')['rec']
                    x, y = next((e[6], e[7]) for e in cut['ev'] if e[1] == 'leap')
                    self.assertLess(cut['t'], land)
                    self.assertTrue(field.field(place).free(x, y), (place, x, y))
                    ended += 1
        self.assertGreater(done, 5)
        self.assertGreater(ended, 2)

    def test_same_seed_same_battle_and_small_records(self):
        side = lambda *team: dict(team=[*team], types=[0, 1, 2], men=[1500]*3, t=0, captain=None)
        a, b = side('guanyu', 'zhangfei', 'liubei'), side('caocao', 'xiahoudun', 'guojia')
        for fight in (battle.war, battle.melee):
            one, two = (fight(a, b, seed=5, place='chibi', title='시험') for _ in range(2))
            self.assertEqual(one, two)
            self.assertNotEqual(one['rec'], fight(a, b, seed=6, place='chibi', title='시험')['rec'])
            packed = battle.pack(one['rec'])
            self.assertLess(len(packed), 60_000)
            self.assertEqual(battle.pack(battle.unpack(packed)), packed)
        relay = battle.relay(dict(a, t=[0, 1, 2]), dict(b, t=[2, 1, 0]), seed=5, place='hulao', title='시험')
        rounds = relay['rec']['rounds']
        self.assertTrue(3 <= len(rounds) <= 5)
        self.assertEqual(rounds[0]['at'], [0, 0])
        self.assertEqual(sum(hp > 0 for hp in relay['left'][:3]) > 0, relay['win'])


# 2026-12 전면 개편 직전에 저장된 모양. 돌파 두 단계(1성은 한 장, 두 장)와 부대 셋의 수비대가 있어요.
OLD = dict(team=['liaohua', 'zhoucang', 'jianyong'], owned=['liaohua', 'zhoucang', 'jianyong', 'guanyu'], seen=['caocao'],
           recruits=dict(liaohua=9, zhoucang=1, jianyong=3, guanyu=2), scenes=['0-3', '0-4'], level=7, stage=6, pos=[0, 2, 4], aim=[-1]*3, t=2,
           captain=None, points=450, logs=[dict(id=3, frames=[])], first=False, count=12, target='zhaoyun', stamps=2, history=['guanyu'], boss=None,
           scrolls=4, heroes=1, welcome=dict(claimed=2, last='2026-12-26'), ranks=dict(liaohua=2, zhoucang=0), day='2026-12-27', claimed=[0, 1],
           presets={'1': dict(team=['zhoucang', 'liaohua', 'guanyu'], pos=[0, 2, 4], aim=[-1]*3, captain='guanyu')}, bonds=[0], cast=1,
           legends={key: dict(step=1, progress=dict(count=2, hp=[1, 1, 1]) if key == 'kimyusin' else {}, done=False, recruited=False)
                    for key in ('kimyusin', 'yuji')},
           estate=dict(level=[2, 1, 3, 2, 4], stock=[30, 20, 10, 400], clock=[0]*4, grain=900, plots=[0, 1, 2, 3, 4], governors=['jianyong', None],
                       bonus=[12, 0]))


class ConvertTests(TestCase):
    def old_account(self, name='oldhand', **changes):
        user = verified(name)
        row = SamgukCampaign.objects.create(user=user, state=dict(deepcopy(OLD), **changes), revision=5)
        guard = dict(team=OLD['team'], t=1, pos=[0, 2, 4], aim=[-1]*3, captain='liaohua')
        fort = SamgukFort.objects.create(campaign=row, defense=guard, version=3)
        for mode in (0, 1):
            SamgukArena.objects.create(fort=fort, mode=mode, season='pre', rating=1234, version=1,
                                       defense=guard if mode == 0 else dict(team=OLD['team'], ranks=dict(liaohua=2)))
        return user

    def check(self, s):
        for key in ('points', 'level', 'stamps', 'scrolls', 'heroes', 'owned', 'recruits', 'count', 'target', 'bonds', 'scenes', 'welcome'):
            self.assertEqual(s[key], OLD[key], key)
        self.assertEqual((s['v'], s['limits'], s['stars'], s['logs']), (convert.VERSION, {}, {}, []))
        # 요화는 타고난 별로 돌아가고, 돌파에 쓴 카드는 경험치가 돼요. 남은 카드는 한계돌파에 써요.
        used = convert.used_cards(OFFICERS['liaohua']['tier'], 2)
        self.assertGreater(used, 0)
        self.assertEqual(s['exp']['liaohua'], used*convert.EXP_PER_CARD)
        self.assertEqual(s['cards'], dict(liaohua=8-used, jianyong=2, guanyu=1))
        e = s['estate']
        self.assertEqual([estate.level(e, k) for k in ('hall', 'farm', 'store', *estate.CAMPS)], [4, 2, 4, 2, 1, 3])
        self.assertTrue(all(estate.fits(e, b['k'], b['x'], b['y'], skip=b['i']) for b in e['b']))
        self.assertEqual(e['gov'], ['jianyong', None])
        self.assertGreaterEqual(e['army']['n'], estate.send_cap(e))     # 바로 한 판은 나갈 수 있어요
        self.assertEqual(s['presets']['1']['captain'], 'guanyu')
        self.assertEqual(s['legends']['kimyusin'], dict(step=1, progress={}, done=False, recruited=False))

    def test_visiting_converts_the_account(self):
        with override_settings(SAMGUK_WORLD_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=True, SAMGUK_ENABLED=True, GAME_CONTROLS_USE_DB=False):
            user = self.old_account()
            reply = campaign.execute(user, {'op': 'sync'})
            self.check(reply['state'])
            for key in ('team', 'types', 'men', 't', 'captain'):
                self.assertIn(key, reply['state'])
            fort = SamgukFort.objects.get()
            self.assertEqual((fort.defense['types'], fort.defense['map'], fort.version), ([battle.natural(c) for c in OLD['team']], 'wuzhang', 4))
            self.assertEqual([len(a.defense['grow']) for a in SamgukArena.objects.order_by('mode')], [3, 3])
            self.assertEqual({a.rating for a in SamgukArena.objects.all()}, {1234})
            view = campaign.execute(user, dict(op='world', value=dict(action='arena')))['result']
            self.assertEqual(view['modes'][1]['defense']['t'], [OFFICERS[c]['spec'] for c in OLD['team']])
            again = campaign.execute(user, {'op': 'sync'})
            self.assertEqual(again['state']['moved'], 1)            # 바뀐 점 안내는 첫 행동을 하면 사라져요
            campaign.execute(user, dict(op='fight', revision=again['revision'], plan=dict(stage=6)))
            self.assertNotIn('moved', SamgukCampaign.objects.get().state)

    def test_command_checks_first_and_runs_once(self):
        self.old_account()
        run = lambda *args: (out := StringIO(), call_command('samguk_convert', *args, stdout=out))[0].getvalue()
        self.assertIn('옮긴 계정 1', run('--check'))
        self.assertEqual(SamgukCampaign.objects.get().state, OLD)
        self.assertNotIn('types', SamgukFort.objects.get().defense)
        self.assertIn('옮긴 계정 1', run())
        self.check(SamgukCampaign.objects.get().state)
        self.assertEqual(run().strip(), '이미 옮긴 계정 1')
        # 옮긴 성주가 아직 다시 들어오지 않았어도 다른 성주의 지도와 성 구경에 그대로 보여요.
        with override_settings(SAMGUK_WORLD_ENABLED=True, SAMGUK_CAMPAIGN_ENABLED=True, SAMGUK_ENABLED=True, GAME_CONTROLS_USE_DB=False):
            me, fort = verified('neighbour'), SamgukFort.objects.get()
            campaign.execute(me, {'op': 'sync'})
            look = lambda **value: campaign.execute(me, dict(op='world', value=value))['result']
            city = next(c for c in look(action='map', zone=world.region(fort))['cities'] if c['id'] == fort.pk)
            self.assertEqual((city['level'], len(city['stars']), city['power'] > 0), (4, 3, True))
            self.assertEqual(look(action='visit', target=fort.pk)['visit']['level'], 4)

    def test_one_broken_account_does_not_stop_the_others(self):
        self.old_account()
        self.old_account('broken', estate={})
        with self.assertRaisesRegex(CommandError, '옮기지 못한 계정'):
            call_command('samguk_convert', stdout=StringIO())
        self.assertEqual(sorted(row.state.get('v', 1) for row in SamgukCampaign.objects.all()), [1, 2])

    def test_todays_paid_activity_is_not_paid_again(self):
        from .models import SamgukActivity
        from . import samguk
        user, today = self.old_account(day=samguk.game_day().isoformat()), samguk.game_day()
        for source, ref in (('checkin', ''), ('column', '1'), ('column', '2')):
            SamgukActivity.objects.create(user=user, source=source, ref=ref, day=today)
        state = campaign.execute(user, {'op': 'sync'})['state']
        self.assertEqual(state['points'], OLD['points']+40)     # 출석과 첫 칼럼은 이미 받았으니 두 번째 칼럼만 들어와요
