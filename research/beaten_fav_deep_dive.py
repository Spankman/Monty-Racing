"""Beaten-favourite-stepping-up deep dive (PI-2026-12-04.1 research).

Source: official RQ race-day form guides (CC-BY, non-commercial), which list
each runner's last five starts with opening/mid/starting prices, margins,
class and distance, plus the runner's current gear, sex and trainer.

Base signal (as in rq_form.beaten_fav_step_up): last start was as favourite,
did not win, and today's race is at least 200 m longer.

For each interaction slice, we report runners, wins, strike rate, wins vs
market-expected wins (normalised SP), level-stakes $1 ROI at SP, an approximate
95% interval on the ratio, and first-half/second-half ratios (chronological).

SP and today's price movement are post-cutoff values: these are retrospective
calibration checks, not decision-time evidence. "Today's market support"
needs a live price comparison before it can be used.

Run: python3 research/beaten_fav_deep_dive.py RQ_ARCHIVE_DIR > report.json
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

LEN = re.compile(r'(\d+(?:\.\d+)?) LEN')
MONEY = re.compile(r'\$(\d[\d,]*(?:\.\d+)?)(F?)')
SEX = re.compile(r'^\(\d+\) \(([A-Z/ ]+?) ([A-Z])\)')
RIDE = re.compile(r'\(Race\s*\d+\)\s+(?:\d+(?:\.\d+)?\s+)?(.+?)\s+\((\d+)\)\s+(\d+(?:\.\d+)?)')
GEAR = re.compile(r'^\d{2}\. .+?\(([A-Z0-9 ,/]+)\)\s{2,}\(')


def extended(text):
    """rq_form.parse plus, per start: opening price and beaten margin; per runner: sex, gear, trainer."""
    races = rq_form.parse(text)
    lines = text.splitlines()
    race = runner = None
    pending = None  # start dict waiting for its margin line
    order = {}
    for number, r in races.items():
        for rn in r['runners'].values():
            order[(number, rn['number'])] = iter(rn['starts'])
    current_race = None
    for i, line in enumerate(lines):
        header = rq_form.RACE.match(line)
        if not header and i + 1 < len(lines) and rq_form.RACE_TAIL.match(lines[i + 1].strip()) \
                and not rq_form.RUNNER.match(lines[i + 1]):
            header = rq_form.RACE_START.match(line)
        if header and int(header.group(1)) in races and not rq_form.START.match(line):
            current_race = int(header.group(1)); runner = None; continue
        head = rq_form.RUNNER.match(line)
        if head and current_race is not None:
            runner = races[current_race]['runners'].get(str(int(head.group(1))))
            if runner is not None:
                gear = GEAR.match(line)
                runner['gear'] = gear.group(1) if gear else ''
                nxt = lines[i + 1] if i + 1 < len(lines) else ''
                sex = SEX.match(nxt.strip())
                runner['sex'] = sex.group(2) if sex else None
                trainer = re.search(r'\)\)\s+(.+?)\s+\(([^()]+)\)\s+\(\d+-', nxt) or re.search(r'\)\s+([A-Z][^()]+?)\s+\(([^()]+)\)\s+\(\d+-', nxt)
                runner['trainer'] = trainer.group(1).strip() if trainer else None
            pending = None
            continue
        if runner is None:
            continue
        start = rq_form.START.match(line)
        if start and not line.lstrip().startswith('Trial'):
            it = order.get((current_race, runner['number']))
            s = next(it, None) if it else None
            if s is not None:
                money = MONEY.findall(line)
                prices = [float(m[0].replace(',', '')) for m in money]
                s['open_price'] = prices[-3] if len(prices) >= 5 else None
                s['prize'] = prices[0] if prices and prices[0] >= 1000 else None
                ride = RIDE.search(line)
                if ride:
                    s['jockey'], s['barrier'], s['weight'] = ride.group(1).strip(), int(ride.group(2)), float(ride.group(3))
                pending = s
            continue
        if pending is not None and 'LEN' in line:
            lens = [float(x) for x in LEN.findall(line)]
            f = pending.get('finish')
            if f == 1:
                pending['margin'] = 0.0
            elif f == 3 and len(lens) >= 2:
                pending['margin'] = lens[0] + lens[1]
            elif lens:
                pending['margin'] = lens[0]
            pending = None
    return races


def field_runs(root):
    for path in sorted(Path(root).glob('rq/form/*/*.txt.gz')):
        day = path.parent.name
        text = gzip.decompress(path.read_bytes()).decode('utf-8', 'replace')
        if not rq_form.is_race_meeting(text):
            continue
        try:
            parsed = extended(text)
        except Exception:  # noqa: BLE001 - research tolerance; one bad guide must not stop the study
            continue
        for race in parsed.values():
            field = []
            for runner in race['runners'].values():
                today = [s for s in runner['starts'] if s['date'] == day and s['race'] == race['number']]
                if len(today) != 1 or not today[0]['sp'] or today[0]['sp'] <= 1:
                    continue
                prior = sorted((s for s in runner['starts'] if s['date'] < day), key=lambda s: s['date'])
                field.append(dict(day=day, venue=path.name[:-7].replace('_', ''), race=race, runner=runner, start=today[0], prior=prior))
            if len(field) >= 4 and len(field) == field[0]['start']['field'] and sum(f['start']['finish'] == 1 for f in field) == 1:
                book = sum(1 / f['start']['sp'] for f in field)
                for f in field:
                    f['market_p'] = (1 / f['start']['sp']) / book
                yield field


def band(x, edges, labels):
    for edge, label in zip(edges, labels):
        if x is not None and x < edge:
            return label
    return labels[-1] if x is not None else 'unknown'


def slices(f):
    """Interaction tags for a runner that has the base signal."""
    day = date.fromisoformat(f['day'])
    last, prev = f['prior'][-1], (f['prior'][-2] if len(f['prior']) > 1 else None)
    step = f['race']['distance_m'] - last['distance_m']
    days = (day - date.fromisoformat(last['date'])).days
    cls_now, cls_last = rq_form.numeric_class(f['race']['class_text']), rq_form.numeric_class(last['class_text'])
    tags = {
        'prev_sp': band(last['sp'], [2.0, 3.0], ['<$2', '$2-2.99', '$3+']),
        'prev_finish': {2: '2nd', 3: '3rd'}.get(last['finish'], '4th+' if last['finish'] else 'unknown'),
        'prev_margin': band(last.get('margin'), [1.0, 3.0], ['<1L', '1-3L', '3L+']),
        'step_up': band(step, [400, 600], ['200-399m', '400-599m', '600m+']),
        'today_distance': band(f['race']['distance_m'], [1400, 1800], ['<1400', '1400-1799', '1800+']),
        'class_change': ('unknown' if math.isnan(cls_now) or math.isnan(cls_last) else
                         'up' if cls_now > cls_last else 'down' if cls_now < cls_last else 'same'),
        'days_since': band(days, [15, 29, 60], ['<=14d', '15-28d', '29-59d', '60d+']),
        'blinkers_now': 'yes' if 'BL' in (f['runner'].get('gear') or '') else 'no',
        'sex': {'G': 'gelding', 'M': 'mare', 'F': 'filly', 'C': 'colt', 'H': 'horse'}.get(f['runner'].get('sex'), 'unknown'),
        'today_sp': band(f['start']['sp'], [3.0, 6.0, 10.0], ['<$3', '$3-5.99', '$6-9.99', '$10+']),
        'today_market_move': ('unknown' if not f['start'].get('open_price') else
                              'firmed' if f['start']['sp'] < f['start']['open_price'] else
                              'drifted' if f['start']['sp'] > f['start']['open_price'] else 'steady'),
        'prev_also_won_before': ('yes' if prev and prev.get('finish') == 1 else 'no' if prev else 'unknown'),
    }
    return tags


def study(root):
    cells = collections.defaultdict(lambda: [[0, 0.0, 0, 0.0], [0, 0.0, 0, 0.0]])  # half -> wins, exp, n, return
    races = list(field_runs(root))
    days = sorted({r[0]['day'] for r in races})
    cut = days[len(days) // 2]
    trainers = collections.Counter()
    for race in races:
        half = int(race[0]['day'] >= cut)
        for f in race:
            won = f['start']['finish'] == 1
            ret = f['start']['sp'] if won else 0.0
            keys = ['all_runners']
            if f['prior'] and f['prior'][-1].get('sp') is not None:
                last = f['prior'][-1]
                if last.get('was_fav') and last.get('finish') != 1 and f['race']['distance_m'] - last['distance_m'] >= 200:
                    keys.append('signal')
                    keys += [f'{k}={v}' for k, v in slices(f).items()]
                    trainers[f['runner'].get('trainer')] += 1
                elif last.get('was_fav') and last.get('finish') != 1:
                    keys.append('beaten_fav_same_or_shorter')
            for key in keys:
                c = cells[key][half]
                c[0] += won; c[1] += f['market_p']; c[2] += 1; c[3] += ret
    out = {}
    for key, halves in sorted(cells.items()):
        w = sum(h[0] for h in halves); e = sum(h[1] for h in halves); n = sum(h[2] for h in halves); r = sum(h[3] for h in halves)
        out[key] = dict(runners=n, wins=w, strike=round(w / n, 3) if n else None, expected=round(e, 2),
                        ratio=round(w / e, 3) if e else None,
                        ci95=[round(max(0, (w - 1.96 * math.sqrt(w)) / e), 2), round((w + 1.96 * math.sqrt(w)) / e, 2)] if e and w else None,
                        roi_sp=round((r - n) / n, 3) if n else None,
                        first_half=round(halves[0][0] / halves[0][1], 2) if halves[0][1] else None,
                        second_half=round(halves[1][0] / halves[1][1], 2) if halves[1][1] else None)
    repeat = sum(1 for t, c in trainers.items() if t and c >= 5)
    return dict(races=len(races), first_day=days[0], last_day=days[-1], split_day=cut,
                benchmark='normalised SP (post-cutoff; retrospective only)',
                trainers_with_5plus_signal_runners=repeat, cells=out)


if __name__ == '__main__':
    print(json.dumps(study(sys.argv[1]), indent=1))
