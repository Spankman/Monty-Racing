"""Research refit: V6-formula horse features on full (name-keyed) Betfair histories.

Question: now that live runners get their full retained Betfair history, would
a market-offset model fitted on full histories beat the frozen V6 weights (which
were fitted on fragmented histories) and the market, out of sample?

Data: official Betfair ANZ monthly files Jan 2020 – Nov 2026 (retained races per
betfair_history.convert; market = normalised BEST_AVAIL_BACK_AT_SCHEDULED_OFF).
Features (frozen V6 formulas, prior days only, horse = folded name):
  horse history (13), fitness (days since, resuming, quick backup), distance
  change/up/down, distance_km, log_field_size.
Not available in these files for 2020-2025 (left missing for V6, excluded from
the refit): barrier, going, class, jockey/trainer.

Split: burn-in 2020; train 2021-01-01..2025-06-30; validation 2025-07-01..
2025-12-31 (choose L2); test 2026-01-01..2026-11-30 (touched once).
Models: market; frozen V6 (same inputs, others imputed by its medians);
refit = conditional logit with log-market offset, standardised features plus
missing flags, L2 penalty.
Metrics on test: mean winner log-loss and improvement over market (with a
race-bootstrap 95% interval), calibration by probability decile, and
illustrative level-stakes returns at the scheduled-off best-back price for
"value" picks (model p x price > 1.10), 5% commission on winnings. Research
only: nothing here changes V6 or selections.

Run: python3 research/refit_full_history.py BETFAIR_DIR > report.json
"""
import json
import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import race_day  # noqa: F401,E402  (frozen monty package on the path)
import rq_form  # noqa: E402
from betfair_history import convert  # noqa: E402
from history_features import residual, statistics  # noqa: E402
from monty.model_math import probabilities  # noqa: E402

HORSE = ['observed_starts_log', 'observed_win_rate', 'observed_market_residual', 'year_starts_log', 'year_win_rate',
         'year_market_residual', 'last3_win_rate', 'last5_win_rate', 'last3_market_residual', 'last5_market_residual',
         'track_win_residual', 'distance_win_residual', 'track_distance_residual']
OTHER = ['days_since_run_log', 'resuming_60d', 'quick_backup_7d', 'distance_change_km', 'up_200m', 'down_200m',
         'distance_km', 'log_field_size']
FEATS = HORSE + OTHER


