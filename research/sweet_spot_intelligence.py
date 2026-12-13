"""Sweet Spot intelligence (owner directive 13 Dec 2026; assigned to Claude after Work/Cody ran out of credits).

Question: do horses priced $4-$10 (and Monty's Sweet Spot rule in particular) make money historically?

Data: Betfair public ANZ thoroughbred files Jan 2020 - Oct 2026 (private archive, branch betfair-research), AU flat
races only. 1 Nov 2026 onwards is excluded (sealed hold-out). Frozen V6 validation predictions (1,787 races,
May-Jun 2025) from the repaired checkpoint for the only genuine V6 replay available.

Point-in-time rule: eligibility and ranking use BEST_AVAIL_BACK_AT_SCHEDULED_OFF (best back price at the scheduled
jump). Settlement: that same price, 5% commission on winnings ("exchange"); BSP with 5% commission is a cross-check.
No result or BSP enters selection.

'Top-rated' is the market favourite (shortest pre-race price). Research V6_INPUT_AVAILABILITY_20261211 shows frozen
V6 is the market price plus tiny adjustments, so the market favourite is a close proxy for V6's top-rated runner;
the V6 sample below measures how close.

Development 2020-2023 / validation Jan 2024 - Oct 2026. Bands are fixed in the brief (not optimised), so every
result below is descriptive; the validation period checks whether a pattern held, it is not a confirmation of a
tuned rule. Outputs are aggregates only.

Usage: python -m research.sweet_spot_intelligence <dir with ANZ_Thoroughbreds_*.csv.gz> <checkpoint zip> <out.json>
"""
import glob
import io
import json
import sys
import zipfile

import numpy as np
import pandas as pd

COMMISSION = 0.05
HOLDOUT = '2026-11-01'
VALIDATION = '2024-01-01'
BANDS = [(1.0, 2.0, '< $2'), (2.0, 3.0, '$2–$2.99'), (3.0, 4.0, '$3–$3.99'), (4.0, 5.0, '$4–$4.99'),
         (5.0, 6.0, '$5–$5.99'), (6.0, 7.0, '$6–$6.99'), (7.0, 8.0, '$7–$7.99'), (8.0, 9.0, '$8–$8.99'),
         (9.0, 10.0001, '$9–$10'), (10.0001, 1e9, '> $10')]
METRO = {'flemington', 'caulfield', 'moonee valley', 'sandown', 'sandown-lakeside', 'sandown-hillside',
         'randwick', 'royal randwick', 'rosehill', 'rosehill gardens', 'canterbury', 'canterbury park',
         'warwick farm', 'eagle farm', 'doomben', 'morphettville', 'morphettville parks', 'ascot', 'belmont',
         'belmont park'}
COLS = ['LOCAL_MEETING_DATE', 'TRACK', 'STATE_CODE', 'RACE_NO', 'WIN_MARKET_ID', 'DISTANCE', 'RACE_TYPE',
        'TAB_NUMBER', 'WIN_RESULT', 'WIN_BSP', 'PLACE_RESULT', 'BEST_AVAIL_BACK_AT_SCHEDULED_OFF']


