"""Priority 4 — finishing-order probabilities for exotics (research only).

Races: complete QLD races (RQ guides, 12 months) with every runner's finishing
position, bookmaker SP and, where matched, Betfair best back at the off.
Models for P(1st, 2nd, 3rd, 4th order) from win probabilities p:
  Harville:            each place drawn from remaining runners in proportion to p
  Plackett-Luce/Benter: for place k, strengths p^lambda_k (lambda_1 = 1),
                        lambda_2..4 fitted on training days (flattens lower places)
Evaluated on later days by log-likelihood of the observed first two (quinella
order), three (trifecta) and four (first four), against both markets.
Also reports how often boxes of the market's top N cover the result.
Profitability needs verified dividends (PuntersEdge results); see
research/exotic_dividends_study.py once acquired.

Run: python3 research/exotic_order_study.py QLD_FULL_PKL RQ_DIR > report.json
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from beaten_fav_deep_dive import field_runs  # noqa: E402
import rq_form  # noqa: E402


def races(rq_dir, bf_index):
    out = []
    for field in field_runs(rq_dir):
        fin = [f['start']['finish'] for f in field]
        if any(x is None for x in fin):
            continue
        if sorted(fin)[:4] != [1, 2, 3, 4][:min(4, len(fin))] or len(set(fin)) != len(fin):
            continue  # dead heats or incomplete placings
        sp = np.array([1 / f['start']['sp'] for f in field])
        bf = [bf_index.get((field[0]['day'], rq_form.fold(f['runner']['name']))) for f in field]
        out.append(dict(day=field[0]['day'], finish=np.array(fin), sp=sp / sp.sum(),
                        bf=(np.array(bf) / np.sum(bf)) if all(b for b in bf) else None))
    return out


def order_ll(p, finish, lambdas, depth):
    order = np.argsort(finish)[:depth]
    alive = np.ones(len(p), bool)
    ll = 0.0
    for k, i in enumerate(order):
        s = np.where(alive, p ** lambdas[k], 0)
        ll += math.log(s[i] / s.sum())
        alive[i] = False
    return ll


def total(races_, key, lambdas, depth):
    return sum(order_ll(r[key], r['finish'], lambdas, depth) for r in races_ if r[key] is not None)


def coverage(races_, key, n, depth):
    hit = tot = 0
    for r in races_:
        if r[key] is None or len(r['finish']) < max(n, depth):
            continue
        top = set(np.argsort(-r[key])[:n])
        tot += 1
        hit += set(np.argsort(r['finish'])[:depth]) <= top
    return round(hit / tot, 4) if tot else None


def main(qld_pkl, rq_dir):
    q = pd.read_pickle(qld_pkl)
    bf_index = {(r.day, r.horse): r.bf_p for r in q.itertuples() if isinstance(r.bf_p, float) and r.bf_p > 0}
    rs = races(rq_dir, bf_index)
    days = sorted({r['day'] for r in rs})
    cut = days[int(len(days) * .6)]
    tr = [r for r in rs if r['day'] < cut]
    te = [r for r in rs if r['day'] >= cut]
    rep = dict(races=len(rs), train=len(tr), test=len(te), split_day=cut)
    for key in ('sp', 'bf'):
        fitres = minimize(lambda lam: -total(tr, key, [1.0, *lam], 4), [0.8, 0.7, 0.6], method='Nelder-Mead',
                          options=dict(maxiter=200, xatol=1e-3, fatol=1e-2))
        lam = [1.0, *np.round(fitres.x, 3)]
        n_te = sum(1 for r in te if r[key] is not None)
        res = dict(lambdas=lam, test_races=n_te)
        for depth, label in ((2, 'quinella order'), (3, 'trifecta'), (4, 'first four')):
            h = total(te, key, [1.0] * 4, depth) / n_te
            b = total(te, key, lam, depth) / n_te
            res[label] = dict(harville_ll=round(h, 4), benter_ll=round(b, 4), gain_nats=round(b - h, 4))
        res['box_coverage'] = {f'top{n} covers first {d}': coverage(te, key, n, d) for n, d in ((2, 2), (3, 2), (3, 3), (4, 3), (4, 4), (5, 4))}
        rep[key] = res
    return rep


if __name__ == '__main__':
    print(json.dumps(main(*sys.argv[1:3]), indent=1, default=str))
