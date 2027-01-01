"""Human Astra Stage 2: weighting-level sweep over 18 lagged form factors, with tipping replay.

Pre-registration: research/PREREG_HUMAN_ASTRA_SWEEP_20261230.md. Aggregates only.
"""
from collections import Counter, defaultdict, deque
import csv
from datetime import date
import gzip
from itertools import combinations, product
import json
import math
import os
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import minimize

from research.human_astra_mar_20261230 import (ARCHIVE, MAX_PRIOR, SHRINK, WINDOW_DAYS, YEARS, category, identity,
                                               number, norm, winner)

PREREG = 'research/PREREG_HUMAN_ASTRA_SWEEP_20261230.md'
NAMES = ('mar_won', 'mar_rank', 'mar_trend', 'raw_level', 'last3_wins', 'log_days', 'first_up', 'second_up',
         'third_up', 'dist_down', 'dist_up', 'class_drop', 'class_rise', 'barrier_rel', 'weight_rel', 'claim',
         'jockey_ae', 'trainer_ae',
         # Owner 2 Jan 2027: what every form guide shows. Added at the end, so the 30 Dec factors and Candidate A are unchanged.
         'weight_up', 'weight_down', 'class_step_up', 'class_step_down', 'track_form', 'dist_form', 'wet_form', 'dry_to_wet')
LEVELS = np.array([-2, -1, -.5, 0, .5, 1, 2]) * .05
NONZERO = LEVELS[LEVELS != 0]
RANDOM_MIXES = 20000
SEED = 20261230
REPS = 2000
JT_PRIOR = 20.0
KEEP = ('date', 'country', 'meeting', 'race', 'number', 'horse', 'horse_ref', 'field_size', 'scheduled_off_back',
        'finish_position', 'outcome_status', 'race_class', 'distance_m', 'class_change', 'prep_stage',
        'distance_change_m', 'scratched', 'barrier', 'weight_kg', 'claim_kg', 'jockey', 'trainer', 'days_since_last',
        'track_condition', 'weight_change_kg', 'class_level_change')
# Owner 30 Dec: edges may live in racing conditions, not luck. Metro = principal city tracks (explicit list);
# everything else is 'provincial/country' (the ledger cannot split provincial from country, so it is not guessed).
METRO = ('flemington', 'caulfield', 'mooneevalley', 'thevalley', 'sandown', 'randwick', 'rosehill', 'canterbury',
         'warwickfarm', 'eaglefarm', 'doomben', 'morphettville', 'ascot', 'belmont', 'elwick', 'hobart', 'launceston')
SEASONS = {12: 'summer', 1: 'summer', 2: 'summer', 3: 'autumn', 4: 'autumn', 5: 'autumn',
           6: 'winter', 7: 'winter', 8: 'winter', 9: 'spring', 10: 'spring', 11: 'spring'}


def going(text):
    text = (text or '').lower()
    for word in ('heavy', 'soft', 'good', 'firm', 'synthetic'):
        if word in text:
            return 'wet' if word in ('heavy', 'soft') else word
    return None


def read(root):
    root = Path(root)
    races = defaultdict(list)
    for year in YEARS:
        path = root / f'{year}.csv.gz'
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError('untrusted_archive_path')
        with gzip.open(path, 'rt', encoding='utf-8', newline='') as stream:
            for row in csv.DictReader(stream):
                if date.fromisoformat(row['date']).year != year:
                    raise ValueError('row_outside_admitted_partition')
                if row.get('country') != 'AU' or row.get('scratched') == 'true':
                    continue
                races[(row['date'], row['meeting'], row['race'])].append({k: row.get(k) for k in KEEP})
    return races


def horse_features(past):
    if not past:
        return [0.] * 5
    n = len(past)
    exact = [h['rank_res'] for h in past if h['rank_res'] is not None]
    k = len(exact)
    trend = (np.mean(exact[-2:]) - np.mean(exact[:-2])) * k / (k + SHRINK) if k >= 4 else 0.
    fin = [h for h in past if h['finish'] is not None and h['n'] > 1]
    raw = ((sum(1 - (h['finish'] - 1) / (h['n'] - 1) for h in fin) - .5 * len(fin)) / (len(fin) + SHRINK)) if fin else 0.
    last3 = sum(h['won'] for h in past[-3:]) / 3
    return [sum(h['won_res'] for h in past) / (n + SHRINK), sum(exact) / (k + SHRINK), trend, raw, last3]


