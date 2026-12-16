"""Edge checks (owner 15 Dec 2026 15:39): where could a price edge hide? Market-only, Betfair ANZ files.

DISCOVERY ONLY on 2020-2023. Anything that looks positive is a hypothesis to confirm once on 2024+ and
prospectively; nothing here changes selections. Aggregates only in the log (counts, rates, ROI, 95% CIs by
bootstrapping race days). Returns are $1 level stakes at the stated price, 5% commission on winnings.

Checks:
 A  favourite-longshot bias: win rate vs BSP-implied, ROI at BSP, by BSP band and by tier.
 B  early vs late price: ROI at the pre-play weighted average price vs at BSP; WAP/BSP ratio by band and tier.
 C  favourites under $3 (scheduled off): back vs lay at BSP; drifting vs firming favourites.
 D  late scratchings: races with a REMOVED runner vs not, ROI at scheduled-off best back by band.
 E  place market: ROI at place BSP by band, vs win.
"""
import argparse
import glob
import os
import sys

import numpy as np
import pandas as pd

from research.form_blend_segments import tier

COLS = ['LOCAL_MEETING_DATE', 'TRACK', 'STATE_CODE', 'WIN_MARKET_ID', 'RACING_TYPE', 'SELECTION_ID', 'WIN_RESULT',
        'WIN_BSP', 'PLACE_RESULT', 'PLACE_BSP', 'WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN', 'WIN_PREPLAY_VOLUME',
        'BEST_AVAIL_BACK_AT_SCHEDULED_OFF', 'RACE_NO', 'TAB_NUMBER']
AU_NZ = {'QLD', 'NSW', 'VIC', 'SA', 'WA', 'TAS', 'NT', 'ACT', 'NZ'}
BANDS = [1, 2, 3, 4, 6, 8, 10, 15, 25, 50, 1000]
COMM, REPS, SEED = 0.05, 2000, 20261215


