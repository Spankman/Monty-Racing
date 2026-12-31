"""Monty edge hunter: always-on background modelling (owner 31 Dec 2026).

Every night a GitHub Actions job takes the next slice of a big catalogue of racing-condition cells
(season, spring/autumn carnival, metro/provincial/country, class tier from Group down to restricted class,
going, distance, field size, day, single tracks, and two-way crosses of all of these) and, inside each cell,
tries thousands of form-factor combinations and weighting levels ON TOP OF what live V7 already uses
(market + Human Astra Candidate A). Each pass alternates the level grid (full steps / half steps) and reseeds
the random 3–4 factor mixes, so later passes try new combinations rather than repeating old ones.

Rules (pre-registered in research/PREREG_EDGE_HUNTER_20261231.md):
- Pick the best mix on 2021 only. Test it on 2022 (day-clustered z) and check it on 2023.
- EDGE  = 2022 p < 0.05 / (cells in the pass) [Bonferroni], 2023 also better, and 6+/10 of 2021's top-10 hold in 2022.
- WATCH = 2022 p < 0.05 and 2023 better (not multiple-test safe: shortlist for live checking only).
- Sealed 2024 → 31 Oct 2026 is never read. Aggregates only; results go to the private factor-research branch.
- Nothing goes into V7 automatically. The owner says "check", Claude pulls flagged edges, re-tests them together,
  and they go live only on the owner's OK (with an off switch), like #929 and #937.

Commands (hosted Actions only):
  night <features.npz> <out.json> <yyyy-mm-dd> [pass] [night]
  board <ledger.jsonl> <board.md> <features.npz>
"""
from datetime import date
import hashlib
import json
import math
from multiprocessing import Pool
import os
from pathlib import Path
import re
import sys

import numpy as np

from research import human_astra_engine as eng
from research import human_astra_sweep_20261230 as sw

PREREG = 'research/PREREG_EDGE_HUNTER_20261231.md'
EPOCH = date(2027, 1, 1)
NIGHTS = 1                      # whole catalogue every night (a night takes minutes); new pass each night
MIN_RACES = {2021: 400, 2022: 400}
RANDOM_PER_CELL = 10000
GRIDS = (np.array([-2, -1, -.5, .5, 1, 2]) * .05, np.array([-1.5, -.75, -.25, .25, .75, 1.5]) * .05)
PROVINCIAL = ('geelong', 'ballarat', 'bendigo', 'pakenham', 'cranbourne', 'mornington', 'sale', 'kilmore',
              'kembla', 'illawarra', 'newcastle', 'gosford', 'wyong', 'hawkesbury', 'kensington',
              'sunshinecoast', 'goldcoast', 'ipswich', 'toowoomba', 'gawler', 'murraybridge',
              'pinjarra', 'bunbury', 'northam', 'belmont', 'pinjarrapark')
CARNIVAL_TRACKS = ('flemington', 'caulfield', 'mooneevalley', 'thevalley', 'randwick', 'rosehill')


def tier(text):
    t = text or ''
    if re.search(r'(?i)\bg(?:roup)?\s*1\b|\bg1\b', t):
        return 'group1'
    if re.search(r'(?i)\bg(?:roup)?\s*[23]\b|\bg[23]\b', t):
        return 'group2_3'
    if re.search(r'(?i)listed|\blr\b', t):
        return 'listed'
    if re.search(r'(?i)maiden|\bmdn\b', t):
        return 'maiden'
    m = re.search(r'(?i)(?:benchmark|bm)\s*(\d+)', t)
    if m:
        v = int(m.group(1))
        return 'bm78plus' if v >= 78 else 'bm64_77' if v >= 64 else 'bm63_down'
    if re.search(r'(?i)\bcl(?:ass)?\s*\d|restricted|\brst\b', t):
        return 'class_restricted'
    if re.search(r'(?i)hcp|handicap|quality|open|wfa|set weights', t):
        return 'open_handicap'
    return 'other'