def runner_features(row, n, past, jock, train):
    def flag(value):
        return float(value)
    days = number(row.get('days_since_last'))
    barrier = number(row.get('barrier'))
    dist = number(row.get('distance_change_m'))
    cls = number(row.get('class_change'))
    stage = row.get('prep_stage')
    j, t = jock.get(norm(row.get('jockey'))), train.get(norm(row.get('trainer')))
    return horse_features(past) + [
        math.log(max(days, 1)) if days is not None else np.nan,
        flag(stage == '1'), flag(stage == '2'), flag(stage == '3'),
        flag(dist is not None and dist <= -200), flag(dist is not None and dist >= 200),
        flag(cls is not None and cls < 0), flag(cls is not None and cls > 0),
        (barrier - 1) / (n - 1) if barrier is not None and barrier >= 1 and n > 1 else np.nan,
        number(row.get('weight_kg')) if number(row.get('weight_kg')) else np.nan,
        number(row.get('claim_kg')) or 0.,
        ((j[0] - j[1]) / (j[2] + JT_PRIOR)) if j else 0.,
        ((t[0] - t[1]) / (t[2] + JT_PRIOR)) if t else 0.,
    ] + form_guide(row, past)


def form_guide(row, past):
    """Up or down in weight (kg) and class (10 benchmark points) since the last start, and the horse's own earlier record against the
    market at this track, within 100 m of this trip, and on wet ground. Unknown changes stay missing; no record is neutral."""
    def split(value, unit=1.):
        return (np.nan, np.nan) if value is None else (max(value, 0) / unit, max(-value, 0) / unit)

    def record(runs):
        runs = list(runs)
        return sum(h['won_res'] for h in runs) / (len(runs) + SHRINK) if runs else 0.
    venue, trip, wet = norm(row.get('meeting')), number(row.get('distance_m')), going(row.get('track_condition')) == 'wet'
    return [*split(number(row.get('weight_change_kg'))), *split(number(row.get('class_level_change')), 10.),
            record(h for h in past if venue and h.get('venue') == venue),
            record(h for h in past if trip and h.get('trip') and abs(h['trip'] - trip) <= 100),
            record(h for h in past if wet and h.get('going') == 'wet'),
            float(wet and bool(past) and past[-1].get('going') in ('good', 'firm'))]


def prepare(races):
    by_day = defaultdict(list)
    for key, rows in races.items():
        n = len(rows)
        back = [number(r.get('scheduled_off_back')) for r in rows]
        if not (n >= 2 and all(number(r.get('field_size')) == n for r in rows)
                and len({r.get('number') for r in rows}) == n and all(b is not None and b > 1 for b in back)):
            continue
        raw = np.array([1 / b for b in back])
        q = raw / raw.sum()
        order = np.argsort(-q, kind='stable')
        rank = np.empty(n, dtype=int)
        rank[order] = np.arange(1, n + 1)
        y = [winner(r) for r in rows]
        by_day[key[0]].append(dict(key=key, rows=rows, back=np.array(back), q=q, rank=rank, y=y,
                                   target=None not in y and sum(y) == 1))
    history = defaultdict(deque)
    jock, train = {}, {}
    for day in sorted(by_day):
        today = date.fromisoformat(day)
        for race in by_day[day]:
            n = len(race['rows'])
            feats = []
            for row in race['rows']:
                past = [h for h in history[identity(row)] if (today - h['day']).days <= WINDOW_DAYS][-MAX_PRIOR:]
                feats.append(runner_features(row, n, past, jock, train))
            X = np.array(feats, dtype=float)
            w = X[:, NAMES.index('weight_rel')]
            if np.isfinite(w).sum() >= 2:
                X[:, NAMES.index('weight_rel')] = w - np.nanmean(w)
            race['X'] = X
        for race in by_day[day]:
            n = len(race['rows'])
            for i, row in enumerate(race['rows']):
                won, finish = race['y'][i], number(row.get('finish_position'))
                exact = finish is not None and finish > 0
                if won is None and not exact:
                    continue
                won = int(finish == 1) if exact else won
                hist = history[identity(row)]
                hist.append(dict(day=today, won_res=won - race['q'][i], won=won, mrank=int(race['rank'][i]),
                                 rank_res=((race['rank'][i] - finish) / (n - 1)) if exact else None,
                                 finish=finish if exact else None, n=n, venue=norm(row.get('meeting')),
                                 trip=number(row.get('distance_m')), going=going(row.get('track_condition'))))
                if len(hist) > 40:
                    hist.popleft()
                for table, name in ((jock, row.get('jockey')), (train, row.get('trainer'))):
                    key = norm(name)
                    if key:
                        w_, e_, r_ = table.get(key, (0., 0., 0.))
                        table[key] = (w_ + won, e_ + race['q'][i], r_ + 1)
    return by_day