def load(src):
    frames = []
    for p in sorted(Path(src).glob('*.csv*')):
        raw = pd.read_csv(p, dtype=str, keep_default_na=False)
        d, _ = convert(raw)
        frames.append(d[['date', 'scheduled_seconds', 'WIN_MARKET_ID', 'SELECTION_NAME', 'TRACK', 'DISTANCE', 'y',
                         'market_probability', 'BEST_AVAIL_BACK_AT_SCHEDULED_OFF']])
    d = pd.concat(frames, ignore_index=True)
    d['horse'] = d.SELECTION_NAME.map(rq_form.fold)
    d['track'] = d.TRACK.str.lower().str.replace('[^a-z0-9]', '', regex=True)
    d = d[np.isfinite(d.DISTANCE)].copy()
    d['band'] = (d.DISTANCE // 400).astype(int)
    d['ordinal'] = d.date.map(lambda s: date.fromisoformat(s).toordinal())
    d = d.sort_values(['ordinal', 'scheduled_seconds', 'WIN_MARKET_ID']).reset_index(drop=True)
    return d


def build(d):
    n = len(d)
    X = np.full((n, len(FEATS)), np.nan)
    col = {f: i for i, f in enumerate(FEATS)}
    fs = d.groupby('WIN_MARKET_ID').WIN_MARKET_ID.transform('size').to_numpy(float)
    X[:, col['log_field_size']] = np.log(fs)
    X[:, col['distance_km']] = d.DISTANCE.to_numpy(float) / 1000
    o, t, b, y, mp, dist = (d.ordinal.to_numpy(), d.track.to_numpy(), d.band.to_numpy(), d.y.to_numpy(),
                            d.market_probability.to_numpy(), d.DISTANCE.to_numpy(float))
    for _, idx in d.groupby('horse', sort=False).indices.items():
        events = []  # (ordinal, y, mp, track, band, distance)
        for i in idx:  # idx is in chronological order
            day = o[i]
            prior = [e for e in events if e[0] < day]
            h = [(e[0], e[1], e[2]) for e in prior]
            n_, wr, res = statistics(h, day)
            n365, w365, res365 = statistics(h, day, 365)
            r3, r5 = h[-3:], h[-5:]
            row = X[i]
            row[0], row[1], row[2] = math.log1p(n_), wr, res
            row[3], row[4], row[5] = math.log1p(n365), w365, res365
            row[6] = (sum(e[1] for e in r3) + .3) / (len(r3) + 3)
            row[7] = (sum(e[1] for e in r5) + .5) / (len(r5) + 5)
            row[8] = sum(e[1] - e[2] for e in r3) / (len(r3) + 3)
            row[9] = sum(e[1] - e[2] for e in r5) / (len(r5) + 5)
            row[10] = residual([(e[0], e[1], e[2]) for e in prior if e[3] == t[i]], day, 3650, 3)
            row[11] = residual([(e[0], e[1], e[2]) for e in prior if e[4] == b[i]], day, 3650, 3)
            row[12] = residual([(e[0], e[1], e[2]) for e in prior if e[3] == t[i] and e[4] == b[i]], day, 3650, 3)
            if prior:
                last = prior[-1]
                days = day - last[0]
                row[col['days_since_run_log']] = math.log1p(min(days, 730))
                row[col['resuming_60d']] = float(days >= 60)
                row[col['quick_backup_7d']] = float(days <= 7)
                change = dist[i] - last[5]
                row[col['distance_change_km']] = change / 1000
                row[col['up_200m']] = float(change >= 200)
                row[col['down_200m']] = float(-change >= 200)
            events.append((day, int(y[i]), float(mp[i]), t[i], b[i], dist[i]))
    return X


def frozen_v6(X55, names55, base, ids, model):
    """monty.scoring linear branch (same maths), without the production artifact-hash check."""
    from monty.integrity import validate_model_contract
    active = validate_model_contract(model, names55)
    g = pd.factorize(ids)[0]
    finite = np.isfinite(X55)
    Xi = np.where(finite, X55, np.asarray(model['imputation_medians']))
    idx = [names55.index(n) for n in active]
    Z = np.column_stack([Xi[:, idx], (~finite[:, idx]).astype(float)])
    Z = (Z - np.asarray(model['mean'])) / np.asarray(model['scale'])
    sel = model['models'][model['selected']]
    formidx = [i for i, n in enumerate(model['numeric_feature_names']) if n != 'log_market_probability']
    return probabilities(np.log(base) + Z[:, formidx] @ np.array(sel['weights']), g)


def softmax_by_race(logit, g):
    m = np.full(g.max() + 1, -np.inf)
    np.maximum.at(m, g, logit)
    e = np.exp(logit - m[g])
    return e / np.bincount(g, weights=e)[g]


def fit(Z, base, y, g, lam):
    off = np.log(base)

    def loss(w):
        p = softmax_by_race(off + Z @ w, g)
        ll = -np.sum(np.log(p[y == 1]))
        grad = -(Z[y == 1].sum(0) - (p[:, None] * Z).sum(0))
        return ll + lam * w @ w, grad + 2 * lam * w
    res = minimize(loss, np.zeros(Z.shape[1]), jac=True, method='L-BFGS-B', options=dict(maxiter=500))
    return res.x


def design(X, med, mean=None, sd=None):
    miss = ~np.isfinite(X)
    Xi = np.where(miss, med, X)
    flags = miss[:, [FEATS.index(f) for f in OTHER[:6]]].astype(float)  # fitness flags
    Z = np.column_stack([Xi, flags])
    if mean is None:
        mean, sd = Z.mean(0), Z.std(0)
        sd[sd == 0] = 1
    return (Z - mean) / sd, mean, sd


def winner_ll(p, y):
    return -np.log(p[y == 1])


def evaluate(name, p, d, y, g):
    ll = winner_ll(p, y)
    price = d.BEST_AVAIL_BACK_AT_SCHEDULED_OFF.to_numpy()
    value = p * price > 1.10
    stake = value.sum()
    ret = np.sum(np.where(value & (y == 1), 1 + (price - 1) * 0.95, 0))
    return dict(model=name, races=int(g.max() + 1), mean_winner_logloss=round(float(ll.mean()), 5),
                value_bets=int(stake), value_strike=round(float((value & (y == 1)).sum() / max(stake, 1)), 4),
                value_roi=round(float((ret - stake) / max(stake, 1)), 4))


def bootstrap_gain(ll_model, ll_market, races, reps=400, seed=7):
    rng = np.random.default_rng(seed)
    diff = ll_market - ll_model  # per race (one winner per race)
    k = len(diff)
    draws = [diff[rng.integers(0, k, k)].mean() for _ in range(reps)]
    return round(float(diff.mean()), 5), [round(float(np.percentile(draws, 2.5)), 5), round(float(np.percentile(draws, 97.5)), 5)]


def calibration(p, y):
    edges = np.quantile(p, np.linspace(0, 1, 11))
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p <= hi)
        out.append(dict(mean_p=round(float(p[m].mean()), 4), win_rate=round(float(y[m].mean()), 4), n=int(m.sum())))
    return out


