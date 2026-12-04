"""P4b exotic returns with verified dividends (research).

Dividends: PuntersEdge results 2026-07-09..12-03 (owner-approved acquisition,
private branch pe-results-research). Runner probabilities: Betfair win market
at the scheduled off (normalised best back) and place market (place BSP),
joined on date + folded horse name; complete fields only (Betfair files end
30 Nov). Order-model parameters were fitted on QLD races before 2026-07-08
(research/p4_exotics.py), so every race here is out of sample.

Strategies ($1 per combination, settled at the published tote dividend;
first product listed for the race):
  quinella top pair; trifecta top-3 box; first four top-4 box (market ranking)
  value quinellas/trifectas: combinations where the model probability is at
  least 1.2x the probability implied by a Harville/market pool estimate
  (takeout 16% quinella, 20% trifecta), at most three per race.
The pool estimate is an approximation (actual pool prices before the off were
not recorded), so "value" here means model-vs-market disagreement.
"""
import gzip
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import market_lab as M  # noqa: E402
import rq_form  # noqa: E402

BENTER = (0.797, 0.618)
PLACE = (0.355, 0.699, 0.069, 0.812)
TAKE = dict(QN=0.16, TF=0.20, FF=0.22)


def tri_probs(p, s2, s3):
    n = len(p)
    out = {}
    for i in range(n):
        a = s2.copy(); a[i] = 0; sa = a.sum()
        for j in range(n):
            if j == i:
                continue
            b = s3.copy(); b[i] = b[j] = 0; sb = b.sum()
            for k in range(n):
                if k in (i, j):
                    continue
                out[(i, j, k)] = p[i] * a[j] / sa * b[k] / sb
    return out


def quin(tri):
    q = {}
    for (i, j, _), v in tri.items():
        key = frozenset((i, j))
        q[key] = q.get(key, 0) + v
    return q


def races():
    lab = M.national('/home/claude/bfdata')
    lab = lab[lab.date >= '2026-07-09']
    by = {}
    for r in lab.itertuples():
        by.setdefault((r.date, r.horse), r)
    for path in sorted(Path('/home/claude/peres/pe-results').glob('*.json.gz')):
        for race in json.loads(gzip.decompress(path.read_bytes())):
            ran = [x for x in race.get('runners') or [] if x.get('status') == 'ran']
            ex = {d['code']: d for d in ((race.get('dividends') or {}).get('exotics') or [])}
            if len(ran) < 5 or not ex:
                continue
            day = race['start_time'][:10]
            rows = [by.get((day, rq_form.fold(x['name']))) for x in ran]
            if any(r is None for r in rows) or len({r.WIN_MARKET_ID for r in rows}) != 1:
                continue
            p = np.array([r.market_probability for r in rows]); p = p / p.sum()
            pb = np.array([r.place_bsp for r in rows], float)
            q = np.where(np.isfinite(pb) & (pb > 1), 1 / pb, np.nan)
            q = np.where(np.isfinite(q), q, np.nanmedian(q) if np.isfinite(q).any() else 1 / len(p))
            q = np.clip(q / q.sum() * (2 if len(p) <= 7 else 3), 1e-4, None)
            numbers = [x['number'] for x in ran]
            yield dict(day=day, p=p, q=q, numbers=numbers, ex=ex)


def settle(ex, code, combo_numbers, ordered):
    d = ex.get(code)
    if not d:
        return None
    win = [int(x) for x in str(d['selection']).split(',')]
    hit = list(combo_numbers) == win if ordered else set(combo_numbers) == set(win)
    return float(d['amount']) if hit else 0.0


def main():
    stats = {}

    def add(name, stake, ret):
        s = stats.setdefault(name, dict(bets=0, hits=0, ret=0.0, curve=[]))
        s['bets'] += stake; s['hits'] += ret > 0; s['ret'] += ret; s['curve'].append(ret - stake)
    n_races = 0
    for r in races():
        n_races += 1
        p, q, nums, ex = r['p'], r['q'], r['numbers'], r['ex']
        rank = list(np.argsort(-p))
        harv = tri_probs(p, p, p)
        model = tri_probs(p, p ** PLACE[0] * q ** PLACE[1], p ** PLACE[2] * q ** PLACE[3])
        qh, qm = quin(harv), quin(model)
        top = [nums[i] for i in rank]
        if 'QN' in ex:
            add('QN market top pair', 1, settle(ex, 'QN', top[:2], False))
            vals = sorted(((qm[k] * (1 - TAKE['QN']) / qh[k], k) for k in qm if qh[k] > 0), key=lambda t: -t[0])
            for edge, k in [v for v in vals if v[0] >= 1.2][:3]:
                add('QN value (model 1.2x pool est.)', 1, settle(ex, 'QN', [nums[i] for i in k], False))
        if 'TF' in ex:
            for c in itertools.permutations(top[:3]):
                pass
            box = sum(settle(ex, 'TF', list(c), True) or 0 for c in itertools.permutations(top[:3]))
            add('TF top-3 box (6 combos)', 6, box)
            vals = sorted(((model[k] * (1 - TAKE['TF']) / harv[k], k) for k in model if harv[k] > 0.002), key=lambda t: -t[0])
            for edge, k in [v for v in vals if v[0] >= 1.2][:3]:
                add('TF value (model 1.2x pool est.)', 1, settle(ex, 'TF', [nums[i] for i in k], True))
        if 'FF' in ex:
            box = sum(settle(ex, 'FF', list(c), True) or 0 for c in itertools.permutations(top[:4]))
            add('FF top-4 box (24 combos)', 24, box)
    out = dict(races=n_races)
    rows = []
    for name, s in stats.items():
        c = np.array(s['curve'])
        rng = np.random.default_rng(1)
        boots = [c[rng.integers(0, len(c), len(c))].sum() / s['bets'] for _ in range(400)]
        rows.append(dict(strategy=name, units_staked=s['bets'], hit_events=s['hits'], returned=round(s['ret'], 1),
                         net=round(s['ret'] - s['bets'], 1), roi=round((s['ret'] - s['bets']) / s['bets'], 4),
                         roi_ci95=[round(float(np.percentile(boots, 2.5)), 3), round(float(np.percentile(boots, 97.5)), 3)],
                         max_drawdown=round(M.drawdown(c), 1)))
    out['strategies'] = rows
    return out


if __name__ == '__main__':
    print(json.dumps(main(), indent=1))