def stack(by_day, years, cell=None):
    races = [r for d in sorted(by_day) if int(d[:4]) in years for r in by_day[d] if r['target']
             and (cell is None or cell(r))]
    if not races:
        return None
    size = [len(r['rows']) for r in races]
    starts = np.r_[0, np.cumsum(size)[:-1]]
    _, day_id = np.unique([r['key'][0] for r in races], return_inverse=True)
    return dict(starts=starts, game=np.repeat(np.arange(len(races)), size), race_day=day_id,
                n_days=int(day_id.max() + 1), logq=np.log(np.concatenate([r['q'] for r in races])),
                y=np.concatenate([r['y'] for r in races]).astype(float), X=np.vstack([r['X'] for r in races]),
                back=np.concatenate([r['back'] for r in races]), n_races=len(races))


def standardise(data, mean, sd):
    Z = (data['X'] - mean) / sd
    Z[~np.isfinite(Z)] = 0.
    data['Z'] = Z


def softmax(score, d):
    e = np.exp(score - np.maximum.reduceat(score, d['starts'])[d['game']])
    return e / np.add.reduceat(e, d['starts'])[d['game']]


def fit_scale(d):
    res = minimize(lambda b: -np.sum(np.log(softmax(b[0] * d['logq'], d)[d['y'] == 1])), [1.], bounds=[(.2, 3)])
    return float(res.x[0])


def race_loss(d, p):
    return -np.log(p[d['y'] == 1])


def tips(d, p):
    """Replay the three tipping rules; $1 at the archive proxy price."""
    q = np.exp(d['logq'])
    ratio = p / q
    out = {}
    top = p == np.maximum.reduceat(p, d['starts'])[d['game']]
    sweet_ok = (d['back'] >= 4) & (d['back'] < 10) & (ratio >= 1.10)
    sweet_p = np.where(sweet_ok, p, -1)
    sweet = sweet_ok & (sweet_p == np.maximum.reduceat(sweet_p, d['starts'])[d['game']])
    rough = (d['back'] >= 10) & (d['back'] <= 25) & (p >= .07) & (ratio >= 1.10)
    for name, m in (('top', top), ('sweet', sweet), ('roughie', rough)):
        bets = int(m.sum())
        wins = m & (d['y'] == 1)
        gross = float(d['back'][wins].sum() - bets)
        net = float(((d['back'][wins] - 1) * .95 + 1).sum() - bets)
        out[name] = dict(bets=bets, wins=int(wins.sum()), roi=round(100 * gross / bets, 2) if bets else None,
                         roi_net=round(100 * net / bets, 2) if bets else None)
    return out


class Evaluator:
    def __init__(self, d, scale):
        self.d, self.base = d, scale * d['logq']
        self.base_loss = race_loss(d, softmax(self.base, d))

    def delta(self, w):
        p = softmax(self.base + self.d['Z'] @ w, self.d)
        return float((race_loss(self.d, p) - self.base_loss).mean()), p

    def boot(self, w):
        p = softmax(self.base + self.d['Z'] @ w, self.d)
        delta = race_loss(self.d, p) - self.base_loss
        sums = np.bincount(self.d['race_day'], weights=delta, minlength=self.d['n_days'])
        counts = np.bincount(self.d['race_day'], minlength=self.d['n_days'])
        draws = np.random.default_rng(SEED).multinomial(self.d['n_days'], np.full(self.d['n_days'], 1 / self.d['n_days']),
                                                        size=REPS)
        means = (draws @ sums) / (draws @ counts)
        return [round(float(delta.mean()), 6), round(float(np.quantile(means, .025)), 6),
                round(float(np.quantile(means, .975)), 6)]


