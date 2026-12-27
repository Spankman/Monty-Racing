"""Read-only, aggregate-only December tip monitoring; prereg 20261227."""
import hashlib
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

START, END = date(2026, 12, 17), date(2026, 12, 26)
def days(start, end):
    while start <= end:
        yield start.isoformat()
        start += timedelta(days=1)

def read(p):
    return json.loads(p.read_text())

def time(s):
    x = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    if x.tzinfo is None or x.utcoffset() is None:
        raise ValueError('missing timezone')
    return x

def norm(s):
    return re.sub(r'[^a-z0-9]', '', str(s or '').lower())

def key(venue, race):
    return norm(venue), int(race)

def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def collect_tips(root, rejected):
    seen = {}
    for d in days(START - timedelta(days=1), END):
        for p in sorted((root / 'feeds' / d).glob('*/tips.json')):
            try:
                doc = read(p)
                manifest = read(p.with_name('manifest.json'))
                if doc['schema'] != 'monty.tip-rows.v1' or manifest['schema'] != 'monty.tip-feeds-capture.v1':
                    raise ValueError('schema')
                fetched = max(time(i['fetched_at']) for i in manifest['items'] if i.get('http') == 200 and i.get('bytes', 0) > 0)
                captured = max(time(doc['captured_at']), time(manifest['captured_at']), fetched)
            except (ValueError, KeyError, TypeError, OSError):
                rejected['capture_missing_valid_manifest'] += 1
                continue
            for row in doc.get('rows', []):
                if row.get('date') not in set(days(START, END)):
                    continue
                try:
                    t = max(captured, time(row['captured_at']), time(row['published_at']))
                    src = str(row['source'])
                    horse = norm(row['horse'])
                    venue, race = key(row['meeting'], row['race'])
                    n = int(row['number'])
                    if not src or not venue or not horse or n < 1:
                        raise ValueError('identity')
                    k = (row['date'], venue, race, src, n, horse)
                    if k not in seen or t < seen[k]:
                        seen[k] = t
                except (ValueError, KeyError, TypeError):
                    rejected['tip_invalid_identity_or_time'] += 1
    return seen

def assessments(root, day, rejected):
    out = defaultdict(list)
    for p in sorted((root / 'runs' / day).glob('*/receipt.json')):
        try:
            rec = read(p)
            blob = p.with_name('forecast.json').read_bytes()
            if rec.get('date') != day or rec.get('run_id') != p.parent.name or hashlib.sha256(blob).hexdigest() != rec.get('forecast_sha256'):
                raise ValueError('receipt')
            doc = json.loads(blob)
            if doc.get('date') != day:
                raise ValueError('forecast date')
        except (ValueError, KeyError, TypeError, OSError):
            rejected['unverified_forecast'] += 1
            continue
        for race in doc.get('races', []):
            try:
                t, start = time(race['captured_at']), time(race['scheduled_start'])
                if t >= start or start.astimezone(__import__('datetime').timezone(timedelta(hours=10))).date().isoformat() != day:
                    continue
                if rec.get('publication_at') and time(rec['publication_at']) >= start:
                    continue
                model = race['models']['V6']
                rows = model['ranked_runners']
                field = {}
                for row in rows:
                    n, name, price = int(row['number']), norm(row['horse']), row['odds']
                    if n in field or not name or not finite(price) or price <= 1:
                        raise ValueError('field')
                    pure = row.get('probability_v6_pure')
                    field[n] = (name, float(price), pure)
                if len(field) < 2:
                    raise ValueError('small field')
                out[key(race['meeting'], race['race'])].append((t, field))
            except (ValueError, KeyError, TypeError):
                rejected['forecast_incomplete_field'] += 1
    return out

def final_fields(root, day, rejected):
    try:
        doc = read(root / 'results-history' / (day + '.json'))
        if doc.get('schema') != 'monty.results-history.v1' or doc.get('date') != day or doc.get('country') != 'AU' or doc.get('truncated'):
            raise ValueError('incomplete result day')
    except (ValueError, KeyError, TypeError, OSError):
        rejected['missing_or_incomplete_result_day'] += 1
        return {}
    out, conflict = {}, set()
    for race in doc.get('results', []):
        if race.get('country') != 'AU' or race.get('status') != 'final':
            continue
        try:
            k = key(race.get('venue_canonical') or race['venue'], race['race_number'])
            places = {}
            for p in race.get('placings', []):
                n, pos = int(p['number']), int(p['position'])
                if n in places or pos < 1:
                    raise ValueError('invalid placing')
                places[n] = (pos, norm(p.get('horse') or p.get('horse_name') or p.get('name')))
            nonfinish = {int(n) for n in race.get('non_finishers') or []}
            scratch = {int(n) for n in race.get('scratched') or []}
            winners = [n for n, (pos, _) in places.items() if pos == 1]
            if len(winners) != 1 or race.get('unresolved') or set(places) & nonfinish or (set(places) | nonfinish) & scratch:
                raise ValueError('unresolved or dead heat')
            val = (winners[0], places, nonfinish, scratch)
            if k in out and out[k] != val:
                conflict.add(k)
            out[k] = val
        except (ValueError, KeyError, TypeError):
            rejected['result_excluded'] += 1
    return {k: v for k, v in out.items() if k not in conflict}

