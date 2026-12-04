"""Priorities 2, 3 and 5 — Best Bet Dominance Index, Ruffy Score, architectures.

Data: complete QLD races (RQ guides, 12 months) with full pre-race features
(research/form_combinations_study.dataset), bookmaker SP and Betfair best back
at the off / BSP where every runner matched. Decision point: the jump.
Prices: bookmaker SP (fixed-odds proxy, no commission) and BSP (7% commission).
Frozen V6 probabilities use the frozen linear maths on the inputs available
here (missing inputs imputed by V6's medians) with the bookmaker market.

P2: each day choose the 3 races with the strongest candidate under a metric,
    back that runner to win. Metrics: market favourite probability (benchmark),
    frozen V6 top probability (policy proxy), gap to second (market and V6),
    favourite-longshot corrected probability, and a dominance index
    (top probability x (1 - field competitiveness)).
P3: $10+ runners (SP). Single factors and pairwise interactions; wins vs
    market expectation, ROI at SP, Holm-adjusted. Plus a market-offset model
    trained only on $10+ runners (first 60% of days), tested on the rest.
P5: form-only logistic model (no market) blended log-linearly with the
    market (blend chosen on validation) vs market-offset logit and market.
All selection strategies are reported for the whole year and for the last
40% of days separately (the earlier period was examined in #454).

Run: python3 research/targeted_models_study.py QLD_FULL_PKL > report.json
"""
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from refit_full_history import softmax_by_race, fit, winner_ll, bootstrap_gain, frozen_v6  # noqa: E402
from market_movement_study import ratio_ci, pval_ratio, holm  # noqa: E402
import race_day  # noqa: E402

COMMISSION = 0.07


def drawdown(returns):
    eq = np.cumsum(returns)
    peak = np.maximum.accumulate(np.concatenate([[0], eq]))[1:]
    return round(float((peak - eq).max()), 2) if len(eq) else 0.0


def strategy(d, score_col, pick_col, k=3):
    """Per day: top-k races by score_col; back the runner with the highest pick_col in each."""
    picks = d.loc[d.groupby('race')[pick_col].idxmax()]
    picks = picks.assign(s=picks[score_col]).sort_values(['day', 's'], ascending=[True, False]).groupby('day').head(k)
    out = {}
    for label, price, comm in (('SP', 'sp', 0.0), ('BSP', 'bsp', COMMISSION)):
        p = picks[picks[price].notna()]
        r = np.where(p.y == 1, (p[price] - 1) * (1 - comm), -1.0)
        out[label] = dict(bets=len(p), strike=round(float(p.y.mean()), 3), roi=round(float(r.mean()), 3),
                          net=round(float(r.sum()), 1), max_drawdown=drawdown(r),
                          mean_model_p=round(float(p[pick_col].mean()), 3) if pick_col.endswith('_p') else None)
    return out