def main(src):
    cache = Path('/tmp/refit_cache.pkl')
    if cache.exists():
        d, X = pd.read_pickle(cache)
    else:
        d = load(src)
        X = build(d)
        pd.to_pickle((d, X), cache)
    y = d.y.to_numpy()
    when = d.date
    train = (when >= '2021-01-01') & (when < '2025-07-01')
    valid = (when >= '2025-07-01') & (when < '2026-01-01')
    test = when >= '2026-01-01'
    med = np.nanmedian(X[train.to_numpy()], axis=0)
    Ztr, mean, sd = design(X[train.to_numpy()], med)
    gtr = pd.factorize(d.WIN_MARKET_ID[train])[0]
    btr = d.market_probability[train].to_numpy()
    best, report = None, dict(rows=dict(train=int(train.sum()), valid=int(valid.sum()), test=int(test.sum())))
    Zva, _, _ = design(X[valid.to_numpy()], med, mean, sd)
    gva = pd.factorize(d.WIN_MARKET_ID[valid])[0]
    bva, yva = d.market_probability[valid].to_numpy(), y[valid.to_numpy()]
    lams = {}
    for lam in (10.0, 100.0, 1000.0, 10000.0):
        w = fit(Ztr, btr, y[train.to_numpy()], gtr, lam)
        ll = winner_ll(softmax_by_race(np.log(bva) + Zva @ w, gva), yva).mean()
        lams[lam] = float(ll)
        if best is None or ll < best[1]:
            best = (lam, ll, w)
    report['validation_logloss_by_l2'] = {str(k): round(v, 5) for k, v in lams.items()}
    report['validation_market_logloss'] = round(float(winner_ll(bva, yva).mean()), 5)
    lam, _, w = best
    names = FEATS + [f + '_missing' for f in OTHER[:6]]
    report['chosen_l2'] = lam
    report['refit_weights_per_sd'] = {n: round(float(x), 4) for n, x in sorted(zip(names, w), key=lambda z: -abs(z[1]))}
    # Test (touched once).
    dt = d[test].reset_index(drop=True)
    Xt = X[test.to_numpy()]
    gt = pd.factorize(dt.WIN_MARKET_ID)[0]
    bt, yt = dt.market_probability.to_numpy(), y[test.to_numpy()]
    Zt, _, _ = design(Xt, med, mean, sd)
    p_refit = softmax_by_race(np.log(bt) + Zt @ w, gt)
    model = json.loads((Path(race_day.ROOT) / 'results/frozen_model.json').read_text())
    names55 = model['input_feature_names']
    X55 = np.full((len(dt), len(names55)), np.nan)
    for f in FEATS:
        X55[:, names55.index(f)] = Xt[:, FEATS.index(f)]
    X55[:, names55.index('log_market_probability')] = np.log(bt)
    p_v6 = frozen_v6(X55, names55, bt, dt.WIN_MARKET_ID.to_numpy(), model)
    ll_market = winner_ll(bt, yt)
    report['test'] = [evaluate('market', bt, dt, yt, gt), evaluate('frozen V6 (same inputs)', p_v6, dt, yt, gt),
                      evaluate('refit on full histories', p_refit, dt, yt, gt)]
    report['test_gain_vs_market_nats_per_race'] = dict(
        frozen_v6=bootstrap_gain(winner_ll(p_v6, yt), ll_market, gt),
        refit=bootstrap_gain(winner_ll(p_refit, yt), ll_market, gt))
    half = dt.date < '2026-06-01'
    report['test_refit_gain_by_half'] = dict(
        jan_may=round(float((ll_market[half[yt == 1].to_numpy()] - winner_ll(p_refit, yt)[half[yt == 1].to_numpy()]).mean()), 5),
        jun_nov=round(float((ll_market[~half[yt == 1].to_numpy()] - winner_ll(p_refit, yt)[~half[yt == 1].to_numpy()]).mean()), 5))
    report['test_calibration_refit'] = calibration(p_refit, yt)
    return report


if __name__ == '__main__':
    print(json.dumps(main(sys.argv[1]), indent=1))