def field_metrics(field, result, n):
    winner, places, nonfinish, scratch = result
    if set(field) != set(places) | nonfinish or set(field) & scratch:
        return None
    if any(name and field[num][0] != name for num, (_, name) in places.items()):
        return None
    inv = {j: 1 / v[1] for j, v in field.items()}
    market = {j: v / sum(inv.values()) for j, v in inv.items()}
    pure = {j: v[2] for j, v in field.items()}
    if not all(finite(v) and v >= 0 for v in pure.values()) or sum(pure.values()) <= 0:
        pure = None
    else:
        pure = {j: v / sum(pure.values()) for j, v in pure.items()}
    def arm(j):
        return (int(j == winner), market[j], field[j][1] if j == winner else 0.0)
    def losses(p):
        return (-math.log(max(1e-15, p[winner])), sum((v - int(j == winner)) ** 2 for j, v in p.items()))
    return (arm(n), arm(max(market, key=lambda j: (market[j], -j))),
            arm(max(pure, key=lambda j: (pure[j], -j))) if pure else None,
            losses(market), losses(pure) if pure else None)

def stats(rows):
    count = len(rows)
    wins, exp, ret = (sum(r[i] for r in rows) for i in range(3))
    return [wins / count, wins / exp, ret / count - 1]

def summary(items, arm):
    records = [(day, vals[arm]) for day, _, vals in items if vals[arm] is not None]
    if not records:
        return None
    group = defaultdict(list)
    for day, x in records:
        group[day].append(x)
    a = [x for _, x in records]
    point = stats(a)
    ci = None
    if len(group) >= 5:
        rng = random.Random(20261227)
        groups = list(group.values())
        b = [stats([r for g in rng.choices(groups, k=len(groups)) for r in g]) for _ in range(2000)]
        ci = [[round(sorted(v)[49], 5), round(sorted(v)[1949], 5)] for v in zip(*b)]
    return dict(n=len(a), days=len(group), wins=sum(v[0] for v in a), strike=round(point[0],5),
                ae=round(point[1],5), roi=round(point[2],5), ci95_strike_ae_roi=ci)

def report(items):
    # Comparator rows match the selection-level cohort; race counts expose repetitions.
    paired = [r for r in items if r[2][2] is not None]
    def score(subset, arm):
        if not subset:
            return None
        x = [r[2][arm] for r in subset]
        return dict(log_loss=round(sum(v[0] for v in x)/len(x),5), brier=round(sum(v[1] for v in x)/len(x),5))
    return dict(races=len({r[1] for r in items}), tips=summary(items,0), market=summary(items,1),
                v6_paired_tips=summary(paired,0), v6_paired_market=summary(paired,1),
                frozen_v6=summary(paired,2), market_scores=score(items,3),
                paired_market_scores=score(paired,3), frozen_v6_scores=score(paired,4),
                tipster_probability_scores=None)

def main(feeds, root):
    rejected = Counter()
    tips = collect_tips(feeds, rejected)
    sources = defaultdict(list)
    counts = Counter(k[3] for k in tips)
    for day in days(START, END):
        forecasts = assessments(root, day, rejected)
        results = final_fields(root, day, rejected)
        for k, t in sorted(tips.items()):
            d, venue, race, src, n, name = k
            if d != day:
                continue
            rk = (venue, race)
            possible = [(cutoff, field) for cutoff, field in forecasts.get(rk, [])
                        if t < cutoff and n in field and field[n][0] == name]
            if not possible:
                rejected['no_exact_preassessment_tip_match'] += 1
                continue
            cutoff = min(x[0] for x in possible)
            fs = [f for c, f in possible if c == cutoff]
            if any(f != fs[0] for f in fs):
                rejected['ambiguous_assessment'] += 1
                continue
            if rk not in results:
                rejected['no_final_result_identity'] += 1
                continue
            vals = field_metrics(fs[0], results[rk], n)
            if vals is None:
                rejected['incomplete_or_different_result_roster'] += 1
                continue
            sources[src].append((day, (day, venue, race), vals))
    print(json.dumps(dict(status='DESCRIPTIVE_ONLY_NO_ADMISSION', date_range=[str(START),str(END)],
                          source_tip_candidates=dict(counts), excluded=dict(rejected),
                          sources={s: report(items) for s, items in sorted(sources.items())},
                          source_candidates_not_settled=sorted(set(counts)-set(sources)),
                          historical_2020_23='NOT_VERIFIED', sealed_access=False), sort_keys=True))

def selftest():
    field = {1: ('a', 2.0, .6), 2: ('b', 3.0, .4)}
    result = (1, {1: (1,'a'), 2: (2,'b')}, set(), set())
    v = field_metrics(field, result, 1)
    assert v[0] == (1,.6000000000000001,2.0) or abs(v[0][1]-.6)<1e-8
    assert field_metrics(field, (1,{1:(1,'a')},set(),set()), 1) is None
    assert field_metrics(field, (1,{1:(1,'x'),2:(2,'b')},set(),set()), 1) is None
    assert field_metrics({1:('a',2,None),2:('b',3,None)}, result, 1)[2] is None
    assert summary([('2026-12-17', ('x',1),v)],0)['roi'] == 1.0
    try:
        time('2026-12-17')
    except ValueError:
        pass
    else:
        raise AssertionError('naive time accepted')
    print('synthetic checks passed')

if __name__ == '__main__':
    if sys.argv[1:] == ['--selftest']:
        selftest()
    else:
        main(Path(sys.argv[1]), Path(sys.argv[2]))
