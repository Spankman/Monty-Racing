"""Form-blend development fit (pre-registration research/FORM_BLEND_PREREG_20261215.md, chunk 2).

Reads ONLY the 2020 burn-in and 2021-2023 development rows built by research/form_blend_dataset.py. The 2024+ files
are never opened here. Steps:
1. Empirical-Bayes prior strength per rate factor, fitted on 2020 burn-in (single-factor conditional logit, market
   offset, grid of prior strengths).
2. Conditional logit with market offset; slopes = global + tier + track (>=1,000 eligible development races) +
   carnival x tier, ridge toward the parent. Penalties chosen on the folds fit 2021 -> validate 2022 and
   fit 2021-22 -> validate 2023.
3. Development report (aggregates only): log-loss gain vs market, Sweet Spot and roughie selected-runner checks,
   false-favourite cutoff from out-of-fold gaps.
4. Final fit on 2021-2023 with the chosen penalties -> frozen settings JSON + SHA-256 (printed; committed by PR for
   the owner to see before the holdout is opened).
"""
import argparse
import gzip
import hashlib
import io
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from research.form_blend_segments import carnival, tier

TIERS = ['metro', 'provincial', 'country', 'remote']
RATES = {'h_win': ('h_wins', 'h_starts'), 'h_place': ('h_places', 'h_starts'),
         'dist_win': ('dist_wins', 'dist_starts'), 'dist_place': ('dist_places', 'dist_starts'),
         'trk_win': ('trk_wins', 'trk_starts'), 'trk_place': ('trk_places', 'trk_starts'),
         'j_win': ('j_wins', 'j_rides'), 't_win': ('t_wins', 't_runs'), 'jt_win': ('jt_wins', 'jt_runs'),
         'j15_win': ('j15_wins', 'j15_rides'), 't15_win': ('t15_wins', 't15_runs')}
PLACE_RATES = {'h_place', 'dist_place', 'trk_place'}
OTHER = ['debut', 'first_up', 'second_up', 'third_up', 'log_days', 'l3_win', 'l3_place', 'l3_margin',
         'margin_missing', 'weight_rel', 'horse_missing']
FEATURES = list(RATES) + OTHER
CONTINUOUS = list(RATES) + ['log_days', 'l3_win', 'l3_place', 'l3_margin', 'weight_rel']
K_GRID = [2, 5, 10, 20, 50, 100, 200]
TIER_GRID = [10.0, 100.0, 1000.0]
TRACK_GRID = [100.0, 1000.0, 10000.0]
GLOBAL_RIDGE = 1.0
TRACK_MIN_RACES = 1000
SEED, REPS = 20261215, 5000


# ---------------------------------------------------------------- data

def read(paths, decrypt):
    frames = []
    for p in paths:
        raw = open(p, 'rb').read()
        if p.endswith('.cms'):
            raw = decrypt(raw)
        frames.append(pd.read_csv(io.BytesIO(gzip.decompress(raw)), dtype={'market_id': str, 'tab': str}))
    d = pd.concat(frames, ignore_index=True)
    assert d.date.max() <= '2023-12-31', 'holdout rows must not be read in development'
    # Amendment 1 (15 Dec, before the holdout): Krok fills jockey and weight more often for placegetters, so their
    # missingness in the CURRENT race tracks the result. Keep only races where every runner has both.
    full = d.weight.notna() & d.j_rides.notna()
    d = d[full.groupby(d.market_id).transform('all')]
    d = d.sort_values(['date', 'market_id', 'tab'], kind='stable').reset_index(drop=True)
    d['tier'] = [tier(t, s) for t, s in zip(d.track, d.state)]
    d['carnival'] = [carnival(s, pd.Timestamp(x).date()) for s, x in zip(d.state, d.date)]
    return d


def priors(burn):
    """Population rate p0 and EB strength k per rate factor, from 2020 burn-in."""
    out = {}
    off, g, y = groups(burn)
    for name, (w, n) in RATES.items():
        wins, starts = burn[w].to_numpy(float), burn[n].to_numpy(float)
        ok = np.isfinite(starts) & (starts > 0)
        p0 = float(np.nansum(wins[ok]) / np.nansum(starts[ok])) if ok.any() else 0.0
        if not 0 < p0 < 1:
            out[name] = dict(p0=None, k=None)          # no burn-in information: factor contributes zero
            continue
        best = None
        for k in K_GRID:
            x = rate(wins, starts, p0, k)[:, None]
            beta, ll = fit_plain(x, off, g, y)
            if best is None or ll > best[1]:
                best = (k, ll)
        out[name] = dict(p0=round(p0, 6), k=best[0])
    return out


