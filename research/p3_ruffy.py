"""P3 Ruffy Score (research): runners at $10+ at the decision point.

National (Betfair, decision = scheduled off, settle at BSP net 5%):
logistic model of P(win) for $10+ runners from log price, field, late move,
volatility and horse-history/fitness inputs, fitted 2021-01..2025-06, C chosen
on 2025-07..12, tested 2026 once. Strategies pick three roughies per day.

QLD subgroup search (RQ guides; settle at SP): form patterns among $10+
runners, discovered on the first 60% of days (ratio >= 1.15, n >= 80), then
only those are scored on the last 40% (holdout controls multiple testing).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import market_lab as M  # noqa: E402
from p2_dominance import summary  # noqa: E402

FEATS = ['log_p', 'field', 'late_move', 'range_log', 'observed_win_rate', 'observed_market_residual',
         'last5_market_residual', 'last3_win_rate', 'year_market_residual', 'year_starts_log', 'days_since_run_log',
         'resuming_60d', 'quick_backup_7d', 'distance_change_km', 'up_200m', 'down_200m', 'track_win_residual',
         'distance_win_residual']


def national():
    lab = M.national('/home/claude/bfdata')
    lab = lab[np.isfinite(lab.bsp) & np.isfinite(lab.wap) & (lab.bb_off >= 10)].copy()
    lab['log_p'] = np.log(lab.market_probability)
    lab['late_move'] = np.log(lab.wap / lab.bb_off)
    lab['range_log'] = np.log(lab.pmax / lab.pmin)
    X = lab[FEATS].to_numpy(float)
    tr = ((lab.date >= '2021-01-01') & (lab.date < '2025-07-01')).to_numpy()
    va = ((lab.date >= '2025-07-01') & (lab.date < '2026-01-01')).to_numpy()
    te = (lab.date >= '2026-01-01').to_numpy()
    X = np.where(np.isfinite(X), X, np.nanmedian(X[tr], 0))
    Z = (X - X[tr].mean(0)) / X[tr].std(0)
    y = lab.y.to_numpy()
    best = None
    for C in (0.003, 0.03, 0.3):
        m = LogisticRegression(C=C, max_iter=3000).fit(Z[tr], y[tr])
        q = m.predict_proba(Z[va])[:, 1]
        ll = -np.mean(y[va] * np.log(q) + (1 - y[va]) * np.log(1 - q))
        if best is None or ll < best[1]:
            best = (C, ll, m)
    C, ll, m = best
    mp = lab.market_probability.to_numpy()
    market_ll = -np.mean(y[va] * np.log(mp[va]) + (1 - y[va]) * np.log(1 - mp[va]))
    lab['p_ruffy'] = m.predict_proba(Z)[:, 1]
    lab['edge'] = lab.p_ruffy / lab.market_probability
    t = lab[te]
    rng = np.random.default_rng(5)
    pick = lambda df, col: df.sort_values(['date', col], ascending=[True, False]).groupby('date').head(3)
    return dict(test_runners=int(te.sum()), C=C, valid_logloss=dict(model=round(float(ll), 5), market=round(float(market_ll), 5)),
                coefficients=dict(sorted(((f, round(float(c), 3)) for f, c in zip(FEATS, m.coef_[0])), key=lambda kv: -abs(kv[1]))[:10]),
                strategies=[summary(t, 'all $10+ runners', rng),
                            summary(pick(t, 'market_probability'), 'three shortest $10+ runners/day', rng),
                            summary(pick(t, 'p_ruffy'), 'three highest Ruffy P(win)/day', rng),
                            summary(pick(t, 'edge'), 'three highest Ruffy edge vs market/day', rng),
                            summary(t[t.edge >= 1.15], 'any $10+ runner with edge >= 1.15', rng)])


def qld_subgroups():
    from beaten_fav_deep_dive import field_runs, slices
    from form_patterns_study import patterns
    rows = []
    for field in field_runs('/home/claude/rqsample'):
        for f in field:
            if f['start']['sp'] < 10:
                continue
            tags = set(patterns(f, field))
            last = f['prior'][-1] if f['prior'] else None
            if last and last.get('was_fav') and last.get('finish') != 1:
                tags.add('beaten favourite last start')
                tags.update('beaten fav & ' + f'{k}={v}' for k, v in slices(f).items() if k in ('step_up', 'days_since', 'class_change', 'prev_margin'))
            gear = f['runner'].get('gear') or ''
            if 'BL' in gear:
                tags.add('blinkers on')
            if f['runner'].get('sex') == 'G':
                tags.add('gelding')
            rows.append(dict(day=f['day'], y=int(f['start']['finish'] == 1), sp=f['start']['sp'], mp=f['market_p'], tags=tags))
    days = sorted({r['day'] for r in rows})
    cut = days[int(len(days) * .6)]
    stats = lambda rs: (sum(r['y'] for r in rs), sum(r['mp'] for r in rs), len(rs),
                        sum((r['sp'] - 1) if r['y'] else -1 for r in rs))
    by = {}
    for r in rows:
        for t in r['tags']:
            by.setdefault(t, []).append(r)
    found, tested = [], []
    for tag, rs in by.items():
        w, e, n, _ = stats([r for r in rs if r['day'] < cut])
        if n >= 80 and e and w / e >= 1.15:
            found.append(tag)
    for tag in found:
        w, e, n, ret = stats([r for r in by[tag] if r['day'] >= cut])
        w0, e0, n0, _ = stats([r for r in by[tag] if r['day'] < cut])
        tested.append(dict(pattern=tag, discovery=dict(runners=n0, ratio=round(w0 / e0, 2)),
                           holdout=dict(runners=n, wins=w, ratio=round(w / e, 2) if e else None, roi_at_sp=round(ret / n, 3) if n else None)))
    allw, alle, alln, allret = stats([r for r in rows if r['day'] >= cut])
    return dict(runners=len(rows), patterns_searched=len(by), patterns_selected=len(found), holdout_from=cut,
                holdout_all_10plus=dict(runners=alln, ratio=round(allw / alle, 2), roi_at_sp=round(allret / alln, 3)),
                holdout_results=sorted(tested, key=lambda d: -(d['holdout']['ratio'] or 0)))


if __name__ == '__main__':
    print(json.dumps(dict(national=national(), qld=qld_subgroups()), indent=1, default=str))
