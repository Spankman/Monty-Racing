"""Priority 1 — market movement and exchange versus bookmaker (research only).

A. National exchange (Betfair ANZ files, Jan 2020 – Nov 2026). Decision point:
   the scheduled off. Available then: best back/lay at the off and the
   pre-play trading summary (weighted average, min, max, volume). Pre-play can
   run a minute or two past the scheduled off, so pre-play summaries carry a
   small look-ahead; results are labelled accordingly.
   Signals: firmed/drifted into the off (log WAP / off price), sustained vs
   temporary moves (traded range), volume, by odds band, race type and field
   size. Benchmark: normalised best back at the off. Returns at BSP with 7%
   commission on winnings (achievable without timing assumptions).

B. QLD exchange vs bookmaker (RQ guides joined to Betfair on date + horse,
   Dec 2025 – Dec 2026). Bookmaker opening, mid and starting prices vs
   Betfair best back at the off and BSP. Tests: which market predicts better;
   whether their disagreement predicts; returns from backing bookmaker
   "overs" (SP above the exchange price) at SP (no commission), which is the
   realistic test for fixed-odds betting.

Split: train < 2025-01-01, validation 2025, test 2026 (exchange); QLD by day
order 60/40. Multiple testing: Holm adjustment over all reported cells.

Run: python3 research/market_movement_study.py BF_MARKET_PKL RQ_DIR > report.json
"""
import json
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from refit_full_history import softmax_by_race, fit, winner_ll, bootstrap_gain  # noqa: E402
from beaten_fav_deep_dive import field_runs  # noqa: E402
import rq_form  # noqa: E402

COMMISSION = 0.07


def ratio_ci(w, e):
    if not e:
        return None
    return [round(max(0, (w - 1.96 * math.sqrt(w)) / e), 3), round((w + 1.96 * math.sqrt(w)) / e, 3)] if w else [0, round(3.7 / e, 3)]


def pval_ratio(w, e):
    """Two-sided Poisson-normal p-value for wins vs expected."""
    if e <= 0:
        return 1.0
    z = (w - e) / math.sqrt(e)
    return math.erfc(abs(z) / math.sqrt(2))


def cell(df, price_col, commission):
    w, e, n = int(df.y.sum()), float(df.market.sum()), len(df)
    price = df[price_col].to_numpy()
    ret = np.where(df.y == 1, 1 + (price - 1) * (1 - commission), 0).sum()
    return dict(runners=n, wins=w, ratio=round(w / e, 3) if e else None, ci95=ratio_ci(w, e), p=pval_ratio(w, e),
                roi=round(float((ret - n) / n), 3) if n else None)


def holm(cells):
    items = sorted(((v['p'], k) for k, v in cells.items()), key=lambda t: t[0])
    m = len(items)
    for i, (p, k) in enumerate(items):
        cells[k]['p_holm'] = round(min(1.0, p * (m - i)), 4)
        cells[k]['p'] = round(p, 4)
    return cells


