"""Human Astra modelling engine: build lagged features once, then sweep weighting levels in parallel shards and
racing-condition cells, and combine. Same pre-registered logic as research/human_astra_sweep_20261230.py.

Commands (hosted Actions only):
  build <ledger_dir> <out.npz>
  shard <features.npz> <i> <n> <out.json>
  cell <features.npz> <label> <out.json>
  combine <features.npz> <shard_dir> <cell_dir> <summary.md> <report.json>
Aggregates only leave the job. The feature file is encrypted by the workflow before caching.
"""
from collections import Counter
from datetime import date
import json
import os
from pathlib import Path
import sys

import numpy as np

from research.human_astra_mar_20261230 import ARCHIVE, category, number
from research import human_astra_sweep_20261230 as sw

PREREG = sw.PREREG
CELLS = (
    [f'type:{v}' for v in ('maiden', 'benchmark', 'class_other', 'listed_group')]
    + ['field:4–7', 'field:8–11', 'field:12+']
    + ['distance:≤1200', 'distance:1201–1600', 'distance:1601–2000', 'distance:2000+']
    + [f'season:{s}' for s in ('summer', 'autumn', 'winter', 'spring')]
    + ['venue:metro', 'venue:provincial_country', 'day:saturday', 'day:midweek']
    + [f'going:{g}' for g in ('good', 'wet', 'firm', 'synthetic')]
    + ['cross:metro_saturday', 'cross:country_midweek', 'cross:winter_country', 'cross:spring_metro',
       'cross:maiden_country', 'cross:benchmark_metro'])
TOP_KEEP = 2000


def build(root, out):
    by_day = sw.prepare(sw.read(root))
    arrays = {}
    for year in (2021, 2022, 2023):
        races = [r for d in sorted(by_day) if d[:4] == str(year) for r in by_day[d] if r['target']]
        size = np.array([len(r['rows']) for r in races])
        arrays[f'{year}_size'] = size
        arrays[f'{year}_X'] = np.vstack([r['X'] for r in races]).astype(np.float32)
        arrays[f'{year}_logq'] = np.log(np.concatenate([r['q'] for r in races]))
        arrays[f'{year}_y'] = np.concatenate([r['y'] for r in races]).astype(np.int8)
        arrays[f'{year}_back'] = np.concatenate([r['back'] for r in races]).astype(np.float32)
        arrays[f'{year}_day'] = np.array([r['key'][0] for r in races])
        arrays[f'{year}_metro'] = np.array([sw.is_metro(r) for r in races])
        arrays[f'{year}_going'] = np.array([sw.going(r['rows'][0].get('track_condition')) or 'missing' for r in races])
        arrays[f'{year}_cat'] = np.array([category(r['rows'][0].get('race_class')) for r in races])
        arrays[f'{year}_dist'] = np.array([number(r['rows'][0].get('distance_m')) or 0 for r in races], dtype=np.float32)
        arrays[f'{year}_venue'] = np.array([sw.norm(r['key'][1]) for r in races])
        arrays[f'{year}_class'] = np.array([(r['rows'][0].get('race_class') or '').strip() for r in races])
    np.savez_compressed(out, **arrays)


def dataset(f, year, mask=None):
    size = f[f'{year}_size']
    race_ok = np.ones(len(size), bool) if mask is None else mask
    game_all = np.repeat(np.arange(len(size)), size)
    rows = race_ok[game_all]
    size = size[race_ok]
    if not len(size):
        return None
    starts = np.r_[0, np.cumsum(size)[:-1]]
    days = f[f'{year}_day'][race_ok]
    _, day_id = np.unique(days, return_inverse=True)
    return dict(starts=starts, game=np.repeat(np.arange(len(size)), size), race_day=day_id,
                n_days=int(day_id.max() + 1), logq=f[f'{year}_logq'][rows], y=f[f'{year}_y'][rows].astype(float),
                X=f[f'{year}_X'][rows].astype(float), back=f[f'{year}_back'][rows].astype(float), n_races=len(size))


def meta(f, year):
    days = f[f'{year}_day']
    month = np.array([int(d[5:7]) for d in days])
    weekday = np.array([date.fromisoformat(d).weekday() for d in days])
    return dict(season=np.array([sw.SEASONS[m] for m in month]), saturday=weekday == 5, metro=f[f'{year}_metro'],
                going=f[f'{year}_going'], cat=f[f'{year}_cat'], field=f[f'{year}_size'], dist=f[f'{year}_dist'])