def region(venue, metro):
    if metro:
        return 'metro'
    return 'provincial' if any(venue.startswith(p) for p in PROVINCIAL) else 'country'


def labels(f, year):
    """Every dimension's label per race for one year."""
    days = f[f'{year}_day']
    month = np.array([int(d[5:7]) for d in days])
    weekday = np.array([date.fromisoformat(d).weekday() for d in days])
    venue = f[f'{year}_venue']
    metro = f[f'{year}_metro']
    dist = f[f'{year}_dist']
    field = f[f'{year}_size']
    carn_track = np.array([any(v.startswith(c) for c in CARNIVAL_TRACKS) for v in venue])
    carnival = np.where(carn_track & np.isin(month, (9, 10, 11)), 'spring_carnival',
                        np.where(carn_track & np.isin(month, (3, 4)), 'autumn_carnival', ''))
    return {
        'season': np.array([sw.SEASONS[m] for m in month]),
        'carnival': carnival,
        'region': np.array([region(v, m) for v, m in zip(venue, metro)]),
        'class': np.array([tier(c) for c in f[f'{year}_class']]),
        'going': f[f'{year}_going'],
        'dist': np.select([dist <= 0, dist <= 1100, dist <= 1400, dist <= 1700, dist <= 2100],
                          ['', 'sprint', 'short', 'mile', 'middle'], 'staying'),
        'field': np.select([field <= 7, field <= 11], ['small', 'mid'], 'big'),
        'day': np.where(weekday == 5, 'saturday', 'midweek'),
        'track': venue,
    }


def mask(lab, label):
    out = None
    for part in label.split('&'):
        dim, value = part.split('=', 1)
        m = lab[dim] == value
        out = m if out is None else out & m
    return out


def catalogue(f):
    """Deterministic list of eligible cells (enough races in 2021 AND 2022)."""
    labs = {y: labels(f, y) for y in (2021, 2022)}
    singles = sorted({f'{d}={v}' for d, a in labs[2021].items() for v in set(a.tolist()) if v not in ('', 'missing')})
    pairs = [f'{a}&{b}' for i, a in enumerate(singles) for b in singles[i + 1:] if a.split('=')[0] != b.split('=')[0]]
    out = []
    for label in singles + pairs:
        if all(int(mask(labs[y], label).sum()) >= MIN_RACES[y] for y in (2021, 2022)):
            out.append(label)
    return out


def night_of(label):
    return int(hashlib.md5(label.encode()).hexdigest(), 16) % NIGHTS


def schedule(day):
    """Pass number and night (0..6) for a calendar date."""
    n = (day - EPOCH).days
    return max(n, 0) // NIGHTS, max(n, 0) % NIGHTS


