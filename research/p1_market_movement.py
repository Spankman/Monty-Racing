"""P1 market-movement intelligence (research).

Decision point: scheduled off. Usable inputs are prices published before it:
best back at scheduled off (the benchmark market), and the pre-play weighted
average / min / max / last traded prices. BSP is only used as the price a bet
is settled at (BSP bets are placed before the off), with 5% commission.
The monthly files have no intraday timestamps, so 60/30/10/5/1-minute
decision points cannot be tested from history (prospective collection needed).

Train 2021-01..2025-06, validation 2025-07..12, test 2026-01..11 (national).
QLD exchange-vs-bookmaker: RQ starting price joined on date + horse; last 40%
of days tested.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import market_lab as M  # noqa: E402
from refit_full_history import softmax_by_race, fit, winner_ll, bootstrap_gain  # noqa: E402


def offset_gain(df, feats, base_col, train, test, lam=100.0):
    X = df[feats].to_numpy(float)
    X = np.where(np.isfinite(X), X, np.nanmedian(X[train], axis=0))
    mu, sd = X[train].mean(0), X[train].std(0)
    sd[sd == 0] = 1
    Z = (X - mu) / sd
    base, y = df[base_col].to_numpy(), df.y.to_numpy()
    gtr, gte = pd.factorize(df.WIN_MARKET_ID[train])[0], pd.factorize(df.WIN_MARKET_ID[test])[0]
    w = fit(Z[train], base[train], y[train], gtr, lam)
    p = softmax_by_race(np.log(base[test]) + Z[test] @ w, gte)
    gain, ci = bootstrap_gain(winner_ll(p, y[test]), winner_ll(base[test], y[test]), gte, reps=200)
    return dict(features=feats, weights=[round(float(v), 4) for v in w], gain_nats_per_race=gain, ci95=ci), p


def subgroup(df, mask, label):
    s = df[mask]
    w, e, n = int(s.y.sum()), float(s.mp.sum()), len(s)
    r = M.bsp_return(s.y.to_numpy(), s.bsp.to_numpy())
    ci = [round(max(0, (w - 1.96 * math.sqrt(w)) / e), 3), round((w + 1.96 * math.sqrt(w)) / e, 3)] if w else None
    return dict(group=label, runners=n, wins=w, ratio_vs_market=round(w / e, 3) if e else None, ci95=ci,
                roi_bsp_net=round(float(r.mean()), 4) if n else None, drawdown_units=round(M.drawdown(r), 1))


def main():
    lab = M.national('/home/claude/bfdata')
    lab = lab[np.isfinite(lab.bsp) & np.isfinite(lab.wap) & (lab.bb_off > 1)].copy()
    lab['mp'] = lab.market_probability
    lab['late_move'] = np.log(lab.wap / lab.bb_off)             # >0: shorter at the off than on average (late support)
    lab['range_log'] = np.log(lab.pmax / lab.pmin)               # volatility
    lab['dip'] = np.log(lab.bb_off / lab.pmin)                   # how far it had firmed before drifting back
    lab['odds_band'] = pd.cut(lab.bb_off, [1, 3, 6, 10, 21, 1e9], labels=['<$3', '$3-6', '$6-10', '$10-21', '$21+'])
    test = (lab.date >= '2026-01-01').to_numpy()
    train = ((lab.date >= '2021-01-01') & (lab.date < '2025-07-01')).to_numpy()
    report = dict(national_runners=int(len(lab)), test_races=int(lab[test].WIN_MARKET_ID.nunique()))
    report['models'] = [offset_gain(lab, f, 'mp', train, test)[0] for f in
                        (['late_move'], ['late_move', 'range_log', 'dip'])]
    t = lab[test]
    groups = []
    sustained = t.bb_off <= 0.8 * t.wap
    drifted = t.bb_off >= 1.25 * t.wap
    false_firm = (t.pmin <= 0.75 * t.bb_off) & ~sustained
    groups.append(subgroup(t, sustained.to_numpy(), 'sustained late firmer (off price <=0.8x average)'))
    groups.append(subgroup(t, drifted.to_numpy(), 'late drifter (off price >=1.25x average)'))
    groups.append(subgroup(t, false_firm.to_numpy(), 'false firmer (traded 25%+ shorter, then drifted back)'))
    for band in t.odds_band.cat.categories:
        b = (t.odds_band == band).to_numpy()
        groups.append(subgroup(t, b & sustained.to_numpy(), f'sustained firmer {band}'))
        groups.append(subgroup(t, b & drifted.to_numpy(), f'late drifter {band}'))
    for size, m in (('field <=8', t.field <= 8), ('field 9-12', (t.field > 8) & (t.field <= 12)), ('field 13+', t.field > 12)):
        groups.append(subgroup(t, (m & sustained).to_numpy(), f'sustained firmer, {size}'))
    groups.append(subgroup(t, np.ones(len(t), bool), 'all runners (baseline)'))
    groups.append(subgroup(t, (t.groupby('WIN_MARKET_ID').bb_off.rank(method='first') == 1).to_numpy(), 'exchange favourite'))
    report['national_test_groups'] = groups
    report['note_multiple_testing'] = f'{len(groups)} subgroups tested; treat any single interval near 1 as chance (Bonferroni 95% needs ~{1.96 + 0.5 * math.log(len(groups)):.1f} sd).'

    # Exchange vs bookmaker (QLD): who is right when they disagree?
    q = M.qld_bookmaker('/home/claude/rqsample')
    j = lab.merge(q, on=['date', 'horse'], how='inner')
    full = j.groupby('WIN_MARKET_ID').horse.transform('size') == j.field
    j = j[full].copy()
    j['sp_p'] = (1 / j.sp) / j.groupby('WIN_MARKET_ID').sp.transform(lambda s: (1 / s).sum())
    j['ex_vs_book'] = np.log(j.mp / j.sp_p)                      # >0: exchange rates it higher than bookmakers
    days = sorted(j.date.unique())
    cut = days[int(len(days) * .6)]
    jtr, jte = (j.date < cut).to_numpy(), (j.date >= cut).to_numpy()
    q_report = dict(races=int(j.WIN_MARKET_ID.nunique()), test_races=int(j[jte].WIN_MARKET_ID.nunique()))
    q_report['exchange_adds_to_bookmaker'] = offset_gain(j, ['ex_vs_book'], 'sp_p', jtr, jte)[0]
    q_report['bookmaker_adds_to_exchange'] = offset_gain(j, ['ex_vs_book'], 'mp', jtr, jte)[0]
    q_report['bookmaker_logloss'] = round(float(winner_ll(j.sp_p.to_numpy()[jte], j.y.to_numpy()[jte]).mean()), 5)
    q_report['exchange_logloss'] = round(float(winner_ll(j.mp.to_numpy()[jte], j.y.to_numpy()[jte]).mean()), 5)
    jt = j[jte].copy()
    jt['mp_sp'] = jt.sp_p  # for subgroup ratio vs bookmaker market
    out = []
    for label, m in (('exchange rates 25%+ higher than bookmakers', jt.ex_vs_book >= math.log(1.25)),
                     ('exchange rates 25%+ lower than bookmakers', jt.ex_vs_book <= -math.log(1.25)),
                     ('agree within 25%', jt.ex_vs_book.abs() < math.log(1.25))):
        s = jt[m.to_numpy()]
        w = int(s.y.sum())
        out.append(dict(group=label, runners=len(s), wins=w,
                        ratio_vs_bookmaker=round(w / s.sp_p.sum(), 3), ratio_vs_exchange=round(w / s.mp.sum(), 3),
                        roi_at_sp=round(float((np.where(s.y == 1, s.sp - 1, -1)).mean()), 4),
                        roi_at_bsp_net=round(float(M.bsp_return(s.y.to_numpy(), s.bsp.to_numpy()).mean()), 4)))
    q_report['disagreement_groups'] = out
    report['qld_exchange_vs_bookmaker'] = q_report
    return report


if __name__ == '__main__':
    print(json.dumps(main(), indent=1, default=str))
