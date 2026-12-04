"""Form-pattern "betting systems" study (selection patterns, not staking).

Source: official RQ race-day form guides (CC-BY, non-commercial), 12 months,
QLD. Uses only starts dated before race day for every pattern (the guide's
last five starts), except the price-band patterns, which use today's SP and
are marked retrospective.

For each pattern: runners, wins, strike rate, wins vs market-expected wins
(normalised SP), 95% interval, level-stakes $1 ROI at SP, and the ratio in
each chronological half. A pattern is only interesting if its ratio is above
1 in both halves and its interval clears 1.

Run: python3 research/form_patterns_study.py RQ_ARCHIVE_DIR > report.json
"""
import collections
import json
import math
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from beaten_fav_deep_dive import field_runs  # noqa: E402

SPELL_DAYS = 60


def prep_number(day, prior):
    """Run number in the current preparation (1 = first-up). The republished guide shows today's run plus
    four earlier starts, so 5 means 5th-up or later."""
    if not prior:
        return None
    dates = [date.fromisoformat(s['date']) for s in prior] + [day]
    n = 1
    for a, b in zip(reversed(dates[:-1]), reversed(dates[1:])):
        if (b - a).days >= SPELL_DAYS:
            return n
        n += 1
    return min(n, 5)


def fig(finish):
    return '0' if finish is None or finish >= 10 else str(finish)


def patterns(f, field):
    day = date.fromisoformat(f['day'])
    prior = f['prior']
    race, start = f['race'], f['start']
    tags = []
    maiden = 'MDN' in race['class_text'].upper() or 'MAIDEN' in race['class_text'].upper()
    up = prep_number(day, prior)
    if up:
        tags.append(f'prep:{up}-up' if up < 5 else 'prep:5th-up+')
        if up >= 5 and maiden:
            tags.append('prep:5th-up+ maiden ("due"; 6th-up not identifiable)')
        if up == 3:
            tags.append('prep:3-up maiden') if maiden else None
    if not prior:
        tags.append('debut')
        return tags
    last = prior[-1]
    prev = prior[-2] if len(prior) > 1 else None
    days = (day - date.fromisoformat(last['date'])).days
    if days <= 7:
        tags.append('backing up (<=7 days)')
    if last.get('finish') == 1:
        tags.append('last start winner')
    if last.get('finish') and last['finish'] >= 4 and prev and prev.get('finish') == 1:
        tags.append('bounce-back: 4th+ last, won before')
    if last.get('finish') and last['finish'] >= 6 and prev and prev.get('finish') == 1:
        tags.append('bounce-back: 6th+ last, won before')
    if last.get('finish') in (2, 3):
        tags.append('placed last start')
    if last.get('finish') and last['finish'] > 1 and last.get('margin') is not None:
        if last['margin'] < 1:
            tags.append('beaten <1L last start')
        elif last['margin'] < 2:
            tags.append('beaten 1-2L last start')
        elif last['margin'] >= 6:
            tags.append('beaten 6L+ last start')
    placed = [s for s in prior[-3:] if s.get('finish') and s['finish'] <= 3]
    if len(prior) >= 3 and len(placed) == 3:
        tags.append('placed in each of last 3')
    step = race['distance_m'] - last['distance_m']
    if step >= 200:
        tags.append('distance up 200m+')
    elif step <= -200:
        tags.append('distance down 200m+')
    if any(s.get('finish') == 1 and abs(s['distance_m'] - race['distance_m']) <= 100 for s in prior):
        tags.append('previous winner at this distance (+/-100m)')
    if any(s.get('finish') == 1 and s['venue'].replace(' ', '') == f['venue'] for s in prior):
        tags.append('previous winner at this track')
    if 1300 <= race['distance_m'] <= 1500 and sum(1 for s in prior if s.get('finish') == 1 and 1300 <= s['distance_m'] <= 1500) >= 2:
        tags.append('1400m specialist (2+ wins 1300-1500m)')
    if start.get('prize') and last.get('prize'):
        ratio = start['prize'] / last['prize']
        if ratio <= 0.75:
            tags.append('class drop (prize <=75% of last)')
        elif ratio >= 1.33:
            tags.append('class rise (prize >=133% of last)')
    if prev:
        tags.append(f'form figures {fig(prev.get("finish"))}{fig(last.get("finish"))}')
    # Retrospective price bands (today's SP is post-cutoff).
    ranked = sorted(field, key=lambda x: x['start']['sp'])
    rank = ranked.index(f) + 1
    sp = start['sp']
    if rank == 3 and 5 <= sp < 10:
        tags.append('[SP] third favourite $5-9.99')
    if rank == 1:
        tags.append('[SP] favourite')
    if sp >= 10:
        tags.append('[SP] $10+ (roughie)')
    return tags


def study(root):
    cells = collections.defaultdict(lambda: [[0, 0.0, 0, 0.0], [0, 0.0, 0, 0.0]])
    races = list(field_runs(root))
    days = sorted({r[0]['day'] for r in races})
    cut = days[len(days) // 2]
    for field in races:
        half = int(field[0]['day'] >= cut)
        for f in field:
            won = f['start']['finish'] == 1
            for tag in patterns(f, field) + ['all runners']:
                c = cells[tag][half]
                c[0] += won; c[1] += f['market_p']; c[2] += 1; c[3] += f['start']['sp'] if won else 0.0
    out = {}
    for tag, halves in cells.items():
        w = sum(h[0] for h in halves); e = sum(h[1] for h in halves); n = sum(h[2] for h in halves); r = sum(h[3] for h in halves)
        if n < 30:
            continue
        lo = max(0, (w - 1.96 * math.sqrt(w)) / e) if w else 0.0
        hi = (w + 1.96 * math.sqrt(w)) / e if w else (3.7 / e)
        h1 = halves[0][0] / halves[0][1] if halves[0][1] else None
        h2 = halves[1][0] / halves[1][1] if halves[1][1] else None
        out[tag] = dict(runners=n, wins=w, strike=round(w / n, 3), ratio=round(w / e, 3), ci95=[round(lo, 2), round(hi, 2)],
                        roi_sp=round((r - n) / n, 3), first_half=round(h1, 2) if h1 else h1, second_half=round(h2, 2) if h2 else h2,
                        consistent=bool(h1 and h2 and h1 > 1 and h2 > 1), clears_one=lo > 1)
    return dict(races=len(races), first_day=days[0], last_day=days[-1], split_day=cut,
                benchmark='normalised SP (post-cutoff; retrospective only)',
                patterns=dict(sorted(out.items(), key=lambda kv: -kv[1]['ratio'])))


if __name__ == '__main__':
    print(json.dumps(study(sys.argv[1]), indent=1))
