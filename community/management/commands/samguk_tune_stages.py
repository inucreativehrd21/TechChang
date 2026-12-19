import json
from random import Random
from django.core.management.base import BaseCommand, CommandError
from community.samguk_story import DIRECTORY, CHAPTERS, EPISODES, SCALES
from community.samguk_campaign_battle import OFFICERS, STAGES, fight, START
from community.samguk_simulation import auto, band, sample_players


def tune(rate, target, current):
    lo, hi = 5, 500
    initial = rate(current)
    best = (abs(initial-target), 0, current, initial)
    while lo <= hi:
        mid = (lo+hi)//2
        value = rate(mid)
        best = min(best, (abs(value-target), abs(mid-current), mid, value))
        if value > target:
            lo = mid+1
        else:
            hi = mid-1
    return best[2:]


def legacy_teams(count):
    rng = Random(1841215)
    keys = [k for k,g in OFFICERS.items() if not g.get('hidden')]
    return [rng.sample(keys,3) for _ in range(count)]


class Command(BaseCommand):
    help = 'Calibrate v8 only. Without --write the JSON is left intact.'

    def add_arguments(self, parser):
        parser.add_argument('--chapter', type=int, choices=range(1,21))
        parser.add_argument('--samples', type=int, default=128)
        parser.add_argument('--write', action='store_true')

    def handle(self, chapter, samples, write, **options):
        if samples < 1:
            raise CommandError('samples must be positive')
        teams = legacy_teams(samples)
        for i, players in sample_players(samples):
            n = i//10+1
            if chapter and chapter != n:
                continue
            ep = EPISODES[i]
            current = ep.get('scale8', SCALES[i])
            t = (STAGES[i][2]+2)%3
            if i < 20:
                target = sum(fight(i,s,t,engine=7)['win'] for s in teams)/samples

                def rate(scale):
                    return sum(fight(i,s,t,engine=8,scale=scale)['win'] for s in teams)/samples
            else:
                target = sum(band(i))/2

                def rate(scale):
                    return sum(auto(i,p,scale=scale)['win'] for p in players)/samples
            before = rate(current)
            scale, after = tune(rate, target, current)
            if i < 20:
                # Keep the legacy win-rate constraint even if the starting
                # trio needs reinforcements by the end of chapter two.
                while scale > 5:
                    a = fight(i,START,t,engine=8,scale=scale,advise=True)
                    if a['win'] or 'key' in a['review']:
                        break
                    if rate(scale-1)>target+.10:
                        break
                    scale -= 1
                after = rate(scale)
            self.stdout.write(f"{ep['id']:5} {current} -> {scale}  {before:.1%} -> {after:.1%}  target {target:.1%}")
            if write:
                ep['scale8'] = scale
                if i >= 20:
                    ep['scale'] = scale
                if i%10 == 9:
                    (DIRECTORY/f'ch{n:02}.json').write_text(
                        json.dumps(CHAPTERS[n-1], ensure_ascii=False, indent=2)+'\n', encoding='utf8')