def load(bf_dir, last='2023', first='2000'):
    frames = []
    for path in sorted(glob.glob(os.path.join(bf_dir, 'ANZ_Thoroughbreds_*.csv.gz'))):
        year = os.path.basename(path).split('_')[2]
        if year > last or year < first:
            continue
        frames.append(pd.read_csv(path, usecols=lambda c: c in COLS, dtype=str))
    d = pd.concat(frames, ignore_index=True)
    d = d[d.RACING_TYPE.fillna('Thoroughbred').eq('Thoroughbred') & d.STATE_CODE.str.upper().isin(AU_NZ)].copy()
    raw = d.LOCAL_MEETING_DATE.astype(str)
    d['day'] = np.where(raw.str.match(r'^\d{4}-'), raw.str[:10],
                        pd.to_datetime(raw, dayfirst=True, errors='coerce').dt.strftime('%Y-%m-%d'))
    d = d[d.day.notna() & (d.day <= f'{last}-12-31') & (d.day >= f'{first}-01-01')]
    for c in ('WIN_BSP', 'PLACE_BSP', 'WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN', 'WIN_PREPLAY_VOLUME',
              'BEST_AVAIL_BACK_AT_SCHEDULED_OFF'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    d['removed'] = d.WIN_RESULT.eq('REMOVED')
    d['race_removed'] = d.groupby('WIN_MARKET_ID').removed.transform('any')
    d = d[~d.removed]
    ok = d.groupby('WIN_MARKET_ID').WIN_RESULT.transform(lambda s: s.isin(['WINNER', 'LOSER']).all()
                                                          and (s == 'WINNER').sum() == 1)
    d = d[ok].copy()
    d['won'] = d.WIN_RESULT.eq('WINNER').astype(float)
    d['placed'] = d.PLACE_RESULT.eq('WINNER').astype(float)
    tiers = {(t, s): tier(t, s) for t, s in d[['TRACK', 'STATE_CODE']].drop_duplicates().itertuples(index=False)}
    d['tier'] = [tiers[(t, s)] for t, s in zip(d.TRACK, d.STATE_CODE)]
    return d


def ret(price, won):
    return np.where(won == 1, (price - 1) * (1 - COMM), -1.0)


def lay_ret(price, won):
    return np.where(won == 1, -(price - 1), 1 - COMM)


def summary(days, r, extra=None):
    """n, ROI and 95% CI from bootstrapping race days."""
    r = np.asarray(r, float)
    ok = np.isfinite(r)
    days, r = np.asarray(days)[ok], r[ok]
    if len(r) < 30:
        return dict(n=int(len(r)), roi=None)
    df = pd.DataFrame(dict(d=days, r=r)).groupby('d').r.agg(['sum', 'count'])
    s, c = df['sum'].to_numpy(), df['count'].to_numpy()
    idx = np.random.default_rng(SEED).integers(0, len(s), size=(REPS, len(s)))
    boots = s[idx].sum(1) / c[idx].sum(1)
    out = dict(n=int(len(r)), roi=round(float(r.mean()), 4),
               ci95=[round(float(np.quantile(boots, 0.025)), 4), round(float(np.quantile(boots, 0.975)), 4)])
    return dict(out, **(extra or {}))


def by(d, key, fn):
    return {str(k): fn(g) for k, g in d.groupby(key, observed=True)}


def check_a(d):
    x = d[d.WIN_BSP > 1].copy()
    x['band'] = pd.cut(x.WIN_BSP, BANDS)
    fn = lambda g: summary(g.day, ret(g.WIN_BSP, g.won),
                           dict(win_rate=round(g.won.mean(), 4), implied=round((1 / g.WIN_BSP).mean(), 4)))
    return dict(by_band=by(x, 'band', fn), by_tier=by(x, 'tier', fn),
                longshots_by_tier=by(x[x.WIN_BSP >= 10], 'tier', fn))


def check_b(d):
    x = d[(d.WIN_BSP > 1) & (d.WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN > 1) & (d.WIN_PREPLAY_VOLUME > 0)].copy()
    x['band'] = pd.cut(x.WIN_BSP, BANDS)
    x['ratio'] = x.WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN / x.WIN_BSP
    fn = lambda g: dict(at_wap=summary(g.day, ret(g.WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN, g.won)),
                        at_bsp=summary(g.day, ret(g.WIN_BSP, g.won)),
                        median_wap_over_bsp=round(float(g.ratio.median()), 4))
    return dict(all=fn(x), by_band=by(x, 'band', fn), by_tier=by(x, 'tier', fn))


def check_c(d):
    x = d[d.BEST_AVAIL_BACK_AT_SCHEDULED_OFF > 1].copy()
    mn = x.groupby('WIN_MARKET_ID').BEST_AVAIL_BACK_AT_SCHEDULED_OFF.transform('min')
    fav = x[x.BEST_AVAIL_BACK_AT_SCHEDULED_OFF == mn]
    fav = fav[fav.groupby('WIN_MARKET_ID').SELECTION_ID.transform('count') == 1]
    fav = fav[(fav.BEST_AVAIL_BACK_AT_SCHEDULED_OFF < 3) & (fav.WIN_BSP > 1)].copy()
    fav['move'] = np.where(fav.WIN_BSP > fav.BEST_AVAIL_BACK_AT_SCHEDULED_OFF * 1.05, 'drifted',
                           np.where(fav.WIN_BSP < fav.BEST_AVAIL_BACK_AT_SCHEDULED_OFF / 1.05, 'firmed', 'steady'))
    fn = lambda g: dict(back_bsp=summary(g.day, ret(g.WIN_BSP, g.won)), lay_bsp=summary(g.day, lay_ret(g.WIN_BSP, g.won)),
                        win_rate=round(g.won.mean(), 4))
    return dict(all=fn(fav), by_move=by(fav, 'move', fn), by_tier=by(fav, 'tier', fn))


def check_d(d):
    x = d[d.BEST_AVAIL_BACK_AT_SCHEDULED_OFF > 1].copy()
    x['band'] = pd.cut(x.BEST_AVAIL_BACK_AT_SCHEDULED_OFF, [1, 3, 6, 10, 25, 1000])
    fn = lambda g: summary(g.day, ret(g.BEST_AVAIL_BACK_AT_SCHEDULED_OFF, g.won))
    return {('late_scratching' if k else 'no_scratching'): by(g, 'band', fn)
            for k, g in x.groupby('race_removed')}


def check_e(d):
    x = d[(d.PLACE_BSP > 1) & (d.WIN_BSP > 1)].copy()
    x['band'] = pd.cut(x.WIN_BSP, BANDS)
    fn = lambda g: dict(place=summary(g.day, ret(g.PLACE_BSP, g.placed)), win=summary(g.day, ret(g.WIN_BSP, g.won)))
    return dict(by_band=by(x, 'band', fn), by_tier=by(x, 'tier', fn))


def field_bucket(n):
    return np.where(n <= 8, 'small_<=8', np.where(n <= 12, 'medium_9_12', 'big_13+'))


def check_f(d):
    """Field size (owner 15 Dec 16:15): win ROI at BSP by field size x price group; place on the BSP favourite."""
    x = d[d.WIN_BSP > 1].copy()
    x['field'] = field_bucket(x.groupby('WIN_MARKET_ID').SELECTION_ID.transform('count').to_numpy())
    x['group'] = pd.cut(x.WIN_BSP, [1, 3, 10, 25, 1000], labels=['under_3', '3_10', '10_25', '25_plus'])
    fn = lambda g: summary(g.day, ret(g.WIN_BSP, g.won), dict(win_rate=round(g.won.mean(), 4),
                                                                implied=round((1 / g.WIN_BSP).mean(), 4)))
    win = {f: by(g, 'group', fn) for f, g in x.groupby('field')}
    mn = x.groupby('WIN_MARKET_ID').WIN_BSP.transform('min')
    fav = x[(x.WIN_BSP == mn) & (x.PLACE_BSP > 1)]
    fav = fav[fav.groupby('WIN_MARKET_ID').SELECTION_ID.transform('count') == 1]
    place = {f: {f'fav_under_{c}': dict(place=summary(h.day, ret(h.PLACE_BSP, h.placed)),
                                         win=summary(h.day, ret(h.WIN_BSP, h.won)))
                 for c in (2, 3) for h in [g[g.WIN_BSP < c]]} for f, g in fav.groupby('field')}
    return dict(win=win, place_favourite=place)


def main(argv=None):
    import json
    ap = argparse.ArgumentParser()
    ap.add_argument('--betfair-dir', required=True)
    ap.add_argument('--only', default='')
    a = ap.parse_args(argv)
    d = load(a.betfair_dir)
    out = dict(scope='DISCOVERY 2020-2023 (confirm on 2024+ before acting)', runners=int(len(d)),
               races=int(d.WIN_MARKET_ID.nunique()), days=int(d.day.nunique()))
    for name, fn in (('A_favourite_longshot', check_a), ('B_early_vs_late', check_b), ('C_short_favourites', check_c),
                     ('D_late_scratchings', check_d), ('E_place_market', check_e), ('F_field_size', check_f)):
        if a.only and not name.startswith(a.only):
            continue
        try:
            out[name] = fn(d)
        except Exception as exc:     # one failed check must not hide the others
            out[name] = dict(error=f'{type(exc).__name__}: {exc}')
    print(json.dumps(out, indent=1, default=str))


if __name__ == '__main__':
    sys.exit(main())
