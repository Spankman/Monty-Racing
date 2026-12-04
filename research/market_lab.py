"""Shared research dataset for the 4 Dec targeted-modelling assignment.

National: every retained Betfair ANZ thoroughbred runner, Jan 2020 – Nov 2026
(betfair_history.convert rules), with exchange price points that the monthly
files provide (no intraday timestamps):
  bb_off   best available back at scheduled off (normalised -> mp)
  bsp      Betfair starting price (executable: BSP bets are matched at it)
  wap      pre-play weighted average price taken
  pmin/pmax pre-play min/max price taken, plast last pre-play price taken
  place_bsp, place_result
plus the V6-formula horse-history features from research/refit_full_history.py.

QLD bookmaker join: RQ guide starting price, opening and mid price for the
same runner (date + folded horse name), 12 months.

Realistic returns use BSP with 5% commission on net winnings (exchange bets at
BSP are achievable); scheduled-off best-back underround returns are never
reported as achievable.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import rq_form  # noqa: E402

EXTRA = {'WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN': 'wap', 'WIN_PREPLAY_MIN_PRICE_TAKEN': 'pmin',
         'WIN_PREPLAY_MAX_PRICE_TAKEN': 'pmax', 'WIN_PREPLAY_LAST_PRICE_TAKEN': 'plast',
         'WIN_PREPLAY_VOLUME': 'pvol', 'PLACE_BSP': 'place_bsp', 'PLACE_RESULT': 'place_result',
         'WIN_BSP': 'bsp', 'BEST_AVAIL_BACK_AT_SCHEDULED_OFF': 'bb_off', 'TAB_NUMBER': 'tab'}
COMMISSION = 0.05


def national(betfair_dir, refit_cache='/tmp/refit_cache.pkl', out='/tmp/market_lab.pkl'):
    if Path(out).exists():
        return pd.read_pickle(out)
    d, X = pd.read_pickle(refit_cache)
    from refit_full_history import FEATS
    feats = pd.DataFrame(X, columns=FEATS, index=d.index)
    base = pd.concat([d[['date', 'WIN_MARKET_ID', 'SELECTION_NAME', 'TRACK', 'DISTANCE', 'y', 'market_probability',
                         'horse', 'ordinal']], feats], axis=1)
    extras = []
    for p in sorted(Path(betfair_dir).glob('*.csv*')):
        raw = pd.read_csv(p, dtype=str, keep_default_na=False,
                          usecols=lambda c: c in EXTRA or c in ('WIN_MARKET_ID', 'SELECTION_NAME', 'STATE_CODE', 'RACE_TYPE'))
        raw = raw.rename(columns=EXTRA)
        for c in EXTRA.values():
            if c != 'place_result':
                raw[c] = pd.to_numeric(raw[c], errors='coerce')
        raw['place_result'] = pd.to_numeric(raw['place_result'], errors='coerce')
        raw['horse'] = raw.SELECTION_NAME.map(rq_form.fold)
        extras.append(raw.drop(columns='SELECTION_NAME'))
    ex = pd.concat(extras, ignore_index=True).drop_duplicates(['WIN_MARKET_ID', 'horse'])
    lab = base.merge(ex, on=['WIN_MARKET_ID', 'horse'], how='left')
    lab['field'] = lab.groupby('WIN_MARKET_ID').horse.transform('size')
    lab.to_pickle(out)
    return lab


def qld_bookmaker(rq_dir, out='/tmp/qld_book.pkl'):
    """(date, horse) -> RQ starting/opening/mid prices and race identity for complete QLD fields."""
    if Path(out).exists():
        return pd.read_pickle(out)
    from beaten_fav_deep_dive import field_runs
    rows = []
    for field in field_runs(rq_dir):
        for f in field:
            s = f['start']
            rows.append(dict(date=f['day'], horse=rq_form.fold(f['runner']['name']), sp=s['sp'],
                             open_price=s.get('open_price'), rq_race=f'{f["day"]}|{f["venue"]}|{f["race"]["number"]}',
                             finish=s['finish']))
    q = pd.DataFrame(rows)
    q.to_pickle(out)
    return q


def bsp_return(won, bsp):
    """Net return of a $1 win bet at BSP after 5% commission on net winnings."""
    return np.where(won == 1, (bsp - 1) * (1 - COMMISSION), -1.0)


def drawdown(returns):
    curve = np.cumsum(returns)
    peak = np.maximum.accumulate(np.concatenate([[0], curve]))[1:]
    return float((peak - curve).max()) if len(curve) else 0.0
