"""Form-factor combinations: does anything beat the market on full fields?

Races: every complete QLD race in 12 months of official RQ race-day guides
(Dec 2025 – Dec 2026). The republished guide gives each runner's race-day
start (barrier, rider, weight, going, class, prize) and up to four earlier
starts. Market: Betfair best back at scheduled off (normalised), joined on
(date, horse); races where any runner is unmatched are dropped. SP is not used
as the market.

Features (all known before the race):
  race/runner: barrier, barrier fraction, inside three, outside, field size,
    distance, weight, weight change, going category, BM class, prize (log),
    prize change vs last start, blinkers, gelding
  last start(s) from the guide: days since, resuming, backup, distance change,
    up/down 200 m, last finish, beaten margin, last-start favourite, beaten
    favourite stepping up, preparation run number, last-start SP rank proxy
  Betfair horse history (13 V6 inputs, name-keyed)
  connections (ride table, prior rides only): jockey/trainer year and 90-day
    residuals, jockey-trainer residual, jockey changed
Models (chronological split, test touched once):
  market; conditional logit with log-market offset (L2 chosen on validation);
  gradient boosting on features + log market, renormalised per race and
  blended with the market (blend chosen on validation).
Reports winner log-loss gain vs market with race-bootstrap intervals and the
top features. Research only.

Run: python3 research/form_combinations_study.py RQ_DIR BETFAIR_STORE RIDES [betfair|sp] > report.json
(sp: benchmark against normalised starting prices, the bookmaker market)
"""
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from beaten_fav_deep_dive import field_runs  # noqa: E402
from refit_full_history import softmax_by_race, fit, winner_ll, bootstrap_gain  # noqa: E402
from operations import betfair_history_enrichment as bh  # noqa: E402
from operations import connections_rides as cr  # noqa: E402
import rq_form  # noqa: E402
from monty.normalization import condition  # noqa: E402

GOINGS = ['good', 'soft', 'heavy', 'synthetic']


def runner_features(f, field_size, store, rides):
    day = date.fromisoformat(f['day'])
    s, race, prior = f['start'], f['race'], f['prior']
    x = {}
    b = s.get('barrier')
    if b:
        x.update(barrier=b, barrier_fraction=b / field_size, inside_three=float(b <= 3),
                 outside_barrier=float(b > field_size * .75), barrier_x_distance=b / field_size * race['distance_m'] / 1000)
    x.update(log_field_size=math.log(field_size), distance_km=race['distance_m'] / 1000)
    if s.get('weight'):
        x['weight'] = s['weight']
    g = condition(s.get('going'))
    for k in GOINGS:
        x['going_' + k] = float(g == k)
    bm = rq_form.numeric_class(race['class_text'])
    if math.isfinite(bm):
        x['benchmark_class'] = bm
    if s.get('prize'):
        x['log_prize'] = math.log(s['prize'])
    x['blinkers'] = float('BL' in (f['runner'].get('gear') or ''))
    x['gelding'] = float(f['runner'].get('sex') == 'G') if f['runner'].get('sex') else np.nan
    if prior:
        last = prior[-1]
        days = (day - date.fromisoformat(last['date'])).days
        x.update(days_since_run_log=math.log1p(min(days, 730)), resuming_60d=float(days >= 60),
                 quick_backup_7d=float(days <= 7))
        change = race['distance_m'] - last['distance_m']
        x.update(distance_change_km=change / 1000, up_200m=float(change >= 200), down_200m=float(change <= -200))
        if last.get('finish'):
            x['last_finish'] = min(last['finish'], 10)
            x['last_won'] = float(last['finish'] == 1)
        if last.get('margin') is not None:
            x['last_margin'] = min(last['margin'], 15)
        if last.get('sp'):
            x['last_sp_log'] = math.log(last['sp'])
            x['last_fav'] = float(bool(last.get('was_fav')))
            x['beaten_fav_step_up'] = float(bool(last.get('was_fav')) and last.get('finish') != 1 and change >= 200)
        if s.get('weight') and last.get('weight'):
            x['weight_change'] = s['weight'] - last['weight']
        if s.get('prize') and last.get('prize'):
            x['prize_change_log'] = math.log(s['prize'] / last['prize'])
        if s.get('jockey') and last.get('jockey'):
            x['jockey_changed'] = float(cr.key(s['jockey']) != cr.key(last['jockey']))
        dates = [date.fromisoformat(p['date']) for p in prior] + [day]
        run = 1
        for a, c in zip(reversed(dates[:-1]), reversed(dates[1:])):
            if (c - a).days >= 60:
                break
            run += 1
        x['prep_run'] = min(run, 5)
    history = store.get(rq_form.fold(f['runner']['name']))
    if history is not None:
        x.update(bh.features(day, history, '', race['distance_m']))
        for k in ('track_win_residual', 'track_distance_residual'):
            x.pop(k, None)  # venue codes are not Betfair track names here
    x.update(cr.features(day, rides, s.get('jockey'), f['runner'].get('trainer')))
    return x


