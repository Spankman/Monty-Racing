"""P2 Best Bet Dominance Index (research).

For each race, the favourite at the decision point (exchange best back at the
scheduled off). Race-level inputs: favourite probability, gap to second,
field competitiveness (entropy), field size, favourite's late move and its
horse-history features. A logistic model predicts P(favourite wins), fitted
2021-01..2025-06, checked on 2025-07..12, tested on 2026-01..11 once.
Strategies pick the top three races per day (ties broken by time):
  market   - three shortest-priced favourites of the day
  dominance- three highest modelled P(win)
  value    - three highest modelled expected return at the decision price
  all favourites - every race
Settled at BSP with 5% commission. Reports strike rate, ROI, drawdown,
calibration (dominance model) and a race-bootstrap interval on ROI.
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

HORSE = ['observed_win_rate', 'observed_market_residual', 'last5_market_residual', 'last3_win_rate',
         'year_market_residual', 'days_since_run_log', 'resuming_60d', 'distance_change_km']


def races(lab):
    lab = lab[np.isfinite(lab.bsp) & (lab.bb_off > 1)].copy()
    lab['rank'] = lab.groupby('WIN_MARKET_ID').bb_off.rank(method='first')
    p = lab.market_probability
    lab['ent'] = -p * np.log(p)
    g = lab.groupby('WIN_MARKET_ID')
    race = pd.DataFrame(dict(entropy=g.ent.sum(), field=g.size()))
    fav = lab[lab['rank'] == 1].set_index('WIN_MARKET_ID')
    sec = lab[lab['rank'] == 2].set_index('WIN_MARKET_ID')
    race = race.join(fav[['date', 'market_probability', 'bb_off', 'bsp', 'wap', 'y'] + HORSE]).join(
        sec[['market_probability']].rename(columns={'market_probability': 'second_p'}))
    race = race.dropna(subset=['market_probability', 'second_p'])
    race['gap'] = race.market_probability - race.second_p
    race['late_move'] = np.log(race.wap / race.bb_off)
    race['log_p'] = np.log(race.market_probability)
    race['norm_entropy'] = race.entropy / np.log(race.field)
    return race.reset_index()


FEATS = ['log_p', 'gap', 'norm_entropy', 'field', 'late_move'] + HORSE


def pick(df, score, k=3):
    return df.sort_values(['date', score], ascending=[True, False]).groupby('date').head(k)


def summary(sel, label, rng):
    r = M.bsp_return(sel.y.to_numpy(), sel.bsp.to_numpy())
    boots = [r[rng.integers(0, len(r), len(r))].mean() for _ in range(400)] if len(r) else [0]
    return dict(strategy=label, bets=len(sel), strike=round(float(sel.y.mean()), 4), roi_bsp_net=round(float(r.mean()), 4),
                roi_ci95=[round(float(np.percentile(boots, 2.5)), 4), round(float(np.percentile(boots, 97.5)), 4)],
                net_units=round(float(r.sum()), 1), max_drawdown_units=round(M.drawdown(r), 1))


def main():
    rc = races(M.national('/home/claude/bfdata'))
    X = rc[FEATS].to_numpy(float)
    tr = ((rc.date >= '2021-01-01') & (rc.date < '2025-07-01')).to_numpy()
    va = ((rc.date >= '2025-07-01') & (rc.date < '2026-01-01')).to_numpy()
    te = (rc.date >= '2026-01-01').to_numpy()
    med = np.nanmedian(X[tr], 0)
    X = np.where(np.isfinite(X), X, med)
    mu, sd = X[tr].mean(0), X[tr].std(0)
    Z = (X - mu) / sd
    y = rc.y.to_numpy()
    best = None
    for C in (0.01, 0.1, 1.0):
        m = LogisticRegression(C=C, max_iter=2000).fit(Z[tr], y[tr])
        ll = -np.mean(np.log(np.where(y[va] == 1, m.predict_proba(Z[va])[:, 1], m.predict_proba(Z[va])[:, 0])))
        if best is None or ll < best[1]:
            best = (C, ll, m)
    C, _, m = best
    market_ll = -np.mean(np.log(np.where(y[va] == 1, rc.market_probability[va], 1 - rc.market_probability[va])))
    rc['p_dom'] = m.predict_proba(Z)[:, 1]
    rc['ev'] = rc.p_dom * (rc.bb_off - 1) * (1 - M.COMMISSION) - (1 - rc.p_dom)
    t = rc[te].copy()
    rng = np.random.default_rng(11)
    report = dict(races_test=int(te.sum()), C=C, valid_logloss=dict(model=round(float(best[1]), 5), market=round(float(market_ll), 5)),
                  coefficients=dict(sorted(((f, round(float(c), 3)) for f, c in zip(FEATS, m.coef_[0])), key=lambda kv: -abs(kv[1]))))
    report['strategies'] = [summary(t, 'all favourites', rng), summary(pick(t, 'market_probability'), 'top 3 market favourites/day', rng),
                            summary(pick(t, 'p_dom'), 'top 3 dominance/day', rng), summary(pick(t, 'ev'), 'top 3 value (EV)/day', rng),
                            summary(t[t.ev > 0.02], 'any favourite with modelled EV > +2%', rng)]
    bins = pd.qcut(t.p_dom, 10)
    report['calibration_test'] = [dict(mean_p=round(float(g.p_dom.mean()), 3), market_p=round(float(g.market_probability.mean()), 3),
                                       win_rate=round(float(g.y.mean()), 3), n=len(g)) for _, g in t.groupby(bins, observed=True)]
    return report


if __name__ == '__main__':
    print(json.dumps(main(), indent=1, default=str))