def rate(wins, starts, p0, k):
    if not p0:
        return np.zeros(len(starts))
    r = (np.nan_to_num(wins) + k * p0) / (np.nan_to_num(starts) + k)
    return np.where(np.isfinite(starts), np.log(r / p0), 0.0)


def design(d, pri, scale=None):
    X = pd.DataFrame(index=d.index)
    for name, (w, n) in RATES.items():
        X[name] = rate(d[w].to_numpy(float), d[n].to_numpy(float), pri[name]['p0'], pri[name]['k'])
    hm = d.horse_missing.fillna(0).astype(int)
    starts = d.h_starts.fillna(-1)
    prep = d.prep_run.fillna(0)
    X['debut'] = ((starts == 0) & (hm == 0)).astype(float)
    X['first_up'] = ((prep == 1) & (starts > 0)).astype(float)
    X['second_up'] = (prep == 2).astype(float)
    X['third_up'] = (prep == 3).astype(float)
    X['log_days'] = np.log1p(d.days_since)
    n3 = d.l3_n.replace(0, np.nan)
    X['l3_win'] = d.l3_wins / n3
    X['l3_place'] = d.l3_places / n3
    X['l3_margin'] = d.l3_margin_mean.clip(upper=15)
    X['margin_missing'] = d.l3_margin_mean.isna().astype(float)
    X['weight_rel'] = d.weight_rel.clip(-8, 8)
    X['horse_missing'] = hm.astype(float)
    if scale is None:
        scale = {c: [float(X[c].mean()), float(X[c].std() or 1.0)] for c in CONTINUOUS}
    for c in CONTINUOUS:
        X[c] = (X[c] - scale[c][0]) / scale[c][1]
    return np.nan_to_num(X[FEATURES].to_numpy(float)), scale


def groups(d):
    g = pd.factorize(d.market_id)[0]
    return np.log(d.market_prob.to_numpy(float)), g, d.y.to_numpy(float)


def softmax(eta, g):
    starts = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])     # rows are contiguous per race
    m = np.maximum.reduceat(eta, starts)
    e = np.exp(eta - m[g])
    s = np.bincount(g, weights=e)
    return e / s[g], np.log(s) + m


# ---------------------------------------------------------------- model

class Segments:
    def __init__(self, d, tracks):
        self.ti = np.array([TIERS.index(t) for t in d.tier])
        tmap = {t: i for i, t in enumerate(tracks)}
        self.tr = np.array([tmap.get(t, -1) for t in d.track])
        self.cv = d.carnival.to_numpy(bool)
        self.T = len(tracks)
        self.tier_masks = [self.ti == i for i in range(4)]
        self.carn_masks = [m & self.cv for m in self.tier_masks]
        self.track_masks = [self.tr == i for i in range(self.T)]


def unpack(theta, K, T):
    a = theta.reshape(-1, K)
    return a[0], a[1:5], a[5:9], a[9:9 + T]


def coef_rows(theta, K, seg):
    bg, dt, dc, dk = unpack(theta, K, seg.T)
    B = bg + dt[seg.ti] + dc[seg.ti] * seg.cv[:, None]
    has = seg.tr >= 0
    B[has] += dk[seg.tr[has]]
    return B


def fit(X, off, g, y, seg, lam_tier, lam_track, theta0=None):
    K = X.shape[1]
    size = (9 + seg.T) * K
    n = g.max() + 1

    def f(theta):
        bg, dt, dc, dk = unpack(theta, K, seg.T)
        B = coef_rows(theta, K, seg)
        eta = off + (X * B).sum(1)
        p, lse = softmax(eta, g)
        ll = (eta * y).sum() - lse.sum()
        pen = GLOBAL_RIDGE * (bg ** 2).sum() + lam_tier * ((dt ** 2).sum() + (dc ** 2).sum()) + lam_track * (dk ** 2).sum()
        G = (y - p)[:, None] * X
        gg = np.zeros((9 + seg.T, K))
        gg[0] = G.sum(0)
        for i in range(4):
            gg[1 + i] = G[seg.tier_masks[i]].sum(0)
            gg[5 + i] = G[seg.carn_masks[i]].sum(0)
        for i in range(seg.T):
            gg[9 + i] = G[seg.track_masks[i]].sum(0)
        grad_pen = np.vstack([2 * GLOBAL_RIDGE * bg, 2 * lam_tier * dt, 2 * lam_tier * dc, 2 * lam_track * dk])
        return (-(ll) + pen) / n, (-(gg) + grad_pen).ravel() / n

    r = minimize(f, np.zeros(size) if theta0 is None else theta0, jac=True, method='L-BFGS-B',
                 options=dict(maxiter=500))
    return r.x


