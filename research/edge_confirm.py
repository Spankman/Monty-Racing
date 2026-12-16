"""Edge checks, confirmation (owner 15 Dec 2026 16:02). Hypotheses fixed BEFORE this run, from the 2020-2023
discovery (research/edge_checks.py, run 49473197054). Market-only; the form-blend holdout is not involved.

Part 1, Betfair 2024-01 -> latest file (BSP, 5% commission):
  H1 roughie cap: $1 at BSP on $25+ loses more than on $10-$25 (difference CI below zero).
  H2 timing: pre-play weighted average price beats BSP for runners under $4; BSP beats it for $15+.
  H3 place: place BSP on the BSP favourite under $2 / $3 is closer to break-even than win.
  H4 remote meetings: win ROI at BSP higher than the other tiers.
Part 2, TAB view (owner bets with TAB/bookies, no commission; margin is in the price). PuntersEdge results
Jul-Dec 2026: SP for every runner, positions, tote place dividends.
  T1 ROI at SP by price band (does $25+ leak at the TAB too, and by how much?).
  T2 SP / BSP by price band where the same runner is in a Betfair file (how much the TAB shades each band).
  T3 tote place on the SP favourite under $2 / $3.
  T4 ROI at SP by tier.
Aggregates only (counts, ROI, 95% CIs by race day). Nothing here changes selections.
"""
import argparse
import gzip
import json
import os
import sys

import numpy as np
import pandas as pd

from operations.meeting_names import normal
from research import edge_checks as ec
from research.form_blend_segments import tier


def diff_ci(days, a, b, mask_a, reps=2000, seed=20261215):
    """ROI(a group) - ROI(b group), CI by race-day bootstrap."""
    df = pd.DataFrame(dict(d=days, r=np.where(mask_a, a, b), g=mask_a))
    agg = df.groupby(['d', 'g']).r.agg(['sum', 'count']).unstack(fill_value=0)
    sa, ca, sb, cb = (agg[('sum', True)].to_numpy(), agg[('count', True)].to_numpy(),
                      agg[('sum', False)].to_numpy(), agg[('count', False)].to_numpy())
    idx = np.random.default_rng(seed).integers(0, len(sa), size=(reps, len(sa)))
    d = sa[idx].sum(1) / ca[idx].sum(1) - sb[idx].sum(1) / cb[idx].sum(1)
    return dict(diff=round(float(sa.sum() / ca.sum() - sb.sum() / cb.sum()), 4),
                ci95=[round(float(np.quantile(d, .025)), 4), round(float(np.quantile(d, .975)), 4)])


def part1(bf_dir):
    d = ec.load(bf_dir, last='2026', first='2024')
    out = dict(runners=int(len(d)), races=int(d.WIN_MARKET_ID.nunique()), first=d.day.min(), last=d.day.max())
    x = d[d.WIN_BSP >= 10].copy()
    r = ec.ret(x.WIN_BSP, x.won)
    out['H1'] = dict(bsp_10_25=ec.summary(x.day[x.WIN_BSP < 25], r[x.WIN_BSP < 25]),
                     bsp_25_plus=ec.summary(x.day[x.WIN_BSP >= 25], r[x.WIN_BSP >= 25]),
                     diff_25plus_minus_10_25=diff_ci(x.day.to_numpy(), r, r, (x.WIN_BSP >= 25).to_numpy()))
    y = d[(d.WIN_BSP > 1) & (d.WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN > 1) & (d.WIN_PREPLAY_VOLUME > 0)]
    h2 = {}
    for name, m in (('under_4', y.WIN_BSP < 4), ('15_plus', y.WIN_BSP >= 15)):
        g = y[m]
        a, b = ec.ret(g.WIN_PREPLAY_WEIGHTED_AVERAGE_PRICE_TAKEN, g.won), ec.ret(g.WIN_BSP, g.won)
        days = np.concatenate([g.day.to_numpy(), g.day.to_numpy()])
        h2[name] = dict(at_wap=ec.summary(g.day, a), at_bsp=ec.summary(g.day, b),
                        wap_minus_bsp=diff_ci(days, np.concatenate([a, b]), np.concatenate([a, b]),
                                              np.r_[np.ones(len(a), bool), np.zeros(len(b), bool)]))
    out['H2'] = h2
    z = d[(d.WIN_BSP > 1) & (d.PLACE_BSP > 1)].copy()
    mn = z.groupby('WIN_MARKET_ID').WIN_BSP.transform('min')
    fav = z[z.WIN_BSP == mn]
    fav = fav[fav.groupby('WIN_MARKET_ID').SELECTION_ID.transform('count') == 1]
    out['H3'] = {f'fav_under_{c}': dict(place=ec.summary(f.day, ec.ret(f.PLACE_BSP, f.placed)),
                                        win=ec.summary(f.day, ec.ret(f.WIN_BSP, f.won)))
                 for c in (2, 3) for f in [fav[fav.WIN_BSP < c]]}
    w = d[d.WIN_BSP > 1]
    rw = ec.ret(w.WIN_BSP, w.won)
    out['H4'] = dict(by_tier={t: ec.summary(w.day[w.tier == t], rw[(w.tier == t).to_numpy()]) for t in sorted(w.tier.unique())},
                     remote_minus_rest=diff_ci(w.day.to_numpy(), rw, rw, (w.tier == 'remote').to_numpy()))
    return out, d