def fit_l2(d, scale, penalty):
    base = scale * d['logq']

    def loss(w):
        p = softmax(base + d['Z'] @ w, d)
        grad = (p - d['y']) @ d['Z'] + penalty * w
        return -np.sum(np.log(p[d['y'] == 1])) + .5 * penalty * w @ w, grad

    res = minimize(loss, np.zeros(len(NAMES)), jac=True, method='L-BFGS-B', options={'maxiter': 400})
    return res.x


def is_metro(race):
    venue = norm(race['key'][1])
    return any(venue.startswith(m) for m in METRO)


def mixes(single_scores, pairs_only=False):
    k = len(NAMES)
    out = []
    for i, v in product(range(k), NONZERO):
        w = np.zeros(k)
        w[i] = v
        out.append(('single', w))
    for (i, j) in combinations(range(k), 2):
        for a, b in product(NONZERO, NONZERO):
            w = np.zeros(k)
            w[i], w[j] = a, b
            out.append(('pair', w))
    if pairs_only:
        return out
    best8 = [i for i, _ in sorted(single_scores.items(), key=lambda kv: kv[1])[:8]]
    for trio in combinations(best8, 3):
        for levels in product(NONZERO, repeat=3):
            w = np.zeros(k)
            w[list(trio)] = levels
            out.append(('triple', w))
    rng = np.random.default_rng(SEED)
    for _ in range(RANDOM_MIXES):
        on = rng.random(k) < .5
        w = np.where(on, rng.choice(NONZERO, k), 0.)
        out.append(('random', w))
    return out


def describe(w):
    return {NAMES[i]: round(float(v), 4) for i, v in enumerate(w) if v}


def run(root):
    by_day = prepare(read(root))
    years = {y: stack(by_day, {y}) for y in (2021, 2022, 2023)}
    mean = np.nanmean(years[2021]['X'], axis=0)
    sd = np.nanstd(years[2021]['X'], axis=0)
    sd[~np.isfinite(sd) | (sd == 0)] = 1.
    for d in years.values():
        standardise(d, mean, sd)
    scale = fit_scale(years[2021])
    ev = {y: Evaluator(d, scale) for y, d in years.items()}
    report = dict(prereg=PREREG, archive=ARCHIVE, races={y: d['n_races'] for y, d in years.items()},
                  market_scale=round(scale, 4), factors=list(NAMES),
                  coverage_2021={NAMES[i]: round(float(np.isfinite(years[2021]['X'][:, i]).mean()
                                                       * (np.abs(np.nan_to_num(years[2021]['X'][:, i])) > 0).mean()), 4)
                                 for i in range(len(NAMES))})
    report['going_coverage'] = dict(Counter(going(r['rows'][0].get('track_condition')) or 'missing'
                                            for d in sorted(by_day) if d[:4] == '2021' for r in by_day[d] if r['target']))
    report['market_tips'] = {y: tips(d, softmax(scale * d['logq'], d)) for y, d in years.items()}
    singles = {}
    for i in range(len(NAMES)):
        best = min(ev[2021].delta(np.eye(len(NAMES))[i] * v)[0] for v in NONZERO)
        singles[i] = best
    candidates = mixes(singles)
    scored = []
    for kind, w in candidates:
        d21 = ev[2021].delta(w)[0]
        scored.append((d21, kind, w))
    scored.sort(key=lambda t: t[0])
    top = scored[:50]
    confirm = []
    for d21, kind, w in top:
        d22, p22 = ev[2022].delta(w)
        confirm.append(dict(kind=kind, weights=describe(w), d2021=round(d21, 6), d2022=round(d22, 6)))
    report['tried'] = Counter(k for k, _ in candidates)
    report['luck_check_top50_improve_2022'] = sum(c['d2022'] < 0 for c in confirm)
    report['top50'] = confirm[:20]
    a = top[0][2]
    report['candidate_A'] = dict(weights=describe(a), d2021=round(top[0][0], 6), boot2022=ev[2022].boot(a),
                                 d2023=round(ev[2023].delta(a)[0], 6),
                                 tips={y: tips(years[y], ev[y].delta(a)[1]) for y in (2021, 2022, 2023)})
    report['candidate_A_go'] = report['candidate_A']['boot2022'][2] < 0 and report['candidate_A']['d2023'] < 0
    robust = min(((max(d21, ev[2022].delta(w)[0]), kind, w) for d21, kind, w in scored[:2000]), key=lambda t: t[0])
    report['candidate_B'] = dict(weights=describe(robust[2]), worse_of_2021_2022=round(robust[0], 6),
                                 boot2023=ev[2023].boot(robust[2]),
                                 tips={y: tips(years[y], ev[y].delta(robust[2])[1]) for y in (2021, 2022, 2023)})
    fitted = {}
    for penalty in (1., 10., 100.):
        w = fit_l2(years[2021], scale, penalty)
        fitted[str(penalty)] = dict(weights={NAMES[i]: round(float(v), 4) for i, v in enumerate(w)},
                                    boot2022=ev[2022].boot(w), d2023=round(ev[2023].delta(w)[0], 6),
                                    tips2022=tips(years[2022], ev[2022].delta(w)[1]))
    report['fitted_l2'] = fitted
    report['categories'] = categories(by_day, mean, sd, scale)
    return report