def cell_mask(label, m):
    kind, value = label.split(':', 1)
    if kind == 'type':
        return m['cat'] == value
    if kind == 'field':
        lo, hi = {'4–7': (4, 7), '8–11': (8, 11), '12+': (12, 99)}[value]
        return (m['field'] >= lo) & (m['field'] <= hi)
    if kind == 'distance':
        lo, hi = {'≤1200': (0, 1200), '1201–1600': (1201, 1600), '1601–2000': (1601, 2000), '2000+': (2001, 9999)}[value]
        return (m['dist'] >= lo) & (m['dist'] <= hi)
    if kind == 'season':
        return m['season'] == value
    if kind == 'venue':
        return m['metro'] if value == 'metro' else ~m['metro']
    if kind == 'day':
        return m['saturday'] if value == 'saturday' else ~m['saturday']
    if kind == 'going':
        return m['going'] == value
    return {
        'metro_saturday': m['metro'] & m['saturday'],
        'country_midweek': ~m['metro'] & ~m['saturday'],
        'winter_country': ~m['metro'] & (m['season'] == 'winter'),
        'spring_metro': m['metro'] & (m['season'] == 'spring'),
        'maiden_country': ~m['metro'] & (m['cat'] == 'maiden'),
        'benchmark_metro': m['metro'] & (m['cat'] == 'benchmark'),
    }[value]


def setup(path):
    f = dict(np.load(path, allow_pickle=False))
    years = {y: dataset(f, y) for y in (2021, 2022, 2023)}
    mean = np.nanmean(years[2021]['X'], axis=0)
    sd = np.nanstd(years[2021]['X'], axis=0)
    sd[~np.isfinite(sd) | (sd == 0)] = 1.
    for d in years.values():
        sw.standardise(d, mean, sd)
    scale = sw.fit_scale(years[2021])
    return f, years, mean, sd, scale


def all_mixes(ev21):
    singles = {i: min(ev21.delta(np.eye(len(sw.NAMES))[i] * v)[0] for v in sw.NONZERO) for i in range(len(sw.NAMES))}
    return sw.mixes(singles)


def shard(path, i, n, out):
    _, years, _, _, scale = setup(path)
    ev21 = sw.Evaluator(years[2021], scale)
    candidates = all_mixes(ev21)
    scored = sorted(((ev21.delta(w)[0], kind, w.tolist()) for j, (kind, w) in enumerate(candidates) if j % n == i),
                    key=lambda t: t[0])
    Path(out).write_text(json.dumps(dict(shard=i, of=n, tried=Counter(k for j, (k, _) in enumerate(candidates) if j % n == i),
                                         top=[dict(d2021=d, kind=k, w=w) for d, k, w in scored[:TOP_KEEP]])))


def cell(path, label, out):
    f, _, mean, sd, scale = setup(path)
    data = {}
    for y in (2021, 2022, 2023):
        d = dataset(f, y, cell_mask(label, meta(f, y)))
        if d is not None:
            sw.standardise(d, mean, sd)
        data[y] = d
    result = dict(label=label, races={y: (d['n_races'] if d else 0) for y, d in data.items()})
    if any(data[y] is None or data[y]['n_races'] < 1000 for y in (2021, 2022)):
        result['skipped'] = 'fewer than 1,000 races in 2021 or 2022'
    else:
        ev = {y: sw.Evaluator(d, scale) for y, d in data.items() if d is not None}
        local = [w for _, w in sw.mixes({}, pairs_only=True)]
        ranked = sorted(((ev[2021].delta(w)[0], j) for j, w in enumerate(local)), key=lambda t: t[0])
        best = local[ranked[0][1]]
        w_fit = sw.fit_l2(data[2021], scale, 10.)
        result.update(
            best_mix=sw.describe(best), d2021=round(ranked[0][0], 6), boot2022=ev[2022].boot(best),
            d2023=round(ev[2023].delta(best)[0], 6) if 2023 in ev else None,
            tips2022=sw.tips(data[2022], ev[2022].delta(best)[1]),
            top10_hold_2022=int(sum(ev[2022].delta(local[j])[0] < 0 for _, j in ranked[:10])),
            fitted=dict(boot2022=ev[2022].boot(w_fit), d2023=round(ev[2023].delta(w_fit)[0], 6) if 2023 in ev else None,
                        top_weights=dict(sorted({sw.NAMES[k]: round(float(v), 4) for k, v in enumerate(w_fit)}.items(),
                                                key=lambda kv: -abs(kv[1]))[:5]),
                        tips2022=sw.tips(data[2022], ev[2022].delta(w_fit)[1])))
        result['go'] = bool(result['boot2022'][2] < 0 or result['fitted']['boot2022'][2] < 0)
    Path(out).write_text(json.dumps(result))


