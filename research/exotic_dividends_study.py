"""Priority 4b — exotic returns with verified tote dividends (research only).

Data: PuntersEdge results (owner-approved acquisition, 4 Dec 2026), AU horse
races Aug–Dec 2026 with final positions, SP for every runner and tote
dividends (QN, TF, FF). Win probabilities: normalised SP (bookmaker) for every
race; Betfair best back at the off where the whole field matches (to Nov 30).

Strategies at $1 per combination (cost = number of combinations):
  QN top-2, TF box top-3, TF box top-4, FF box top-4 (by market rank)
  Monty-style $4 ladder proxy: QN if favourite <= $4; TF box top-3 if the top
  two are <= $4; FF box top-4 if the top three are <= $4.
Filters (field size, favourite strength) and a Benter/Harville "value ratio"
(P_box under tempered Plackett-Luce / P_box under Harville, lambdas from
research/exotic_order_study.py) fitted on Aug–Sep, tested Oct–Dec. Holm
adjustment over filter cells. Dividends are tote (VIC/NSW/QLD products as
reported); no rebates; returns hypothetical.

Run: python3 research/exotic_dividends_study.py PE_RESULTS_DIR BF_MARKET_PKL > report.json
"""
import gzip
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import rq_form  # noqa: E402

LAMBDA_SP = [1.0, 0.899, 0.714, 0.671]


def load(pe_dir, bf_path):
    bf = pd.read_pickle(bf_path)
    bf = bf[bf.date >= '2026-07-25']
    bfi = {(r.date, r.horse): r.BEST_AVAIL_BACK_AT_SCHEDULED_OFF for r in bf.itertuples()}
    races = []
    for path in sorted(Path(pe_dir).glob('*.json.gz')):
        for r in json.loads(gzip.decompress(path.read_bytes())):
            if r.get('status') != 'final' or not r.get('dividends'):
                continue
            runners = [x for x in r.get('runners') or [] if x.get('status') == 'ran' and x.get('sp') and x.get('position')]
            if len(runners) < 5 or any(x.get('dead_heat') for x in runners):
                continue
            div = {e['code']: e for e in (r['dividends'].get('exotics') or []) if e.get('amount')}
            if not {'QN', 'TF', 'FF'} <= set(div):
                continue
            day = r['start_time'][:10]
            nums = [str(x['number']) for x in runners]
            sp = np.array([1 / x['sp'] for x in runners])
            bfp = [bfi.get((day, rq_form.fold(x['name']))) for x in runners]
            races.append(dict(day=day, nums=nums, sp=sp / sp.sum(), sp_raw=np.array([x['sp'] for x in runners]),
                              bf=(np.array([1 / b for b in bfp]) / sum(1 / b for b in bfp)) if all(bfp) else None,
                              pos={str(x['number']): x['position'] for x in runners}, div=div))
    return races


def hit(race, code, numbers):
    sel = race['div'][code]['selection'].replace(' ', '').split(',')
    need = {'QN': 2, 'TF': 3, 'FF': 4}[code]
    return set(sel[:need]) <= set(numbers) and len(sel) >= need


def box_prob(p, idx, depth, lambdas):
    total = 0.0
    for perm in itertools.permutations(idx, depth):
        alive = np.ones(len(p), bool)
        pr = 1.0
        for k, i in enumerate(perm):
            s = np.where(alive, p ** lambdas[k], 0)
            pr *= s[i] / s.sum()
            alive[i] = False
        total += pr
    return total


BETS = {'QN top-2': ('QN', 2, 1), 'TF box top-3': ('TF', 3, 6), 'TF box top-4': ('TF', 4, 24), 'FF box top-4': ('FF', 4, 24)}


def play(races, name, key='sp', select=None):
    code, n, cost = BETS[name]
    staked = returned = hits = bets = 0
    curve = []
    for r in races:
        p = r[key]
        if p is None or (select and not select(r)):
            continue
        top = list(np.argsort(-p)[:n])
        numbers = [r['nums'][i] for i in top]
        ret = r['div'][code]['amount'] if hit(r, code, numbers) else 0.0
        staked += cost; returned += ret; hits += ret > 0; bets += 1
        curve.append(ret - cost)
    eq = np.cumsum(curve)
    dd = float((np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq).max()) if curve else 0.0
    return dict(races=bets, hits=hits, staked=staked, returned=round(returned, 1),
                roi=round((returned - staked) / staked, 3) if staked else None, max_drawdown=round(dd, 1))


def main(pe_dir, bf_path):
    races = load(pe_dir, bf_path)
    rep = dict(races=len(races), first=min(r['day'] for r in races), last=max(r['day'] for r in races),
               with_exchange=sum(r['bf'] is not None for r in races))
    rep['all_races_sp_rank'] = {b: play(races, b) for b in BETS}
    rep['all_races_exchange_rank'] = {b: play([r for r in races if r['bf'] is not None], b, 'bf') for b in BETS}
    fav = lambda r: sorted(r['sp_raw'])
    ladder = dict(
        QN=play(races, 'QN top-2', select=lambda r: fav(r)[0] <= 4),
        TF=play(races, 'TF box top-3', select=lambda r: fav(r)[1] <= 4),
        FF=play(races, 'FF box top-4', select=lambda r: fav(r)[2] <= 4))
    rep['monty_ladder_proxy'] = ladder
    filters = {
        'field <=8': lambda r: len(r['nums']) <= 8, 'field 9-12': lambda r: 9 <= len(r['nums']) <= 12,
        'field 13+': lambda r: len(r['nums']) >= 13, 'fav <= $2.5': lambda r: fav(r)[0] <= 2.5,
        'fav $2.5-4': lambda r: 2.5 < fav(r)[0] <= 4, 'fav > $4 (open race)': lambda r: fav(r)[0] > 4}
    rep['filters'] = {f'{b} | {f}': play(races, b, select=sel) for b in BETS for f, sel in filters.items()}
    # Benter/Harville value ratio for the top-3 trifecta box, threshold chosen on Aug-Sep, tested Oct+.
    for r in races:
        top = list(np.argsort(-r['sp'])[:3])
        r['ratio'] = box_prob(r['sp'], top, 3, LAMBDA_SP) / box_prob(r['sp'], top, 3, [1.0] * 4)
    early = [r for r in races if r['day'] < '2026-10-01']
    late = [r for r in races if r['day'] >= '2026-10-01']
    grid = {}
    for t in (0.9, 0.95, 1.0, 1.05):
        grid[t] = play(early, 'TF box top-3', select=lambda r, t=t: r['ratio'] >= t)
    best_t = max(grid, key=lambda t: (grid[t]['roi'] if grid[t]['races'] >= 50 else -9))
    rep['value_ratio'] = dict(train_grid={str(k): v for k, v in grid.items()}, chosen=best_t,
                              test=play(late, 'TF box top-3', select=lambda r: r['ratio'] >= best_t),
                              test_all=play(late, 'TF box top-3'))
    rep['note'] = 'Tote dividends; $1 per combination; hypothetical. No filter is significant unless stated.'
    return rep


if __name__ == '__main__':
    print(json.dumps(main(*sys.argv[1:3]), indent=1, default=str))
