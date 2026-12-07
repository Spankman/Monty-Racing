"""Research only: audit retained class codes and test BSP calibration by class."""
import argparse
import json
from pathlib import Path
import re
import sqlite3

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp

from betfair_form01 import field

JUMPS = {'HRD', 'HRDL', 'HDL', 'STPL', 'HURDLE', 'STEEPLECHASE'}
ODDS = [10, 20, 50, np.inf]
CALIBRATION_BINS = [0, .05, .1, .2, .4, .6, 1]
PENALTY = 100
MIN_RACES = 200


def classify(value):
    code = str(value or '').strip().upper()
    if code == 'MDN':
        return 'Maiden'
    if re.fullmatch(r'CL[1-6]', code):
        return f'Class {code[-1]}'
    if re.fullmatch(r'GRP[1-3]', code):
        return f'Group {code[-1]}'
    if code == 'LISTED':
        return 'Listed'
    if code in {'HCAP', 'HCP'}:
        return 'Handicap (grade unknown)'
    if re.fullmatch(r'[2-5]YO', code):
        return f'{code[0]}yo (class unknown)'
    return 'Other or unknown'


def calibrate(matrix, winners, centre=1.0, strength=0):
    return float(minimize_scalar(
        lambda a: (logsumexp(a * matrix, axis=1) - a * winners).sum()
        + strength * (a - centre) ** 2 / 2,
        bounds=(.25, 4), method='bounded',
    ).x)


def interval(x, dates, numerator='net', denominator='n'):
    rng = np.random.default_rng(29007)
    counts = pd.DataFrame({'date': np.asarray(dates), numerator: np.asarray(x[numerator]), denominator: np.asarray(x[denominator])})
    daily = counts.groupby('date')[[numerator, denominator]].sum().to_numpy()
    if len(daily) < 2:
        return None
    draws = rng.integers(0, len(daily), size=(2000, len(daily)))
    totals = daily[draws].sum(axis=1)
    return np.quantile(totals[:, 0] / totals[:, 1], [.025, .975]).tolist()


def policy(rows, mask, intervals=True):
    subset = rows.loc[mask]
    if subset.empty:
        return None
    per = subset.assign(net=subset.bsp * subset.win - 1, n=1).groupby(['date', 'race'])[['net', 'n']].sum()
    per['net'] -= .05 * per.net.clip(lower=0)
    n = len(subset)
    wins = int(subset.win.sum())
    expected = float(subset.prob.sum())
    return dict(races=len(per), n=n, wins=wins, expected=expected, ae=wins / expected,
                win_rate=wins / n, place_known=int(subset.placed.notna().sum()),
                places=int(subset.placed.sum()), roi=float(per.net.sum() / n),
                roi_ci=interval(per, per.index.get_level_values('date')) if intervals else None)