def combine(path, shard_dir, cell_dir, summary, report_path):
    f, years, _, _, scale = setup(path)
    ev = {y: sw.Evaluator(d, scale) for y, d in years.items()}
    shards = [json.loads(p.read_text()) for p in sorted(Path(shard_dir).glob('*.json'))]
    tried = Counter()
    for s in shards:
        tried.update(s['tried'])
    top = sorted((t for s in shards for t in s['top']), key=lambda t: t['d2021'])
    if not top:
        raise SystemExit('no shard results')
    w = lambda t: np.array(t['w'])  # noqa: E731
    confirm = [dict(kind=t['kind'], weights=sw.describe(w(t)), d2021=round(t['d2021'], 6),
                    d2022=round(ev[2022].delta(w(t))[0], 6)) for t in top[:50]]
    a = w(top[0])
    report = dict(prereg=PREREG, archive=ARCHIVE, engine='parallel', races={y: d['n_races'] for y, d in years.items()},
                  market_scale=round(scale, 4), tried=tried, shards=len(shards),
                  going_coverage=dict(Counter(f['2021_going'].tolist())),
                  market_tips={y: sw.tips(d, sw.softmax(scale * d['logq'], d)) for y, d in years.items()},
                  luck_check_top50_improve_2022=sum(c['d2022'] < 0 for c in confirm), top50=confirm[:20])
    report['candidate_A'] = dict(weights=sw.describe(a), d2021=round(top[0]['d2021'], 6), boot2022=ev[2022].boot(a),
                                 d2023=round(ev[2023].delta(a)[0], 6),
                                 tips={y: sw.tips(years[y], ev[y].delta(a)[1]) for y in (2021, 2022, 2023)})
    report['candidate_A_go'] = bool(report['candidate_A']['boot2022'][2] < 0 and report['candidate_A']['d2023'] < 0)
    robust = min(((max(t['d2021'], ev[2022].delta(w(t))[0]), w(t)) for t in top[:TOP_KEEP]), key=lambda t: t[0])
    report['candidate_B'] = dict(weights=sw.describe(robust[1]), worse_of_2021_2022=round(robust[0], 6),
                                 boot2023=ev[2023].boot(robust[1]),
                                 tips={y: sw.tips(years[y], ev[y].delta(robust[1])[1]) for y in (2021, 2022, 2023)})
    fitted = {}
    for penalty in (1., 10., 100.):
        wf = sw.fit_l2(years[2021], scale, penalty)
        fitted[str(penalty)] = dict(weights={sw.NAMES[i]: round(float(v), 4) for i, v in enumerate(wf)},
                                    boot2022=ev[2022].boot(wf), d2023=round(ev[2023].delta(wf)[0], 6),
                                    tips2022=sw.tips(years[2022], ev[2022].delta(wf)[1]))
    report['fitted_l2'] = fitted
    cells = {}
    for p in sorted(Path(cell_dir).glob('*.json')):
        c = json.loads(p.read_text())
        cells[c['label']] = c
    report['categories'] = {label: cells.get(label, dict(skipped='cell job missing')) for label in CELLS}
    text = render(report)
    Path(summary).write_text(text)
    Path(report_path).write_text(json.dumps(report, sort_keys=True, default=str, indent=1))
    print(text)