def categories(by_day, mean, sd, scale):
    def cells():
        for value in ('maiden', 'benchmark', 'class_other', 'listed_group'):
            yield f'type:{value}', lambda r, v=value: category(r['rows'][0].get('race_class')) == v
        for name, lo, hi in (('4–7', 4, 7), ('8–11', 8, 11), ('12+', 12, 99)):
            yield f'field:{name}', lambda r, lo=lo, hi=hi: lo <= len(r['rows']) <= hi
        for name, lo, hi in (('≤1200', 0, 1200), ('1201–1600', 1201, 1600), ('1601–2000', 1601, 2000), ('2000+', 2001, 9999)):
            yield f'distance:{name}', lambda r, lo=lo, hi=hi: lo <= (number(r['rows'][0].get('distance_m')) or 0) <= hi
        # Owner 30 Dec: seasons, metro vs the rest, Saturday vs midweek (quality), track condition, and key crosses.
        for season in ('summer', 'autumn', 'winter', 'spring'):
            yield f'season:{season}', lambda r, s=season: SEASONS[int(r['key'][0][5:7])] == s
        yield 'venue:metro', lambda r: is_metro(r)
        yield 'venue:provincial_country', lambda r: not is_metro(r)
        yield 'day:saturday', lambda r: date.fromisoformat(r['key'][0]).weekday() == 5
        yield 'day:midweek', lambda r: date.fromisoformat(r['key'][0]).weekday() != 5
        for g in ('good', 'wet', 'firm', 'synthetic'):
            yield f'going:{g}', lambda r, g=g: going(r['rows'][0].get('track_condition')) == g
        yield 'cross:metro_saturday', lambda r: is_metro(r) and date.fromisoformat(r['key'][0]).weekday() == 5
        yield 'cross:country_midweek', lambda r: not is_metro(r) and date.fromisoformat(r['key'][0]).weekday() != 5
        yield 'cross:winter_country', lambda r: not is_metro(r) and SEASONS[int(r['key'][0][5:7])] == 'winter'
        yield 'cross:spring_metro', lambda r: is_metro(r) and SEASONS[int(r['key'][0][5:7])] == 'spring'
        yield 'cross:maiden_country', lambda r: not is_metro(r) and category(r['rows'][0].get('race_class')) == 'maiden'
        yield 'cross:benchmark_metro', lambda r: is_metro(r) and category(r['rows'][0].get('race_class')) == 'benchmark'
    out = {}
    for label, cell in cells():
        data = {y: stack(by_day, {y}, cell) for y in (2021, 2022, 2023)}
        if any(d is None or d['n_races'] < 1000 for y, d in data.items() if y != 2023):
            out[label] = dict(skipped='fewer than 1,000 races in 2021 or 2022')
            continue
        for d in data.values():
            if d is not None:
                standardise(d, mean, sd)
        ev = {y: Evaluator(d, scale) for y, d in data.items() if d is not None}
        # Singles and all pairs at every level inside the condition (owner: levels of combinations per condition).
        local = [w for kind, w in mixes({}, pairs_only=True)]
        ranked = sorted(((ev[2021].delta(w)[0], j) for j, w in enumerate(local)), key=lambda t: t[0])
        w_single = local[ranked[0][1]]
        best = (ranked[0][0], int(np.flatnonzero(w_single)[0]), float(w_single[np.flatnonzero(w_single)[0]]))
        top10 = ranked[:10]
        held = sum(ev[2022].delta(local[j])[0] < 0 for _, j in top10)
        w_fit = fit_l2(data[2021], scale, 10.)
        out[label] = dict(races={y: d['n_races'] for y, d in data.items() if d is not None},
                          best_single=dict(factor=NAMES[best[1]], weight=round(float(best[2]), 4), mix=describe(w_single),
                                           d2021=round(best[0], 6), boot2022=ev[2022].boot(w_single),
                                           d2023=round(ev[2023].delta(w_single)[0], 6) if 2023 in ev else None),
                          top10_hold_2022=held,
                          fitted_l2_10=dict(boot2022=ev[2022].boot(w_fit),
                                            top_weights=dict(sorted({NAMES[i]: round(float(v), 4)
                                                                     for i, v in enumerate(w_fit)}.items(),
                                                                    key=lambda kv: -abs(kv[1]))[:5]),
                                            tips2022=tips(data[2022], ev[2022].delta(w_fit)[1])))
        out[label]['go'] = out[label]['fitted_l2_10']['boot2022'][2] < 0 or out[label]['best_single']['boot2022'][2] < 0
    return out