def dataset(rq_dir, store, rides, benchmark='betfair'):
    index = {(o, h): mp for h, ev in store.items() for o, _, _, _, mp in ev}
    rows = []
    race_id = 0
    for field in field_runs(rq_dir):
        o = date.fromisoformat(field[0]['day']).toordinal()
        mps = [index.get((o, rq_form.fold(f['runner']['name']))) for f in field]
        if benchmark == 'sp':  # starting price (bookmaker market, like the TAB fixed odds Monty bets into)
            mps = [1 / f['start']['sp'] for f in field]
        if any(m is None for m in mps):
            continue
        total = sum(mps)
        race_id += 1
        for f, m in zip(field, mps):
            x = runner_features(f, len(field), store, rides)
            x.update(race=race_id, day=f['day'], y=int(f['start']['finish'] == 1), market=m / total, sp=f['start']['sp'],
                     horse=rq_form.fold(f['runner']['name']), open=f['start'].get('open_price'))
            # Market shape (lets a model learn favourite-longshot bias): own probability and rank.
            x['market_log'] = math.log(m / total)
            x['market_rank'] = 1 + sum(1 for other in mps if other > m)
            rows.append(x)
    return pd.DataFrame(rows)


def main(rq_dir, store_path, rides_path, benchmark='betfair'):
    store = bh.load_store(Path(store_path).read_bytes())
    rides = cr.load(Path(rides_path).read_bytes())
    d = dataset(rq_dir, store, rides, benchmark)
    feats = [c for c in d.columns if c not in ('race', 'day', 'y', 'market', 'sp', 'horse', 'open')]
    days = sorted(d.day.unique())
    cut_valid, cut_test = days[int(len(days) * .55)], days[int(len(days) * .75)]
    tr, va, te = d.day < cut_valid, (d.day >= cut_valid) & (d.day < cut_test), d.day >= cut_test
    X = d[feats].to_numpy(float)
    med = np.nanmedian(X[tr.to_numpy()], axis=0)
    med = np.where(np.isfinite(med), med, 0)
    miss = ~np.isfinite(X)
    keep_flags = [i for i in range(len(feats)) if 0.02 < miss[tr.to_numpy(), i].mean() < 0.98]
    Z = np.column_stack([np.where(miss, med, X), miss[:, keep_flags].astype(float)])
    names = feats + [feats[i] + '_missing' for i in keep_flags]
    mu, sd = Z[tr.to_numpy()].mean(0), Z[tr.to_numpy()].std(0)
    sd[sd == 0] = 1
    Z = (Z - mu) / sd
    y, base = d.y.to_numpy(), d.market.to_numpy()

    def part(mask):
        m = mask.to_numpy()
        return Z[m], base[m], y[m], pd.factorize(d.race[m])[0]
    Ztr, btr, ytr, gtr = part(tr)
    Zva, bva, yva, gva = part(va)
    Zte, bte, yte, gte = part(te)
    report = dict(benchmark=benchmark, races=int(d.race.nunique()), runners=len(d), split=dict(valid_from=cut_valid, test_from=cut_test),
                  races_test=int(gte.max() + 1), features=len(names))
    best = None
    for lam in (30.0, 300.0, 3000.0, 30000.0):
        w = fit(Ztr, btr, ytr, gtr, lam)
        ll = winner_ll(softmax_by_race(np.log(bva) + Zva @ w, gva), yva).mean()
        if best is None or ll < best[1]:
            best = (lam, ll, w)
    report['valid_market_ll'] = round(float(winner_ll(bva, yva).mean()), 5)
    report['logit_l2'], report['logit_valid_ll'] = best[0], round(float(best[1]), 5)
    w = best[2]
    report['logit_top_weights_per_sd'] = {n: round(float(v), 4) for n, v in
                                          sorted(zip(names, w), key=lambda z: -abs(z[1]))[:15]}
    from sklearn.ensemble import HistGradientBoostingClassifier
    Xraw = np.column_stack([X, np.log(base)])
    m_tr, m_va, m_te = tr.to_numpy(), va.to_numpy(), te.to_numpy()
    gb = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=200,
                                        l2_regularization=1.0, random_state=7)
    gb.fit(Xraw[m_tr], y[m_tr])

    def boost(mask, g, b, blend):
        q = gb.predict_proba(Xraw[mask])[:, 1]
        q = q / np.bincount(g, weights=q)[g]
        return (1 - blend) * b + blend * q
    blends = {bl: winner_ll(boost(m_va, gva, bva, bl), yva).mean() for bl in (0.1, 0.25, 0.5)}
    blend = min(blends, key=blends.get)
    report['boost_blend'], report['boost_valid_ll'] = blend, round(float(blends[blend]), 5)
    p_logit = softmax_by_race(np.log(bte) + Zte @ w, gte)
    p_boost = boost(m_te, gte, bte, blend)
    llm = winner_ll(bte, yte)
    report['test'] = dict(market_ll=round(float(llm.mean()), 5),
                          logit_gain=bootstrap_gain(winner_ll(p_logit, yte), llm, gte),
                          boost_gain=bootstrap_gain(winner_ll(p_boost, yte), llm, gte))
    # Which single factors carry signal? Univariate offset fits on train+valid, scored on test.
    single = {}
    trva = (tr | va).to_numpy()
    g_trva = pd.factorize(d.race[trva])[0]
    for j, n in enumerate(names[:len(feats)]):
        wj = fit(Z[trva][:, [j]], base[trva], y[trva], g_trva, 100.0)
        gain, ci = bootstrap_gain(winner_ll(softmax_by_race(np.log(bte) + Zte[:, [j]] @ wj, gte), yte), llm, gte, reps=200)
        single[n] = dict(weight=round(float(wj[0]), 4), test_gain=gain, ci=ci)
    report['single_factor_test'] = dict(sorted(single.items(), key=lambda kv: -kv[1]['test_gain'])[:15])
    return report


if __name__ == '__main__':
    print(json.dumps(main(*sys.argv[1:5]), indent=1, default=str))