def render(r):
    a, b = r['candidate_A'], r['candidate_B']
    fmt = lambda t: ' · '.join(f"{k} {v['bets']:,} bets {v['roi']}%" for k, v in t.items())  # noqa: E731
    lines = ['## Human Astra Stage 2 — weighting-level sweep (parallel engine)', '',
             f"Prereg `{r['prereg']}` · ledger `{r['archive'][:10]}` · races {r['races']} · market scale {r['market_scale']} · "
             f"tried {dict(r['tried'])} in {r['shards']} shards", '',
             f"**Candidate A (best on 2021): {'GO' if r['candidate_A_go'] else 'NO_GO'}** — {a['weights']}",
             f"2021 ΔLL {a['d2021']:+.6f} → 2022 {a['boot2022'][0]:+.6f} (CI {a['boot2022'][1]:+.6f}, {a['boot2022'][2]:+.6f}) → "
             f"2023 {a['d2023']:+.6f}", f"Tips 2022: {fmt(a['tips'][2022])}", '',
             f"**Candidate B (robust 2021+2022):** {b['weights']} — worse-year ΔLL {b['worse_of_2021_2022']:+.6f}, "
             f"2023 {b['boot2023'][0]:+.6f} (CI {b['boot2023'][1]:+.6f}, {b['boot2023'][2]:+.6f}); tips 2023: {fmt(b['tips'][2023])}", '',
             f"**Going coverage 2021 (races):** {r['going_coverage']}", '',
             f"**Luck check:** {r['luck_check_top50_improve_2022']}/50 of 2021's best also improve in 2022.", '',
             '**Fitted L2 (fit 2021):** ' + '; '.join(
                 f"λ={k}: 2022 {v['boot2022'][0]:+.6f} ({v['boot2022'][1]:+.6f}, {v['boot2022'][2]:+.6f}), 2023 {v['d2023']:+.6f}"
                 for k, v in r['fitted_l2'].items()), '',
             '**Market-only tips (baseline):** ' + ' | '.join(f"{y}: {fmt(t)}" for y, t in r['market_tips'].items()), '',
             '**Racing conditions (best mix on 2021 → 2022 CI upper, 2023; fitted L2):**']
    for label, c in r['categories'].items():
        if 'skipped' in c:
            lines.append(f"- {label}: skipped ({c['skipped']}; races {c.get('races')})")
        else:
            lines.append(f"- {label} {'**GO**' if c['go'] else 'no'} (n={c['races']}): {c['best_mix']} → 2022 "
                         f"{c['boot2022'][0]:+.6f} (…{c['boot2022'][2]:+.6f}), 2023 {c['d2023']}; top-10 held {c['top10_hold_2022']}/10; "
                         f"fitted 2022 {c['fitted']['boot2022'][0]:+.6f} (…{c['fitted']['boot2022'][2]:+.6f}) {c['fitted']['top_weights']}")
    return '\n'.join(lines) + '\n'


def stats(path):
    """Print the 2021 standardisation constants (aggregates only) so live weights can be converted to raw units."""
    _, years, mean, sd, scale = setup(path)
    print(json.dumps(dict(market_scale=scale, factors={n: dict(mean=float(mean[i]), sd=float(sd[i]))
                                                       for i, n in enumerate(sw.NAMES)}), indent=1))


CANDIDATE_A = {'class_rise': .025, 'barrier_rel': .025, 'weight_rel': .025}
STAGE3_CELLS = [(season, venue) for season in ('summer', 'autumn', 'winter', 'spring') for venue in ('metro', 'country')]


class OffsetEvaluator(sw.Evaluator):
    """Evaluator whose base includes a fixed weight vector (Candidate A)."""
    def __init__(self, d, scale, w0):
        self.d = d
        self.base = scale * d['logq'] + d['Z'] @ w0
        self.base_loss = sw.race_loss(d, sw.softmax(self.base, d))


def vector(weights):
    w = np.zeros(len(sw.NAMES))
    for name, value in weights.items():
        w[sw.NAMES.index(name)] = value
    return w


