"""Provisional Intelligence signal study from official RQ race-day guides.

RQ republishes each race-day form guide with that day's runs added. For a
race on day D, each runner block then lists its day-D start (finish, field
size, starting price; trailing F marks the favourite) and its earlier
starts. Fields are complete only for runners that took part (scratchings
have no day-D start).

Benchmark: starting price normalised within race. SP is a post-cutoff
price, so these are retrospective calibration checks, not decision-time
evidence. For each condition: wins vs market-expected wins, ratio with an
approximate 95% Poisson interval, split chronologically into two halves.

Run: python3 research/rq_signal_study.py ARCHIVE_DIR > report.json
(ARCHIVE_DIR holds rq/form/<date>/<CODE>.txt.gz; nothing is published.)
"""
import collections
import gzip
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rq_form  # noqa: E402

def races(root):
    """Yield complete settled races: list of runner dicts with SP and history."""
    for path in sorted(Path(root).glob('rq/form/*/*.txt.gz')):
        day = path.parent.name
        text = gzip.decompress(path.read_bytes()).decode('utf-8', 'replace')
        if not rq_form.is_race_meeting(text):
            continue
        parsed = rq_form.parse(text)
        for race in parsed.values():
            field = []
            for runner in race['runners'].values():
                today = [s for s in runner['starts'] if s['date'] == day and s['race'] == race['number']]
                if len(today) != 1:
                    continue
                start = today[0]
                price, fav = start['sp'], start['was_fav']
                if price is None or price <= 1:
                    continue
                prior = [s for s in runner['starts'] if s['date'] < day]
                field.append(dict(day=day, venue=path.name[:-7], race=race['number'], distance=race['distance_m'],
                                  class_text=race['class_text'], sp=price, fav=fav,
                                  won=start['finish'] == 1, finish=start['finish'], field_size=start['field'],
                                  prior=prior))
            if len(field) >= 4 and len(field) == field[0]['field_size'] and sum(r['won'] for r in field) == 1:
                book = sum(1 / r['sp'] for r in field)
                for r in field:
                    r['market_p'] = (1 / r['sp']) / book
                yield field


def conditions(race):
    fav = min(race, key=lambda r: r['sp'])
    n = len(race)
    for r in race:
        tags = []
        if r is fav and 2.5 <= r['sp'] <= 3.99:
            tags.append('moderate_favourite_itself')
        if r is not fav and 2.5 <= fav['sp'] <= 3.99:
            tags.append('non_favourite_vs_moderate_favourite')
        if n <= 8 and r['sp'] >= 10:
            tags.append('small_field_roughie')
        if r['sp'] >= 10 and re.search(r'\b(?:CL|CLASS\s*)[12]\b', r['class_text'].upper()):
            tags.append('class_1_2_roughie')
        if r['sp'] >= 10 and 1201 <= r['distance'] <= 1600:
            tags.append('distance_1201_1600_roughie')
        if r['prior']:
            last = r['prior'][-1]
            days = (date.fromisoformat(r['day']) - date.fromisoformat(last['date'])).days
            if 31 <= days <= 59:
                tags.append('returning_31_59_days')
            if last.get('was_fav') and last['finish'] != 1 and r['distance'] - last['distance_m'] >= 200:
                tags.append('beaten_last_start_favourite_stepping_up')
        yield r, tags


def study(root):
    cells = collections.defaultdict(lambda: [[0, 0.0, 0], [0, 0.0, 0]])  # half -> [wins, expected, n]
    all_races = list(races(root))
    if not all_races:
        return dict(races=0)
    days = sorted({race[0]['day'] for race in all_races})
    cut = days[len(days) // 2]
    for race in all_races:
        half = int(race[0]['day'] >= cut)
        for r, tags in conditions(race):
            for tag in tags + ['all_runners']:
                cell = cells[tag][half]
                cell[0] += r['won']; cell[1] += r['market_p']; cell[2] += 1
    out = {}
    for tag, halves in sorted(cells.items()):
        w = sum(h[0] for h in halves); e = sum(h[1] for h in halves); n = sum(h[2] for h in halves)
        ratio = w / e if e else None
        ci = [max(0, (w - 1.96 * math.sqrt(w)) / e), (w + 1.96 * math.sqrt(w)) / e] if e and w else None
        out[tag] = dict(runners=n, wins=w, expected=round(e, 2), ratio=round(ratio, 3) if ratio else None,
                        ci95=[round(x, 3) for x in ci] if ci else None,
                        first_half_ratio=round(halves[0][0] / halves[0][1], 3) if halves[0][1] else None,
                        second_half_ratio=round(halves[1][0] / halves[1][1], 3) if halves[1][1] else None)
    return dict(races=len(all_races), first_day=days[0], last_day=days[-1], split_day=cut,
                benchmark='normalised starting price (post-cutoff; retrospective only)', cells=out)


if __name__ == '__main__':
    print(json.dumps(study(sys.argv[1]), indent=1))