def main(path):
    d = pd.read_pickle(path)
    d['field'] = d.groupby('race').race.transform('size')
    days = sorted(d.day.unique())
    cut_valid, cut_test = days[int(len(days) * .45)], days[int(len(days) * .6)]
    tr, va, te = d.day < cut_valid, (d.day >= cut_valid) & (d.day < cut_test), d.day >= cut_test
    feats = [c for c in d.columns if c not in ('race', 'day', 'y', 'market', 'sp', 'horse', 'open', 'bf_off', 'bsp',
                                                'bf_p', 'place', 'PLACE_BSP', 'field', 'market_log', 'market_rank')]
    # Frozen V6 on available inputs.
    model = json.loads((Path(race_day.ROOT) / 'results/frozen_model.json').read_text())
    names = model['input_feature_names']
    X55 = np.full((len(d), len(names)), np.nan)
    for f in feats:
        if f in names:
            X55[:, names.index(f)] = d[f].to_numpy(float)
    X55[:, names.index('log_market_probability')] = np.log(d.market)
    d['v6_p'] = frozen_v6(X55, names, d.market.to_numpy(), d.race.to_numpy(), model)
    # Favourite-longshot correction fitted on training days.
    g_tr = pd.factorize(d.race[tr])[0]
    lm = np.log(d.market.to_numpy())
    z = ((lm - lm[tr].mean()) / lm[tr].std())[:, None]
    w_fl = fit(z[tr.to_numpy()], d.market[tr].to_numpy(), d.y[tr].to_numpy(), g_tr, 100.0)
    d['fl_p'] = softmax_by_race(lm + z @ w_fl, pd.factorize(d.race)[0])
    d['mkt_p'] = d.market
    for col in ('mkt_p', 'v6_p', 'fl_p'):
        top2 = d.groupby('race')[col].transform(lambda s: s.nlargest(2).iloc[-1] if len(s) > 1 else 0)
        d[col + '_gap'] = d.groupby('race')[col].transform('max') - top2
        hhi = d.groupby('race')[col].transform(lambda s: (s ** 2).sum())
        d[col + '_dom'] = d.groupby('race')[col].transform('max') * hhi  # concentrated fields score higher
    rep = dict(races=int(d.race.nunique()), split=dict(valid_from=cut_valid, test_from=cut_test),
               fl_weight=round(float(w_fl[0]), 4))
    strategies = {
        'market favourite (benchmark)': ('mkt_p', 'mkt_p'),
        'frozen V6 top probability (policy proxy)': ('v6_p', 'v6_p'),
        'market gap to 2nd': ('mkt_p_gap', 'mkt_p'),
        'V6 gap to 2nd': ('v6_p_gap', 'v6_p'),
        'favourite-longshot corrected': ('fl_p', 'fl_p'),
        'dominance index (market)': ('mkt_p_dom', 'mkt_p'),
        'dominance index (V6)': ('v6_p_dom', 'v6_p'),
    }
    rep['p2_best_bets'] = {name: dict(all_days=strategy(d, *cols), test_days=strategy(d[te], *cols))
                           for name, cols in strategies.items()}
    # P3 Ruffy: $10+ at SP.
    r = d[d.sp >= 10].copy()
    flags = {
        'beaten fav stepping up': r.beaten_fav_step_up == 1,
        'last start favourite': r.last_fav == 1,
        'beaten <2L last start': r.last_margin < 2,
        'placed last start': r.last_finish <= 3,
        'last start winner': r.last_won == 1,
        'class drop (prize down 25%+)': r.prize_change_log <= math.log(.75),
        'distance up 200m+': r.up_200m == 1,
        'distance down 200m+': r.down_200m == 1,
        'resuming 60d+': r.resuming_60d == 1,
        'backing up <=7d': r.quick_backup_7d == 1,
        'jockey changed': r.jockey_changed == 1,
        'blinkers on': r.blinkers == 1,
        'gelding': r.gelding == 1,
        'jockey 90d form positive': r.jockey_90d_residual > 0.01,
        'trainer 90d form positive': r.trainer_90d_residual > 0.01,
        'jockey-trainer combo positive': r.jockey_trainer_residual > 0.01,
        'inside 3 barriers': r.inside_three == 1,
        'weight drop 2kg+': r.weight_change <= -2,
        'firmed from opening 20%+': r.open / r.sp >= 1.2,
        'drifted from opening 20%+': r.sp / r.open >= 1.2,
        'shorter at exchange than SP (bf_off < SP)': r.bf_off < r.sp * 0.9,
    }
    flags = {k: v.fillna(False) for k, v in flags.items()}
    r['market_e'] = r.market

    def cell(mask):
        g = r[mask]
        w, e, n = int(g.y.sum()), float(g.market_e.sum()), len(g)
        roi = float(np.where(g.y == 1, g.sp - 1, -1).mean()) if n else None
        return dict(runners=n, wins=w, ratio=round(w / e, 3) if e else None, ci95=ratio_ci(w, e), p=pval_ratio(w, e),
                    roi_sp=round(roi, 3) if roi is not None else None)
    cells = {'all $10+': cell(pd.Series(True, index=r.index))}
    for k, m in flags.items():
        if m.sum() >= 100:
            cells[k] = cell(m)
    for (a, ma), (b, mb) in itertools.combinations(flags.items(), 2):
        m = ma & mb
        if m.sum() >= 150:
            cells[f'{a} + {b}'] = cell(m)
    cells = holm(cells)
    rep['p3_ruffy_cells_top'] = dict(sorted(cells.items(), key=lambda kv: -(kv[1]['ratio'] or 0))[:12])
    rep['p3_ruffy_cells_significant_after_holm'] = {k: v for k, v in cells.items() if v['p_holm'] < 0.05}
    rep['p3_ruffy_tests'] = len(cells)
    # Ruffy model trained on $10+ runners only.
    X = r[feats].to_numpy(float)
    med = np.nanmedian(X[(r.day < cut_test).to_numpy()], 0)
    med = np.where(np.isfinite(med), med, 0)
    X = np.where(np.isfinite(X), X, med)
    trm = (r.day < cut_test).to_numpy()
    mu, sd = X[trm].mean(0), X[trm].std(0)
    sd[sd == 0] = 1
    Z = np.nan_to_num((X - mu) / sd)
    # Conditional model within each race's $10+ group (share of market among roughies), fitted on
    # races a roughie won (the conditional likelihood is only defined there).
    r['share'] = r.market / r.groupby('race').market.transform('sum')
    gr = pd.factorize(r.race)[0]
    has_winner = r.groupby('race').y.transform('sum') > 0
    fm = trm & has_winner.to_numpy()
    w = fit(Z[fm], r.share.to_numpy()[fm], r.y.to_numpy()[fm], pd.factorize(r.race[fm])[0], 300.0)
    q = softmax_by_race(np.log(r.share.to_numpy()) + Z @ w, gr)
    r['ruffy_q'] = q
    tem = (~trm)
    rr = r[tem]
    picks_model = rr.loc[rr.groupby('day').ruffy_q.idxmax()]
    picks_short = rr.loc[rr.groupby('day').share.idxmax()]
    def roi(p):
        x = np.where(p.y == 1, p.sp - 1, -1.0)
        return dict(bets=len(p), strike=round(float(p.y.mean()), 3), roi=round(float(x.mean()), 3), max_drawdown=drawdown(x))
    m_rr = has_winner[tem].to_numpy()
    rep['p3_ruffy_model'] = dict(
        test_gain_within_roughies_nats=bootstrap_gain(
            winner_ll(rr.ruffy_q.to_numpy()[m_rr], rr.y.to_numpy()[m_rr]),
            winner_ll(rr.share.to_numpy()[m_rr], rr.y.to_numpy()[m_rr]), pd.factorize(rr.race[m_rr])[0]),
        best_per_day_by_model=roi(picks_model), shortest_roughie_per_day=roi(picks_short),
        top_weights=dict(sorted(zip(feats, np.round(w, 4).tolist()), key=lambda t: -abs(t[1]))[:8]))
    # P5: form-only model blended with market.
    Xf = d[feats].to_numpy(float)
    medf = np.nanmedian(Xf[tr.to_numpy()], 0)
    medf = np.where(np.isfinite(medf), medf, 0)
    Xf = np.where(np.isfinite(Xf), Xf, medf)
    muf, sdf = Xf[tr.to_numpy()].mean(0), Xf[tr.to_numpy()].std(0)
    sdf[sdf == 0] = 1
    Zf = (Xf - muf) / sdf
    uniform = 1.0 / d.field.to_numpy()
    gall = pd.factorize(d.race)[0]
    wf = fit(Zf[tr.to_numpy()], uniform[tr.to_numpy()], d.y.to_numpy()[tr.to_numpy()], g_tr, 300.0)
    form_p = softmax_by_race(np.log(uniform) + Zf @ wf, gall)
    best = None
    vam = va.to_numpy()
    for a in np.linspace(0, 0.5, 11):
        p = softmax_by_race((1 - a) * lm + a * np.log(form_p), gall)
        l = float(winner_ll(p[vam], d.y.to_numpy()[vam]).mean())
        if best is None or l < best[1]:
            best = (a, l)
    a = best[0]
    tem_all = te.to_numpy()
    p_blend = softmax_by_race((1 - a) * lm + a * np.log(form_p), gall)
    gte = pd.factorize(d.race[te])[0]
    yte = d.y.to_numpy()[tem_all]
    llm = winner_ll(d.market.to_numpy()[tem_all], yte)
    rep['p5_architectures'] = dict(
        form_only_vs_uniform_gain=bootstrap_gain(winner_ll(form_p[tem_all], yte), winner_ll(uniform[tem_all], yte), gte),
        form_only_vs_market_gain=bootstrap_gain(winner_ll(form_p[tem_all], yte), llm, gte),
        blend_weight_on_form=round(float(a), 2),
        blend_vs_market_gain=bootstrap_gain(winner_ll(p_blend[tem_all], yte), llm, gte),
        frozen_v6_vs_market_gain=bootstrap_gain(winner_ll(d.v6_p.to_numpy()[tem_all], yte), llm, gte),
        favourite_longshot_vs_market_gain=bootstrap_gain(winner_ll(d.fl_p.to_numpy()[tem_all], yte), llm, gte),
        note='market = bookmaker SP normalised; logit/boosting results in #454')
    return rep


if __name__ == '__main__':
    print(json.dumps(main(sys.argv[1]), indent=1, default=str))