def fit_plain(X, off, g, y):
    class S:
        ti = np.zeros(len(g), int); tr = -np.ones(len(g), int); cv = np.zeros(len(g), bool); T = 0
        tier_masks = [np.zeros(len(g), bool)] * 4; carn_masks = tier_masks; track_masks = []
    theta = fit(X, off, g, y, S, 1e9, 1e9)
    p, lse = softmax(off + X @ theta[:X.shape[1]], g)
    return theta, float((np.log(p) * y).sum())


def predict(theta, X, off, g, seg):
    B = coef_rows(theta, X.shape[1], seg)
    return softmax(off + (X * B).sum(1), g)[0]


# ---------------------------------------------------------------- scoring

def race_losses(d, p):
    g = pd.factorize(d.market_id)[0]
    win = d.y.to_numpy() == 1
    model = -np.log(p[win])
    market = -np.log(d.market_prob.to_numpy()[win])
    days = d.date.to_numpy()[win]
    return market - model, days, g[win]


def boot(days, gains, reps=REPS, seed=SEED):
    df = pd.DataFrame(dict(d=days, x=gains)).groupby('d').x.agg(['sum', 'count'])
    s, c = df['sum'].to_numpy(), df['count'].to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(reps, len(s)))
    means = s[idx].sum(1) / c[idx].sum(1)
    return [round(float(np.quantile(means, 0.025)), 5), round(float(np.quantile(means, 0.975)), 5)]


def selector(d, p, lo, hi):
    t = d.assign(p=p)
    band = t[(t.back >= lo) & (t.back <= hi)] if hi else t[t.back > lo]
    pick = band.loc[band.groupby('market_id').p.idxmax()]
    ret = np.where(pick.y == 1, (pick.back - 1) * 0.95, -1.0)
    return dict(races=int(len(pick)), mean_blend_p=round(float(pick.p.mean()), 4),
                mean_market_p=round(float(pick.market_prob.mean()), 4), win_rate=round(float(pick.y.mean()), 4),
                net_per_bet=round(float(ret.mean()), 4))


def favourite_gaps(d, p):
    t = d.assign(p=p)
    mn = t.groupby('market_id').back.transform('min')
    fav = t[t.back == mn]
    single = fav.groupby('market_id').tab.transform('count') == 1
    fav = fav[single & (fav.back < 3.0)]
    return (fav.p - fav.market_prob).to_numpy(), fav