def mixes(pass_no, label):
    grid = GRIDS[pass_no % 2]
    k = len(sw.NAMES)
    out = []
    for i in range(k):
        for v in grid:
            w = np.zeros(k)
            w[i] = v
            out.append(w)
    for i in range(k):
        for j in range(i + 1, k):
            for a in grid:
                for b in grid:
                    w = np.zeros(k)
                    w[i], w[j] = a, b
                    out.append(w)
    seed = int(hashlib.md5(f'{sw.SEED}:{pass_no}:{label}'.encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    for _ in range(RANDOM_PER_CELL):
        w = np.zeros(k)
        on = rng.choice(k, int(rng.integers(3, 5)), replace=False)
        w[on] = rng.choice(grid, len(on))
        out.append(w)
    return out


def clustered(d, delta):
    """Mean race delta and day-clustered z (negative = better than live V7 baseline)."""
    n = len(delta)
    mean = float(delta.mean())
    sums = np.bincount(d['race_day'], weights=delta, minlength=d['n_days'])
    counts = np.bincount(d['race_day'], minlength=d['n_days'])
    se = math.sqrt(float(np.sum((sums - mean * counts) ** 2))) / n
    return mean, (mean / se if se > 0 else 0.)


def p_one_sided(z):
    return .5 * math.erfc(-z / math.sqrt(2))   # P(Z <= z): small when z is very negative


_STATE = {}


def _init(path):
    f, years, mean, sd, scale = eng.setup(path)
    _STATE.update(f=f, mean=mean, sd=sd, scale=scale, a=eng.vector(eng.CANDIDATE_A),
                  labs={y: labels(f, y) for y in (2021, 2022, 2023)})


def evaluate(job):
    label, pass_no, n_cells = job
    s = _STATE
    data, ev = {}, {}
    for y in (2021, 2022, 2023):
        d = eng.dataset(s['f'], y, mask(s['labs'][y], label))
        if d is not None:
            sw.standardise(d, s['mean'], s['sd'])
            data[y] = d
            ev[y] = eng.OffsetEvaluator(d, s['scale'], s['a'])
    races = {y: (data[y]['n_races'] if y in data else 0) for y in (2021, 2022, 2023)}
    out = dict(label=label, pass_no=pass_no, races=races)
    if any(races[y] < MIN_RACES[y] for y in (2021, 2022)):
        return dict(out, verdict='skipped')
    cand = mixes(pass_no, label)
    ranked = sorted(((ev[2021].delta(w)[0], j) for j, w in enumerate(cand)), key=lambda t: t[0])
    best = cand[ranked[0][1]]
    res = {}
    for y in (2022, 2023):
        if y in ev:
            p = sw.softmax(ev[y].base + data[y]['Z'] @ best, data[y])
            delta = sw.race_loss(data[y], p) - ev[y].base_loss
            res[y] = (*clustered(data[y], delta), sw.tips(data[y], p), sw.tips(data[y], sw.softmax(ev[y].base, data[y])))
    d22, z22, tips22, base22 = res[2022]
    d23, z23, tips23, base23 = res.get(2023, (None, None, None, None))
    hold = int(sum(ev[2022].delta(cand[j])[0] < 0 for _, j in ranked[:10]))
    p22 = p_one_sided(z22)
    better23 = d23 is not None and d23 < 0
    verdict = ('EDGE' if p22 < .05 / max(n_cells, 1) and better23 and hold >= 6
               else 'WATCH' if p22 < .05 and better23 else 'none')
    return dict(out, verdict=verdict, tried=len(cand), mix=sw.describe(best), d2021=round(ranked[0][0], 6),
                d2022=round(d22, 6), z2022=round(z22, 2), p2022=float(f'{p22:.3g}'),
                d2023=round(d23, 6) if d23 is not None else None, z2023=round(z23, 2) if z23 is not None else None,
                top10_hold_2022=hold, tips2022=tips22, base2022=base22, tips2023=tips23, base2023=base23)


def night(path, out, day, pass_no=None, night_no=None, workers=None):
    f = dict(np.load(path, allow_pickle=False))
    cells = catalogue(f)
    auto_pass, auto_night = schedule(date.fromisoformat(day))
    pass_no = auto_pass if pass_no is None else int(pass_no)
    night_no = auto_night if night_no is None else int(night_no)
    todo = [c for c in cells if night_of(c) == night_no]
    jobs = [(c, pass_no, len(cells)) for c in todo]
    with Pool(workers or os.cpu_count(), initializer=_init, initargs=(path,)) as pool:
        results = pool.map(evaluate, jobs, chunksize=1)
    Path(out).write_text(json.dumps(dict(prereg=PREREG, archive=eng.ARCHIVE, day=day, pass_no=pass_no, night=night_no,
                                         catalogue=len(cells), cells=results), default=str))
    print(f'pass {pass_no} night {night_no}: {len(todo)}/{len(cells)} cells, '
          f"{sum(r['verdict'] == 'EDGE' for r in results)} EDGE, {sum(r['verdict'] == 'WATCH' for r in results)} WATCH")


def latest(entries):
    """Most recent result per (cell, grid) so a cell re-run on a later pass replaces its older self."""
    keep = {}
    for e in entries:
        keep[(e['label'], e['pass_no'] % 2)] = e
    return list(keep.values())


def together(path, edges):
    """All EDGE cells applied at once on top of live V7 (overlaps add) — the check run before anything goes live."""
    f, years, mean, sd, scale = eng.setup(path)
    a = eng.vector(eng.CANDIDATE_A)
    out = {}
    for y in (2022, 2023):
        d = years[y]
        lab = labels(f, y)
        extra = np.zeros(len(d['y']))
        for e in edges:
            extra += mask(lab, e['label'])[d['game']] * (d['Z'] @ eng.vector(e['mix']))
        ev = eng.OffsetEvaluator(d, scale, a)
        p = sw.softmax(ev.base + extra, d)
        mean_, z = clustered(d, sw.race_loss(d, p) - ev.base_loss)
        out[y] = dict(delta=round(mean_, 6), z=round(z, 2), tips=sw.tips(d, p), base=sw.tips(d, sw.softmax(ev.base, d)))
    return out


def board(ledger, md, path=None):
    entries = [json.loads(line) for line in Path(ledger).read_text().splitlines() if line.strip()]
    cells = [c for e in entries for c in e['cells']]
    cur = latest(cells)
    edges = sorted((c for c in cur if c['verdict'] == 'EDGE'), key=lambda c: c['z2022'])
    watch = sorted((c for c in cur if c['verdict'] == 'WATCH'), key=lambda c: c['z2022'])
    tried = sum(c.get('tried', 0) for c in cells)
    fmt = lambda t: ' · '.join(f"{k} {v['bets']:,} bets {v['roi']}%" for k, v in (t or {}).items())  # noqa: E731
    lines = ['# Monty edge hunter — live board', '',
             f"Prereg `{PREREG}` · baseline = market + live Human Astra (V7) · nights run {len(entries)} · "
             f"cells evaluated {len(cells):,} · mixes tried {tried:,} · catalogue {entries[-1]['catalogue'] if entries else 0:,} cells · "
             f"last night {entries[-1]['day'] if entries else '-'} (pass {entries[-1]['pass_no'] if entries else '-'})", '',
             f'## EDGE ({len(edges)}) — passed Bonferroni on 2022, better in 2023, top-10 held', '']
    for c in edges:
        lines.append(f"- **{c['label']}** (races {c['races']}): {c['mix']} · 2021 {c['d2021']:+.6f} → 2022 {c['d2022']:+.6f} "
                     f"(z {c['z2022']}) → 2023 {c['d2023']:+.6f} (z {c['z2023']}) · held {c['top10_hold_2022']}/10 · "
                     f"tips 2023 {fmt(c['tips2023'])} vs V7 {fmt(c['base2023'])}")
    if edges and path:
        t = together(path, edges)
        lines += ['', '**All EDGE cells together on top of V7:** ' + ' | '.join(
            f"{y}: {v['delta']:+.6f} (z {v['z']}); tips {fmt(v['tips'])} vs V7 {fmt(v['base'])}" for y, v in t.items())]
    lines += ['', f'## WATCH ({len(watch)}) — nominal only, needs live races before trusting', '']
    for c in watch[:40]:
        lines.append(f"- {c['label']} (races {c['races']}): {c['mix']} · 2022 {c['d2022']:+.6f} (z {c['z2022']}) · "
                     f"2023 {c['d2023']:+.6f} · held {c['top10_hold_2022']}/10")
    lines += ['', 'Nothing here is live. Owner says "check" → Claude re-tests the EDGE list together and proposes V7 changes '
              'with an off switch.']
    Path(md).write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines[:12]))


def main(argv):
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Run only inside the authorised hosted workflow')
    cmd, *args = argv
    if cmd == 'night':
        night(*args)
    elif cmd == 'board':
        board(*args)
    else:
        raise SystemExit(f'unknown command {cmd}')


if __name__ == '__main__':
    main(sys.argv[1:])