def run(db):
    with sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True) as conn:
        coverage = pd.read_sql_query(
            """SELECT country, RACE_TYPE AS kind, COUNT(DISTINCT WIN_MARKET_ID) AS markets,
            COUNT(*) AS runners FROM exchange_runner WHERE RACING_TYPE='Thoroughbred'
            GROUP BY country, RACE_TYPE""", conn)
    d, raw = field(db, end_date='2026-11-01')
    code = d.kind.fillna('').str.strip().str.upper()
    conflicts = code.groupby(d.race).transform('nunique').ne(1)
    d = d.loc[~(code.isin(JUMPS) | conflicts)].copy()
    d['class'] = d.kind.map(classify)
    d['slot'] = d.groupby('race', sort=False).cumcount()
    indexed = d.set_index(['race', 'slot'])
    matrix = indexed.market.unstack().fillna(0)
    with np.errstate(divide='ignore'):
        logs = np.log(matrix.to_numpy())
        winner = indexed.loc[indexed.win.eq(1), 'market'].droplevel('slot').reindex(matrix.index)
        winning_logs = np.log(winner.to_numpy())
    races = d.drop_duplicates('race').set_index('race').reindex(matrix.index).copy()
    races['period'] = np.where(races.date.lt('2024-01-01'), '2020–23', '2024–26 Oct')
    train = races.date.lt('2024-01-01').to_numpy()
    pooled = calibrate(logs[train], winning_logs[train])
    alphas = {}
    for code_name in sorted(races['class'].unique()):
        idx = train & races['class'].eq(code_name).to_numpy()
        if idx.sum() >= MIN_RACES and code_name != 'Other or unknown':
            alphas[code_name] = calibrate(logs[idx], winning_logs[idx], pooled, PENALTY)
    a = races['class'].map(alphas).fillna(pooled).to_numpy()
    for name, alpha in [('pool', pooled), ('interaction', a[:, None]), ('raw', 1)]:
        lg = alpha * logs
        loss = logsumexp(lg, axis=1)
        prob = np.exp(lg - loss[:, None])
        races[name] = loss - np.asarray(alpha).reshape(-1) * winning_logs
        races[name + '_brier'] = 1 + (prob ** 2).sum(axis=1) - 2 * np.exp(-races[name])
        if name == 'pool':
            rnum = matrix.index.get_indexer(d.race)
            d['prob'] = prob[rnum, d.slot.to_numpy()]
    races['delta'] = races.interaction - races.pool
    winner_roughie = d.loc[d.win.eq(1)].set_index('race').bsp.ge(10)
    output = {}
    for period, prefix in [('2020–23', train), ('2024–26 Oct', ~train)]:
        output[period] = {}
        names = sorted(races['class'].unique()) + ['All']
        for name in names:
            mask = prefix if name == 'All' else prefix & races['class'].eq(name).to_numpy()
            race = races.loc[mask]
            if race.empty:
                continue
            runners = d.loc[d.race.isin(race.index)]
            favourite = runners.favourite.eq(1)
            eligible = runners.bsp.ge(10)
            calibration = runners.groupby(
                pd.cut(runners.prob, CALIBRATION_BINS, include_lowest=True), observed=True
            ).agg(runners=('win', 'size'), winners=('win', 'sum'), expected=('prob', 'sum'))
            calibration.index = calibration.index.map(str)
            delta = interval({'net': race.delta.to_numpy(), 'n': np.ones(len(race))},
                             race.date.to_numpy())
            output[period][name] = dict(
                races=len(race), runners=len(runners), unique_favourite_races=int(favourite.sum()),
                favourite_beaten_by_roughie=int(winner_roughie.reindex(runners.loc[favourite, 'race']).sum()),
                favourite=policy(runners, favourite), short_favourite=policy(runners, favourite & runners.bsp.lt(2)),
                roughie=policy(runners, eligible),
                roughie_bands={str(lo): policy(runners, runners.bsp.ge(lo) & runners.bsp.lt(hi))
                               for lo, hi in zip(ODDS[:-1], ODDS[1:])},
                pooled_calibration=json.loads(calibration.to_json(orient='index')),
                logloss=race[['raw','pool','interaction']].mean().to_dict(),
                brier=race[['raw_brier','pool_brier','interaction_brier']].mean().to_dict(),
                delta=float(race.delta.mean()), delta_ci=delta)
    year = (races.loc[~train].assign(year=races.date.str[:4]).groupby('year')
            .agg(races=('delta', 'size'), pooled=('pool', 'mean'),
                 interaction=('interaction', 'mean'), delta=('delta', 'mean')))
    return dict(raw_au_markets=int(raw), admitted_races=len(races), admitted_runners=len(d),
                ambiguous_class_runner_rows=int(conflicts.sum()), raw_codes=json.loads(coverage.to_json(orient='records')),
                pooled_alpha=pooled, class_alphas=alphas, penalty=PENALTY, min_training_races=MIN_RACES,
                analysis=output, validation_by_year=json.loads(year.to_json(orient='index')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('db', type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.db), ensure_ascii=False, allow_nan=False, indent=2))
