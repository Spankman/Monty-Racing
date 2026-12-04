"""P4 exotic finishing-order probabilities (research).

Races: complete QLD fields (RQ finishing positions) joined to Betfair win and
place markets (decision = scheduled off; win probability = normalised best
back; place probability = 1/place BSP normalised to the number of places).
Order models for the first three finishers, evaluated by the log-likelihood
of the actual 1-2-3 order on the last 40% of days:
  harville      P(i,j,k) = p_i * p_j/(1-p_i) * p_k/(1-p_i-p_j)
  benter        later positions use p^l2 and p^l3 (fitted discount)
  place-blend   later positions use p^a * q^b with q the place-market prob
Also reports how often the model's single most likely quinella / trifecta /
first-four combination wins. Dividends (PuntersEdge, approved) are needed for
profit and are scored separately when available.
"""
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import market_lab as M  # noqa: E402


def load():
    lab = M.national('/home/claude/bfdata')
    q = M.qld_bookmaker('/home/claude/rqsample')
    j = lab.merge(q, on=['date', 'horse'], how='inner')
    j = j[j.groupby('WIN_MARKET_ID').horse.transform('size') == j.field]
    races = []
    for rid, g in j.groupby('WIN_MARKET_ID'):
        if g.finish.isna().any() or sorted(g.finish)[:3] != [1, 2, 3] or len(g) < 5:
            continue
        p = g.market_probability.to_numpy()
        pb = g.place_bsp.to_numpy()
        places = 2 if len(g) <= 7 else 3
        qv = np.where(np.isfinite(pb) & (pb > 1), 1 / pb, np.nan)
        qv = np.where(np.isfinite(qv), qv, np.nanmedian(qv) if np.isfinite(qv).any() else 1 / len(g))
        qv = qv / qv.sum() * places
        order = [int(np.where(g.finish.to_numpy() == k)[0][0]) for k in (1, 2, 3)]
        races.append(dict(date=g.date.iloc[0], p=p / p.sum(), q=np.clip(qv, 1e-4, None), order=order))
    return races


def strengths(r, kind, params):
    p, q = r['p'], r['q']
    if kind == 'harville':
        return p, p
    if kind == 'benter':
        return p ** params[0], p ** params[1]
    return p ** params[0] * q ** params[1], p ** params[2] * q ** params[3]


def order_logprob(r, kind, params):
    s2, s3 = strengths(r, kind, params)
    i, j, k = r['order']
    lp = math.log(r['p'][i])
    m2 = np.ones(len(s2), bool); m2[i] = False
    lp += math.log(s2[j] / s2[m2].sum())
    m3 = m2.copy(); m3[j] = False
    lp += math.log(s3[k] / s3[m3].sum())
    return lp


def best_combos(r, kind, params):
    s2, s3 = strengths(r, kind, params)
    p, n = r['p'], len(r['p'])
    tri = {}
    for i, j, k in itertools.permutations(range(n), 3):
        a = s2.copy(); a[i] = 0
        b = s3.copy(); b[i] = b[j] = 0
        tri[(i, j, k)] = p[i] * a[j] / a.sum() * b[k] / b.sum()
    quin = {}
    for (i, j, k), v in tri.items():
        quin[frozenset((i, j))] = quin.get(frozenset((i, j)), 0) + v
    return max(tri, key=tri.get), max(quin, key=quin.get)


def main():
    races = load()
    days = sorted({r['date'] for r in races})
    cut = days[int(len(days) * .6)]
    tr = [r for r in races if r['date'] < cut]
    te = [r for r in races if r['date'] >= cut]
    fits = {'harville': ()}
    res = minimize(lambda x: -sum(order_logprob(r, 'benter', x) for r in tr), [0.9, 0.8], method='Nelder-Mead')
    fits['benter'] = tuple(res.x)
    res = minimize(lambda x: -sum(order_logprob(r, 'place', x) for r in tr), [0.5, 0.5, 0.5, 0.5], method='Nelder-Mead',
                   options=dict(maxiter=600))
    fits['place'] = tuple(res.x)
    out = dict(races=len(races), test_races=len(te), test_from=cut, fitted={k: [round(float(v), 3) for v in x] for k, x in fits.items()})
    base = np.array([order_logprob(r, 'harville', ()) for r in te])
    rows = []
    for kind, params in fits.items():
        lp = np.array([order_logprob(r, kind, params) for r in te])
        diff = lp - base
        rng = np.random.default_rng(3)
        boots = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(300)]
        tri_hit = quin_hit = 0
        for r in te:
            t, qn = best_combos(r, kind, params)
            tri_hit += list(t) == r['order']
            quin_hit += qn == frozenset(r['order'][:2])
        rows.append(dict(model=kind, mean_order_loglik=round(float(lp.mean()), 4),
                         gain_vs_harville=round(float(diff.mean()), 4),
                         ci95=[round(float(np.percentile(boots, 2.5)), 4), round(float(np.percentile(boots, 97.5)), 4)],
                         top_trifecta_hit=round(tri_hit / len(te), 4), top_quinella_hit=round(quin_hit / len(te), 4)))
    out['test'] = rows
    return out


if __name__ == '__main__':
    print(json.dumps(main(), indent=1, default=str))
