"""P5 architecture comparison on full QLD fields (research).

Same races/features as research/form_combinations_study.py. Benchmarks:
Betfair best back at off (exchange) and normalised SP (bookmaker).
Architectures (chronological: first 60% train, next 15% validation, last 25%
test once):
  market only
  market-offset logit (L2 on validation)          -> form adjusts the market
  form-only logit (no market input)                -> independent form model
  log-linear ensemble  p ~ market^a * form^b       -> a, b fitted on validation
  gradient boosting incl. log market, blended      (from #454, for reference)
Question: is useful independent form signal suppressed by market-offset
architectures? Compare the form-only model's own accuracy and the ensemble.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import form_combinations_study as F  # noqa: E402
from refit_full_history import softmax_by_race, fit, winner_ll, bootstrap_gain  # noqa: E402
from operations import betfair_history_enrichment as bh, connections_rides as cr  # noqa: E402


def run(benchmark):
    store = bh.load_store(Path('/home/claude/history_events.csv.gz').read_bytes())
    rides = cr.load(Path('/home/claude/rides.csv.gz').read_bytes())
    d = F.dataset('/home/claude/rqsample', store, rides, benchmark)
    feats = [c for c in d.select_dtypes('number').columns if c not in ('race', 'y', 'market', 'sp', 'market_log', 'market_rank')]
    days = sorted(d.day.unique())
    c1, c2 = days[int(len(days) * .6)], days[int(len(days) * .75)]
    tr, va, te = (d.day < c1).to_numpy(), ((d.day >= c1) & (d.day < c2)).to_numpy(), (d.day >= c2).to_numpy()
    X = d[feats].to_numpy(float)
    med = np.nanmedian(X[tr], 0); med = np.where(np.isfinite(med), med, 0)
    X = np.where(np.isfinite(X), X, med)
    sd = X[tr].std(0); sd[sd == 0] = 1
    Z = (X - X[tr].mean(0)) / sd
    y, m = d.y.to_numpy(), d.market.to_numpy()
    g = {k: pd.factorize(d.race[msk])[0] for k, msk in (('tr', tr), ('va', va), ('te', te))}
    uniform = np.ones(len(d)) / d.groupby('race').race.transform('size').to_numpy()
    out = dict(benchmark=benchmark, test_races=int(g['te'].max() + 1))

    def best_lam(base):
        best = None
        for lam in (30.0, 300.0, 3000.0, 30000.0):
            w = fit(Z[tr], base[tr], y[tr], g['tr'], lam)
            ll = winner_ll(softmax_by_race(np.log(base[va]) + Z[va] @ w, g['va']), y[va]).mean()
            best = best or (lam, ll, w)
            if ll < best[1]:
                best = (lam, ll, w)
        return best[2]
    w_off = best_lam(m)
    w_form = best_lam(uniform)
    form_logit = Z @ w_form
    form_p = {k: softmax_by_race(form_logit[msk], g[k]) for k, msk in (('va', va), ('te', te))}
    res = minimize(lambda ab: winner_ll(softmax_by_race(ab[0] * np.log(m[va]) + ab[1] * np.log(form_p['va']), g['va']), y[va]).mean(),
                   [1.0, 0.1], method='Nelder-Mead')
    a, b = res.x
    llm = winner_ll(m[te], y[te])
    models = dict(
        market_offset=softmax_by_race(np.log(m[te]) + Z[te] @ w_off, g['te']),
        form_only=form_p['te'],
        ensemble=softmax_by_race(a * np.log(m[te]) + b * np.log(form_p['te']), g['te']))
    out['market_logloss'] = round(float(llm.mean()), 5)
    out['uniform_logloss'] = round(float(winner_ll(uniform[te], y[te]).mean()), 5)
    out['ensemble_exponents'] = dict(market=round(float(a), 3), form=round(float(b), 3))
    out['models'] = {k: dict(logloss=round(float(winner_ll(p, y[te]).mean()), 5),
                             gain_vs_market=bootstrap_gain(winner_ll(p, y[te]), llm, g['te'], reps=300)) for k, p in models.items()}
    return out


if __name__ == '__main__':
    print(json.dumps([run('betfair'), run('sp')], indent=1, default=str))