def exchange(path):
    d = pd.read_pickle(path)
    d = d[(d.BEST_AVAIL_BACK_AT_SCHEDULED_OFF > 1) & (d.WIN_BSP > 1) & (d.WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN > 1)].copy()
    d['market'] = d.market_probability
    d['field'] = d.groupby('WIN_MARKET_ID').WIN_MARKET_ID.transform('size')
    off = d.BEST_AVAIL_BACK_AT_SCHEDULED_OFF
    d['move'] = np.log(d.WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN / off)       # >0: firmed into the off
    d['range'] = np.log(d.WIN_PREPLAY_MAX_PRICE_TAKEN / d.WIN_PREPLAY_MIN_PRICE_TAKEN)
    d['vol_share'] = d.WIN_PREPLAY_VOLUME / d.groupby('WIN_MARKET_ID').WIN_PREPLAY_VOLUME.transform('sum')
    d['band'] = pd.cut(off, [1, 3, 6, 10, 20, 1000], labels=['<$3', '$3-6', '$6-10', '$10-20', '$20+'])
    d['move_cls'] = np.select([d.move > np.log(1.2), d.move > np.log(1.05), d.move < -np.log(1.2), d.move < -np.log(1.05)],
                              ['firmed 20%+', 'firmed 5-20%', 'drifted 20%+', 'drifted 5-20%'], 'steady')
    # Sustained vs temporary: firmed overall but traded well above the off price at some point (bounced).
    d['bounce'] = (d.move > np.log(1.05)) & (d.WIN_PREPLAY_MAX_PRICE_TAKEN > d.WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN * 1.3)
    test = d.date >= '2026-01-01'
    cells = {}
    for cls, g in d[test].groupby('move_cls'):
        cells[f'move:{cls}'] = cell(g, 'WIN_BSP', COMMISSION)
    for (cls, band), g in d[test].groupby(['move_cls', 'band'], observed=True):
        if len(g) >= 300:
            cells[f'move:{cls} | {band}'] = cell(g, 'WIN_BSP', COMMISSION)
    for (cls, rt), g in d[test].groupby(['move_cls', 'RACE_TYPE']):
        if len(g) >= 500 and rt in ('Hcap', 'Mdn', 'CL1', 'CL2', '3yo', 'Grp1', 'Listed'):
            cells[f'move:{cls} | {rt}'] = cell(g, 'WIN_BSP', COMMISSION)
    for (cls, small), g in d[test].groupby(['move_cls', d[test].field <= 8]):
        cells[f'move:{cls} | {"field<=8" if small else "field>=9"}'] = cell(g, 'WIN_BSP', COMMISSION)
    g = d[test & (d.move > np.log(1.05))]
    cells['firmed then bounced 30%+ (temporary)'] = cell(g[g.bounce], 'WIN_BSP', COMMISSION)
    cells['firmed without bounce (sustained)'] = cell(g[~g.bounce], 'WIN_BSP', COMMISSION)
    # Model test: do movement features improve on the off price (chronological, test once)?
    feats = ['move', 'range', 'vol_share']
    X = d[feats].to_numpy(float)
    X = np.where(np.isfinite(X), X, 0)
    tr, va, te = (d.date < '2025-01-01').to_numpy(), ((d.date >= '2025-01-01') & (d.date < '2026-01-01')).to_numpy(), test.to_numpy()
    mu, sd = X[tr].mean(0), X[tr].std(0)
    Z = (X - mu) / sd
    y, base = d.y.to_numpy(), d.market.to_numpy()
    g_ = lambda m: pd.factorize(d.WIN_MARKET_ID[m])[0]
    w = fit(Z[tr], base[tr], y[tr], g_(tr), 1000.0)
    gte = g_(te)
    p = softmax_by_race(np.log(base[te]) + Z[te] @ w, gte)
    gain = bootstrap_gain(winner_ll(p, y[te]), winner_ll(base[te], y[te]), gte)
    bsp = d.WIN_BSP.to_numpy()[te]
    value = p * bsp > 1.05
    ret = np.where(value & (y[te] == 1), 1 + (bsp - 1) * (1 - COMMISSION), 0).sum()
    model = dict(weights=dict(zip(feats, np.round(w, 4).tolist())), test_gain_nats=gain,
                 value_bets_at_bsp=int(value.sum()), value_roi_at_bsp=round(float((ret - value.sum()) / max(value.sum(), 1)), 4),
                 note='pre-play summaries may include up to a few minutes after the scheduled off')
    return dict(test_runners=int(test.sum()), cells=holm(cells), movement_model=model)