def load(directory):
    frames = [pd.read_csv(f, usecols=lambda c: c in COLS, low_memory=False)
              for f in sorted(glob.glob(f'{directory}/ANZ_Thoroughbreds_*.csv.gz'))]
    df = pd.concat(frames, ignore_index=True)
    raw = df.LOCAL_MEETING_DATE.astype(str)
    iso = pd.to_datetime(raw, format='%Y-%m-%d', errors='coerce')
    dmy = pd.to_datetime(raw, format='%d/%m/%Y', errors='coerce')
    df['date'] = iso.fillna(dmy)
    df = df[df.date.notna() & (df.date < HOLDOUT) & (df.STATE_CODE != 'NZ')
            & ~df.RACE_TYPE.isin(['Hrd', 'Stpl'])].copy()
    df = df.rename(columns={'BEST_AVAIL_BACK_AT_SCHEDULED_OFF': 'price'})
    df = df[df.price.notna() & (df.price > 1.0) & df.WIN_RESULT.isin(['WINNER', 'LOSER'])]
    df['won'] = (df.WIN_RESULT == 'WINNER').astype(int)
    df['placed'] = (df.PLACE_RESULT == 'WINNER').astype(int)
    df['race'] = df.WIN_MARKET_ID.astype(str)
    # Drop races with no or several winners (dead heats, void markets) so returns are unambiguous.
    winners = df.groupby('race').won.sum()
    df = df[df.race.isin(winners[winners == 1].index)]
    df['field'] = df.groupby('race').race.transform('size')
    df['implied'] = 1 / df.price
    df['prob'] = df.implied / df.groupby('race').implied.transform('sum')      # de-margined market chance
    df['rank'] = df.groupby('race').price.rank(method='first')
    df['metro'] = df.TRACK.str.lower().isin(METRO)
    df['period'] = np.where(df.date >= VALIDATION, 'validation', 'development')
    df['ret'] = np.where(df.won == 1, 1 + (df.price - 1) * (1 - COMMISSION), 0.0)
    df['ret_bsp'] = np.where(df.won == 1, 1 + (df.WIN_BSP.fillna(df.price) - 1) * (1 - COMMISSION), 0.0)
    df['band'] = pd.cut(df.price, [b[0] for b in BANDS] + [BANDS[-1][1]], right=False,
                        labels=[b[2] for b in BANDS])
    df['klass'] = df.RACE_TYPE.map(lambda t: 'Maiden' if t == 'Mdn' else 'Handicap' if t == 'Hcap'
                                   else 'Class' if str(t).upper().startswith('CL')
                                   else 'Listed/Group' if t in ('Listed', 'Grp1', 'Grp2', 'Grp3', 'Grp')
                                   else 'Age/other')
    return df


def summary(rows, bootstrap=400, seed=7):
    """Level $1 stakes. Streak/drawdown in date order; CI = day-cluster bootstrap of ROI."""
    n = len(rows)
    if n == 0:
        return dict(n=0)
    rows = rows.sort_values(['date', 'race'])
    wins = int(rows.won.sum())
    ret = rows.ret.to_numpy()
    profit = float(ret.sum() - n)
    streak = best = 0
    for w in rows.won.to_numpy():
        streak = 0 if w else streak + 1
        best = max(best, streak)
    curve = np.cumsum(ret - 1)
    drawdown = float(np.max(np.maximum.accumulate(np.concatenate([[0], curve]))[1:] - curve)) if n else 0.0
    days = rows.groupby('date').agg(stake=('ret', 'size'), back=('ret', 'sum'))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(days), size=(bootstrap, len(days)))
    s, b = days.stake.to_numpy()[idx].sum(1), days.back.to_numpy()[idx].sum(1)
    lo, hi = np.percentile((b - s) / s, [2.5, 97.5])
    yearly = rows.groupby(rows.date.dt.year).apply(lambda g: round(float(g.ret.sum() / len(g) - 1), 4)).to_dict()
    avg_win = float(rows.loc[rows.won == 1, 'price'].mean()) if wins else None
    return dict(n=n, winners=wins, strike=round(wins / n, 4), avg_win_price=round(avg_win, 2) if avg_win else None,
                breakeven=round(1 / (1 + (avg_win - 1) * (1 - COMMISSION)), 4) if avg_win else None,
                profit=round(profit, 2), roi=round(profit / n, 4), roi_ci=[round(lo, 4), round(hi, 4)],
                roi_bsp=round(float(rows.ret_bsp.sum() / n - 1), 4), longest_losing=best,
                max_drawdown=round(drawdown, 2), yearly_roi={int(k): v for k, v in yearly.items()},
                placed=round(float(rows.placed.mean()), 4))


def by_band(rows):
    out = {}
    for _, _, label in BANDS:
        sub = rows[rows.band == label]
        out[label] = {p: summary(sub[sub.period == p]) for p in ('development', 'validation')} | dict(all=summary(sub))
    return out