def stage3(path, summary, report_path):
    f, years, mean, sd, scale = setup(path)
    a = vector(CANDIDATE_A)
    local = [w for _, w in sw.mixes({}, pairs_only=True)]
    cells, chosen = {}, {}
    metas = {y: meta(f, y) for y in (2021, 2022, 2023)}
    for season, venue in STAGE3_CELLS:
        label = f'{season}:{venue}'
        data = {}
        for y in (2021, 2022, 2023):
            m = metas[y]
            mask = (m['season'] == season) & (m['metro'] if venue == 'metro' else ~m['metro'])
            d = dataset(f, y, mask)
            if d is not None:
                sw.standardise(d, mean, sd)
            data[y] = d
        races = {y: (d['n_races'] if d else 0) for y, d in data.items()}
        if any(races[y] < 1000 for y in (2021, 2022)):
            cells[label] = dict(races=races, skipped='fewer than 1,000 races in 2021 or 2022')
            continue
        ev = {y: OffsetEvaluator(d, scale, a) for y, d in data.items() if d is not None}
        ranked = sorted(((ev[2021].delta(w)[0], j) for j, w in enumerate(local)), key=lambda t: t[0])
        best = local[ranked[0][1]]
        boot = ev[2022].boot(best)
        d23 = ev[2023].delta(best)[0] if 2023 in ev else None
        go = bool(boot[2] < 0 and d23 is not None and d23 < 0)
        cells[label] = dict(races=races, mix=sw.describe(best), d2021=round(ranked[0][0], 6), boot2022=boot,
                            d2023=round(d23, 6) if d23 is not None else None,
                            top10_hold_2022=int(sum(ev[2022].delta(local[j])[0] < 0 for _, j in ranked[:10])), go=go)
        if go:
            chosen[label] = best
    combined = {}
    for y in (2022, 2023):
        d = years[y]
        m = metas[y]
        extra = np.zeros(len(d['y']))
        for label, w in chosen.items():
            season, venue = label.split(':')
            race_mask = (m['season'] == season) & (m['metro'] if venue == 'metro' else ~m['metro'])
            extra += race_mask[d['game']] * (d['Z'] @ w)
        ev = OffsetEvaluator(d, scale, a)
        p = sw.softmax(ev.base + extra, d)
        delta = sw.race_loss(d, p) - ev.base_loss
        sums = np.bincount(d['race_day'], weights=delta, minlength=d['n_days'])
        counts = np.bincount(d['race_day'], minlength=d['n_days'])
        draws = np.random.default_rng(sw.SEED).multinomial(d['n_days'], np.full(d['n_days'], 1 / d['n_days']), size=sw.REPS)
        means = (draws @ sums) / (draws @ counts)
        combined[y] = dict(delta=round(float(delta.mean()), 6), ci=[round(float(np.quantile(means, .025)), 6),
                                                                    round(float(np.quantile(means, .975)), 6)],
                           tips_base=sw.tips(d, sw.softmax(ev.base, d)), tips_with=sw.tips(d, p))
    report = dict(prereg='research/PREREG_HUMAN_ASTRA_STAGE3_20261230.md', archive=ARCHIVE, cells=cells,
                  chosen={k: sw.describe(v) for k, v in chosen.items()}, combined=combined,
                  sd={n: float(sd[i]) for i, n in enumerate(sw.NAMES)}, mean={n: float(mean[i]) for i, n in enumerate(sw.NAMES)})
    fmt = lambda t: ' · '.join(f"{k} {v['bets']:,} bets {v['roi']}%" for k, v in t.items())  # noqa: E731
    lines = ['## Human Astra Stage 3 — racing-condition weights on top of Candidate A', '',
             f"Prereg `{report['prereg']}` · base = market + Candidate A (live V7 #929) · 8 non-overlapping season×venue cells", '']
    for label, c in cells.items():
        if 'skipped' in c:
            lines.append(f"- {label}: skipped ({c['skipped']}; races {c['races']})")
        else:
            lines.append(f"- {label} {'**GO**' if c['go'] else 'no'} (n={c['races']}): {c['mix']} → 2021 {c['d2021']:+.6f}, "
                         f"2022 {c['boot2022'][0]:+.6f} (…{c['boot2022'][2]:+.6f}), 2023 {c['d2023']}; top-10 held {c['top10_hold_2022']}/10")
    lines += ['', '**Combined (base + all GO cells) vs base:** ' + ' | '.join(
        f"{y}: {v['delta']:+.6f} ({v['ci'][0]:+.6f}, {v['ci'][1]:+.6f}); tips with {fmt(v['tips_with'])} vs base {fmt(v['tips_base'])}"
        for y, v in combined.items())]
    text = '\n'.join(lines) + '\n'
    Path(summary).write_text(text)
    Path(report_path).write_text(json.dumps(report, sort_keys=True, default=str, indent=1))
    print(text)


def main(argv):
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Run only inside the authorised hosted workflow')
    cmd, *args = argv
    if cmd == 'build':
        build(*args)
    elif cmd == 'shard':
        shard(args[0], int(args[1]), int(args[2]), args[3])
    elif cmd == 'cell':
        cell(*args)
    elif cmd == 'stage3':
        stage3(*args)
    elif cmd == 'stats':
        stats(*args)
    elif cmd == 'combine':
        combine(*args)
    else:
        raise SystemExit(f'unknown command {cmd}')


if __name__ == '__main__':
    main(sys.argv[1:])