def bookmaker(path, rq_dir):
    bf = pd.read_pickle(path)
    bf = bf[(bf.date >= '2025-11-01')]
    index = {(r.date, r.horse): (r.BEST_AVAIL_BACK_AT_SCHEDULED_OFF, r.WIN_BSP, r.market_probability)
             for r in bf.itertuples()}
    rows, rid = [], 0
    for field in field_runs(rq_dir):
        day = field[0]['day']
        hits = [index.get((day, rq_form.fold(f['runner']['name']))) for f in field]
        if any(h is None or not (h[0] > 1 and h[1] > 1) for h in hits):
            continue
        rid += 1
        sp_book = sum(1 / f['start']['sp'] for f in field)
        for f, h in zip(field, hits):
            s = f['start']
            rows.append(dict(race=rid, day=day, y=int(s['finish'] == 1), sp=s['sp'], open=s.get('open_price'),
                             bf_off=h[0], bsp=h[1], bf_p=h[2], sp_p=(1 / s['sp']) / sp_book, field=len(field)))
    d = pd.DataFrame(rows)
    days = sorted(d.day.unique())
    cut = days[int(len(days) * .6)]
    te = d.day >= cut
    g = pd.factorize(d.race[te])[0]
    y = d.y[te].to_numpy()
    out = dict(races=int(d.race.nunique()), test_races=int(g.max() + 1), split_day=cut)
    ll = lambda p: float(winner_ll(p, y).mean())
    out['test_logloss'] = dict(bookmaker_sp=round(ll(d.sp_p[te].to_numpy()), 5), betfair_off=round(ll(d.bf_p[te].to_numpy()), 5))
    # Blend fitted on train days.
    tr = ~te
    best = None
    for a in np.linspace(0, 1, 11):
        pt = softmax_by_race(a * np.log(d.bf_p[tr]) + (1 - a) * np.log(d.sp_p[tr]), pd.factorize(d.race[tr])[0])
        l = float(winner_ll(pt, d.y[tr].to_numpy()).mean())
        if best is None or l < best[1]:
            best = (a, l)
    a = best[0]
    p_blend = softmax_by_race(a * np.log(d.bf_p[te].to_numpy()) + (1 - a) * np.log(d.sp_p[te].to_numpy()), g)
    out['test_logloss']['blend'] = round(ll(p_blend), 5)
    out['blend_weight_on_exchange'] = round(float(a), 2)
    out['exchange_vs_sp_gain_nats'] = bootstrap_gain(winner_ll(d.bf_p[te].to_numpy(), y), winner_ll(d.sp_p[te].to_numpy(), y), g)
    # Bookmaker overs: SP above the exchange's best back at the off (both known at the jump).
    dt = d[te].copy()
    dt['market'] = dt.bf_p
    cells = {}
    for lo, hi in ((1.0, 1.1), (1.1, 1.25), (1.25, 1.5), (1.5, 100)):
        m = (dt.sp / dt.bf_off >= lo) & (dt.sp / dt.bf_off < hi)
        cells[f'SP/exchange {lo}-{hi}'] = cell(dt[m], 'sp', 0.0)
    m = dt.sp / dt.bf_off < 0.9
    cells['SP/exchange <0.9 (bookmaker unders)'] = cell(dt[m], 'sp', 0.0)
    for band, (lo, hi) in {'<$5': (1, 5), '$5-10': (5, 10), '$10+': (10, 1000)}.items():
        m = (dt.sp / dt.bf_off >= 1.1) & (dt.sp >= lo) & (dt.sp < hi)
        cells[f'overs >=10% | SP {band}'] = cell(dt[m], 'sp', 0.0)
    out['bookmaker_overs_vs_exchange'] = holm(cells)
    out['note'] = ('SP is the final bookmaker price; a fixed-odds bettor sees similar prices near the jump but not exactly SP. '
                   'Returns are hypothetical $1 level stakes.')
    return out


def main(path, rq_dir):
    return dict(exchange=exchange(path), qld_exchange_vs_bookmaker=bookmaker(path, rq_dir))


if __name__ == '__main__':
    print(json.dumps(main(*sys.argv[1:3]), indent=1, default=str))