def report(d, p):
    gains, days, _ = race_losses(d, p)
    out = dict(races=int(len(gains)), days=int(len(set(days))), mean_gain=round(float(gains.mean()), 5),
               ci95=boot(days, gains), sweet=selector(d, p, 4.0, 10.0), roughie=selector(d, p, 10.0, None))
    out['tiers'] = {}
    for t in TIERS:
        m = (d.tier == t).to_numpy()
        if m.any():
            gt, dt_, _ = race_losses(d[m], p[m])
            out['tiers'][t] = dict(races=int(len(gt)), mean_gain=round(float(gt.mean()), 5), ci95=boot(dt_, gt))
    return out


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--rows', required=True, help='directory with rows-2020..2023.csv.gz.cms')
    ap.add_argument('--out', default='research/form_blend_frozen.json')
    ap.add_argument('--tier-grid', default='')
    ap.add_argument('--track-grid', default='')
    a = ap.parse_args(argv)
    global TIER_GRID, TRACK_GRID
    if a.tier_grid:
        TIER_GRID = [float(x) for x in a.tier_grid.split(',')]
    if a.track_grid:
        TRACK_GRID = [float(x) for x in a.track_grid.split(',')]
    paths = [os.path.join(a.rows, f'rows-{y}.csv.gz.cms') for y in (2020, 2021, 2022, 2023)]
    decrypt, cleanup = (lambda b: b), (lambda: None)
    if any(p.endswith('.cms') for p in paths) and os.environ.get('MONTY_RECOVERY_KEY'):
        from operations.recovery_check import decryptor
        decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    try:
        shas = {os.path.basename(p): hashlib.sha256(decrypt(open(p, 'rb').read())).hexdigest() for p in paths}
        d = read(paths, decrypt)
    finally:
        cleanup()
    burn, dev = d[d.split == 'burnin'].reset_index(drop=True), d[d.split == 'development'].reset_index(drop=True)
    pri = priors(burn)
    races = dev.drop_duplicates('market_id').track.value_counts()
    tracks = sorted(races[races >= TRACK_MIN_RACES].index)
    summary = dict(priors=pri, tracks=tracks, folds={}, grid={})
    years = dev.date.str[:4]
    folds = [(['2021'], '2022'), (['2021', '2022'], '2023')]
    oof = {}
    for lt in TIER_GRID:
        for lk in TRACK_GRID:
            total = 0.0
            for train_years, val_year in folds:
                tr, va = dev[years.isin(train_years)].reset_index(drop=True), dev[years == val_year].reset_index(drop=True)
                Xtr, sc = design(tr, pri)
                Xva, _ = design(va, pri, sc)
                otr, gtr, ytr = groups(tr)
                theta = fit(Xtr, otr, gtr, ytr, Segments(tr, tracks), lt, lk)
                ova, gva, yva = groups(va)
                p = predict(theta, Xva, ova, gva, Segments(va, tracks))
                total += float(np.log(p[yva == 1]).sum())
                oof[(lt, lk, val_year)] = p
            summary['grid'][f'{lt:g}/{lk:g}'] = round(total, 2)
    lt, lk = max(((t, k) for t in TIER_GRID for k in TRACK_GRID), key=lambda tk: summary['grid'][f'{tk[0]:g}/{tk[1]:g}'])
    summary['chosen'] = dict(lambda_tier=lt, lambda_track=lk)
    gaps = []
    for _, val_year in folds:
        va = dev[years == val_year].reset_index(drop=True)
        p = oof[(lt, lk, val_year)]
        summary['folds'][val_year] = report(va, p)
        gaps.append(favourite_gaps(va, p)[0])
    gaps = np.concatenate(gaps)
    ff_cut = float(np.quantile(gaps, 0.25))
    summary['false_favourite'] = dict(oof_favourites=int(len(gaps)), q25_gap=round(ff_cut, 6),
                                      flagged_share=round(float(((gaps < 0) & (gaps <= ff_cut)).mean()), 4))
    X, sc = design(dev, pri)
    off, g, y = groups(dev)
    theta = fit(X, off, g, y, Segments(dev, tracks), lt, lk)
    K = len(FEATURES)
    bg, dt, dc, dk = unpack(theta, K, len(tracks))
    frozen = dict(schema='monty.form-blend-frozen.v1', prereg_sha256='1933a7e47a0f9d8d919ea38f991b4786ad8bb19eec525e7aafdb07b5876fa199',
                  venues_sha256='eaf02631ac3a19bf2eb35044774e8228e8cff496cdb6fe4385eeeb51cf02d831',
                  data_sha256=shas, features=FEATURES, priors=pri, scale=sc, lambda_tier=lt, lambda_track=lk,
                  global_ridge=GLOBAL_RIDGE, track_min_races=TRACK_MIN_RACES, tracks=tracks,
                  false_favourite_cutoff=round(ff_cut, 6),
                  coef={'global': dict(zip(FEATURES, np.round(bg, 6).tolist())),
                            'tier': {t: np.round(dt[i], 6).tolist() for i, t in enumerate(TIERS)},
                            'carnival_tier': {t: np.round(dc[i], 6).tolist() for i, t in enumerate(TIERS)},
                            'track': {t: np.round(dk[i], 6).tolist() for i, t in enumerate(tracks)}})
    body = (json.dumps(frozen, indent=1, sort_keys=True) + '\n').encode()
    summary['frozen_sha256'] = hashlib.sha256(body).hexdigest()
    if a.out:
        open(a.out, 'wb').write(body)
    print(json.dumps(summary, indent=1, sort_keys=True))
    print('FROZEN_JSON_BEGIN')
    print(body.decode())
    print('FROZEN_JSON_END')


if __name__ == '__main__':
    sys.exit(main())