def daily_sweet_spot(favs, count):
    """Production rule proxy: favourites priced $4-$10, ranked nationally by market chance each day.
    count=None -> current rule (whole tied groups until at least 3); int -> top N; 'all' -> every qualifier."""
    pool = favs[(favs.price >= 4) & (favs.price <= 10)].copy()
    pool['p4'] = pool.prob.round(4)
    pool = pool.sort_values(['date', 'p4'], ascending=[True, False])
    if count == 'all':
        return pool
    if isinstance(count, int):
        return pool.groupby('date').head(count)
    picked = []
    for _, day in pool.groupby('date'):
        cutoff = day.p4.iloc[min(2, len(day) - 1)]
        picked.append(day[day.p4 >= cutoff])
    return pd.concat(picked) if picked else pool.iloc[0:0]


def v6_sample(df, checkpoint):
    """Genuine frozen-V6 validation predictions (May-Jun 2025) joined to the Betfair pre-race price."""
    z = zipfile.ZipFile(checkpoint)
    v6 = pd.read_csv(io.BytesIO(z.read('monty_v6/results/diagnostic_predictions.csv.gz')), compression='gzip')
    v6 = v6.drop(columns=['date'])
    v6['race'] = v6.WIN_MARKET_ID.astype(str)
    v6['TAB_NUMBER'] = pd.to_numeric(v6.TAB_NUMBER, errors='coerce')
    joined = v6.merge(df[['race', 'TAB_NUMBER', 'price', 'won', 'ret', 'ret_bsp', 'date', 'placed', 'prob', 'period']],
                      on=['race', 'TAB_NUMBER'], how='inner')
    joined['v6_rank'] = joined.groupby('race').selected_probability.rank(ascending=False, method='first')
    joined['mkt_rank'] = joined.groupby('race').price.rank(method='first')
    v6_top = joined[joined.v6_rank == 1]
    agree = float((v6_top.mkt_rank == 1).mean())
    v6_ss = v6_top[(v6_top.price >= 4) & (v6_top.price <= 10)]
    fav_ss = joined[(joined.mkt_rank == 1) & (joined.price >= 4) & (joined.price <= 10)]
    return dict(races=int(joined.race.nunique()), v6_top_is_favourite=round(agree, 4),
                v6_top_in_4_10=summary(v6_ss), favourite_in_4_10_same_races=summary(fav_ss),
                v6_top_all=summary(v6_top), favourite_all_same_races=summary(joined[joined.mkt_rank == 1]))


def main(directory, checkpoint, out):
    df = load(directory)
    favs = df[df['rank'] == 1]
    result = dict(
        scope=dict(runners=int(len(df)), races=int(df.race.nunique()), first=str(df.date.min().date()),
                   last=str(df.date.max().date()), holdout_excluded_from=HOLDOUT, commission=COMMISSION,
                   validation_from=VALIDATION),
        all_runners_by_band=by_band(df),
        favourite_by_band=by_band(favs),
        sweet_spot_rule={str(c): {p: summary(daily_sweet_spot(favs[favs.period == p], c))
                                  for p in ('development', 'validation')}
                         for c in (None, 3, 5, 10, 'all')},
        sweet_spot_segments={},
        v6=v6_sample(df, checkpoint))
    ss = favs[(favs.price >= 4) & (favs.price <= 10)]
    for name, key in (('class', 'klass'), ('metro', 'metro'), ('state', 'STATE_CODE')):
        result['sweet_spot_segments'][name] = {str(k): summary(g) for k, g in ss.groupby(key) if len(g) >= 200}
    ss_field = ss.assign(fieldband=pd.cut(ss.field, [0, 8, 11, 14, 99], labels=['≤8', '9–11', '12–14', '15+']))
    result['sweet_spot_segments']['field'] = {str(k): summary(g) for k, g in ss_field.groupby('fieldband', observed=True)}
    ss_dist = ss.assign(dist=pd.cut(pd.to_numeric(ss.DISTANCE, errors='coerce'), [0, 1200, 1600, 2000, 9999],
                                    labels=['≤1200m', '1201–1600m', '1601–2000m', '2000m+']))
    result['sweet_spot_segments']['distance'] = {str(k): summary(g) for k, g in ss_dist.groupby('dist', observed=True)}
    with open(out, 'w') as handle:
        json.dump(result, handle, indent=1, default=str)
    return result


if __name__ == '__main__':
    main(*sys.argv[1:4])