def render(r):
    a, b = r['candidate_A'], r['candidate_B']
    fmt = lambda t: ' · '.join(f"{k} {v['bets']:,} bets {v['roi']}%" for k, v in t.items())  # noqa: E731
    lines = ['## Human Astra Stage 2 — weighting-level sweep', '',
             f"Prereg `{r['prereg']}` · ledger `{r['archive'][:10]}` · races {r['races']} · market scale {r['market_scale']} · "
             f"tried {dict(r['tried'])}", '',
             f"**Candidate A (best on 2021): {'GO' if r['candidate_A_go'] else 'NO_GO'}** — {a['weights']}",
             f"2021 ΔLL {a['d2021']:+.6f} → 2022 {a['boot2022'][0]:+.6f} (CI {a['boot2022'][1]:+.6f}, {a['boot2022'][2]:+.6f}) → "
             f"2023 {a['d2023']:+.6f}",
             f"Tips 2022: {fmt(a['tips'][2022])}", '',
             f"**Candidate B (robust 2021+2022):** {b['weights']} — worse-year ΔLL {b['worse_of_2021_2022']:+.6f}, "
             f"2023 {b['boot2023'][0]:+.6f} (CI {b['boot2023'][1]:+.6f}, {b['boot2023'][2]:+.6f}); tips 2023: {fmt(b['tips'][2023])}", '',
             f"**Going coverage 2021 (races):** {r['going_coverage']}", '',
             f"**Luck check:** {r['luck_check_top50_improve_2022']}/50 of 2021's best also improve in 2022.", '',
             '**Fitted L2 (fit 2021):** ' + '; '.join(
                 f"λ={k}: 2022 {v['boot2022'][0]:+.6f} ({v['boot2022'][1]:+.6f}, {v['boot2022'][2]:+.6f}), 2023 {v['d2023']:+.6f}"
                 for k, v in r['fitted_l2'].items()), '',
             '**Market-only tips (baseline):** ' + ' | '.join(f"{y}: {fmt(t)}" for y, t in r['market_tips'].items()), '',
             '**Race categories (best single / fitted, 2022 CI):**']
    for label, c in r['categories'].items():
        if 'skipped' in c:
            lines.append(f"- {label}: skipped ({c['skipped']})")
        else:
            s, f = c['best_single'], c['fitted_l2_10']
            lines.append(f"- {label} {'**GO**' if c['go'] else 'no'} (n={c['races']}): best mix {s['mix']} → 2022 {s['boot2022'][0]:+.6f} "
                         f"(…{s['boot2022'][2]:+.6f}), 2023 {s['d2023']}; top-10 held in 2022: {c['top10_hold_2022']}/10; "
                         f"fitted 2022 {f['boot2022'][0]:+.6f} (…{f['boot2022'][2]:+.6f}), top {f['top_weights']}")
    return '\n'.join(lines) + '\n'


def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Run only inside the authorised hosted workflow')
    report = run(sys.argv[1])
    text = render(report)
    Path(os.environ['MONTY_SUMMARY_FILE']).write_text(text)
    Path(os.environ['MONTY_REPORT_JSON']).write_text(json.dumps(report, sort_keys=True, default=str, indent=1))
    print(text)


if __name__ == '__main__':
    main()