def pe_frame(payloads):
    rows = []
    for day, payload in payloads:
        for race in payload:
            if race.get('country') != 'AU' or race.get('category') != 'horse' or race.get('status') != 'final':
                continue
            ran = [r for r in race.get('runners', []) if r.get('status') == 'ran']
            if len(ran) < 5 or any(not isinstance(r.get('sp'), (int, float)) or r['sp'] <= 1 for r in ran):
                continue
            if any(r.get('dead_heat') for r in race['runners']):
                continue
            paid = {}
            for code, entries in (race.get('dividends') or {}).items():
                if str(code).upper() in ('PLC', 'PLACE') and isinstance(entries, list):
                    for e in entries:
                        if isinstance(e, dict) and e.get('amount') is not None:
                            paid[str(e.get('runner') or e.get('number') or e.get('selection'))] = float(e['amount'])
            places = 3 if len(ran) >= 8 else 2
            venue = race.get('venue_canonical') or race.get('venue')
            state = str(race.get('state') or race.get('region') or '').upper()
            fav = min(ran, key=lambda r: r['sp'])['sp']
            for r in ran:
                pos = r.get('position') if isinstance(r.get('position'), int) else None
                rows.append(dict(day=day, venue=normal(venue), state=state, race_no=str(race.get('race_number')),
                                 number=str(r['number']), sp=float(r['sp']), won=float(pos == 1),
                                 placed_div=paid.get(str(r['number']), 0.0) if pos and pos <= places else 0.0,
                                 has_place=bool(paid), is_fav=r['sp'] == fav,
                                 tier=tier(venue, state)))
    return pd.DataFrame(rows)


def part2(p, bf):
    out = dict(runners=int(len(p)), days=int(p.day.nunique()), state_known=round(float((p.state != '').mean()), 3))
    p = p.copy()
    p['band'] = pd.cut(p.sp, ec.BANDS)
    tab = lambda g: ec.summary(g.day, np.where(g.won == 1, g.sp - 1, -1.0))     # TAB: no commission
    out['T1'] = ec.by(p, 'band', tab)
    b = bf.assign(venue=bf.TRACK.map(normal), race_no=bf.RACE_NO.astype(str).str.split('.').str[0],
                  number=bf.TAB_NUMBER.astype(str).str.split('.').str[0])[['day', 'venue', 'race_no', 'number', 'WIN_BSP']]
    m = p.merge(b, on=['day', 'venue', 'race_no', 'number'], how='inner')
    m = m[m.WIN_BSP > 1]
    out['T2'] = dict(matched=int(len(m)), sp_over_bsp_median=ec.by(m, 'band', lambda g: dict(
        n=int(len(g)), median=round(float((g.sp / g.WIN_BSP).median()), 3))))
    f = p[p.is_fav & p.has_place]
    out['T3'] = {f'fav_under_{c}': ec.summary(g.day, g.placed_div - 1.0) for c in (2, 3) for g in [f[f.sp < c]]}
    out['T4'] = ec.by(p, 'tier', tab)
    return out


def load_pe():
    from operations.private_delivery import Sink
    from operations.recovery_check import decryptor
    sink = Sink(branch='pe-results-research')
    decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    payloads = []
    try:
        for item in sink.api('contents/pe-results?ref=pe-results-research') or []:
            name = item.get('name', '')
            if name.endswith('.json.gz.cms'):
                payloads.append((name[:10], json.loads(gzip.decompress(decrypt(sink.read('pe-results/' + name))))))
    finally:
        cleanup()
    return sorted(payloads)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--betfair-dir', required=True)
    a = ap.parse_args(argv)
    out = dict(scope='CONFIRMATION (hypotheses fixed 15 Dec 16:02 from 2020-2023 discovery)')
    p1, bf = part1(a.betfair_dir)
    out['betfair_2024_on'] = p1
    try:
        out['tab_view'] = part2(pe_frame(load_pe()), bf)
    except Exception as exc:
        out['tab_view'] = dict(error=f'{type(exc).__name__}: {exc}')
    print(json.dumps(out, indent=1, default=str))


if __name__ == '__main__':
    sys.exit(main())
