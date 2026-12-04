"""Owner question (4 Dec 23:04): rank Monty's selections on form and value, not
the market, then apply the owner's $4 ladder (best, next best, third best) and
test on real tote dividends.

Form model: conditional logit on V6-formula horse history + fitness inputs
(name-keyed Betfair history; no market input), fitted 2023-01..2025-12.
Blend: p ~ market^a x form^b, a and b fitted 2026-01..06 (before the dividend
window). Dividend test: 2026-07-09..12-03 (PuntersEdge tote dividends), every
race (not only short favourites). Rankings compared:
  market      shortest-priced first (what the current ladder effectively does)
  blend       fitted blend probability
  form-heavy  blend with the form exponent doubled
  value       blend probability / market probability (overlay), top 3 by value
Bets: the owner's ladder (BB / quinella / trifecta box / first-four box by the
$4 rule on the selections' prices) and a $1 win on the top selection.
Win bets settled at BSP (5% commission); exotics at the published dividend.
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import market_lab as M  # noqa: E402
import rq_form  # noqa: E402
from refit_full_history import FEATS, OTHER, softmax_by_race, fit, winner_ll  # noqa: E402
from p4_exotic_returns import settle  # noqa: E402

FORM = [f for f in FEATS if f not in ('distance_km', 'log_field_size')]


def design(lab, mask_fit):
    X = lab[FORM].to_numpy(float)
    miss = ~np.isfinite(X)
    med = np.nanmedian(X[mask_fit], 0)
    X = np.where(miss, med, X)
    flags = miss[:, [FORM.index(f) for f in OTHER[:6]]].astype(float)
    Z = np.column_stack([X, flags])
    mu, sd = Z[mask_fit].mean(0), Z[mask_fit].std(0)
    sd[sd == 0] = 1
    return (Z - mu) / sd


def main():
    lab = M.national('/home/claude/bfdata')
    lab = lab[np.isfinite(lab.bsp) & (lab.bb_off > 1)].reset_index(drop=True)
    tr = ((lab.date >= '2023-01-01') & (lab.date < '2026-01-01')).to_numpy()
    va = ((lab.date >= '2026-01-01') & (lab.date < '2026-07-01')).to_numpy()
    te = (lab.date >= '2026-07-09').to_numpy()
    Z = design(lab, tr)
    y, m = lab.y.to_numpy(), lab.market_probability.to_numpy()
    size = lab.groupby('WIN_MARKET_ID').horse.transform('size').to_numpy()
    uniform = 1 / size
    g_all = pd.factorize(lab.WIN_MARKET_ID)[0]
    gtr = pd.factorize(lab.WIN_MARKET_ID[tr])[0]
    w = fit(Z[tr], uniform[tr], y[tr], gtr, 100.0)
    form_logit = Z @ w
    f = softmax_by_race(form_logit, g_all)
    gva = pd.factorize(lab.WIN_MARKET_ID[va])[0]
    fva = softmax_by_race(form_logit[va], gva)
    res = minimize(lambda ab: winner_ll(softmax_by_race(ab[0] * np.log(m[va]) + ab[1] * np.log(fva), gva), y[va]).mean(),
                   [1.0, 0.1], method='Nelder-Mead')
    a, b = res.x
    lab['form_p'] = f
    lab['blend'] = softmax_by_race(a * np.log(m) + b * np.log(f), g_all)
    lab['heavy'] = softmax_by_race(a * np.log(m) + 2 * b * np.log(f), g_all)
    lab['value'] = lab.blend / m
    report = dict(form_only_valid_ll=round(float(winner_ll(fva, y[va]).mean()), 4),
                  market_valid_ll=round(float(winner_ll(m[va], y[va]).mean()), 4),
                  blend_exponents=dict(market=round(float(a), 3), form=round(float(b), 3)))
    # Dividend races
    t = lab[te]
    by = {(r.date, r.horse): r for r in t.itertuples()}
    import gzip
    stats = {}

    def add(name, stake, ret):
        s = stats.setdefault(name, dict(stake=0, ret=0.0, hits=0, curve=[]))
        s['stake'] += stake; s['ret'] += ret; s['hits'] += ret > 0; s['curve'].append(ret - stake)
    races = 0
    for path in sorted(Path('/home/claude/peres/pe-results').glob('*.json.gz')):
        for race in json.loads(gzip.decompress(path.read_bytes())):
            ran = [x for x in race.get('runners') or [] if x.get('status') == 'ran']
            ex = {d['code']: d for d in ((race.get('dividends') or {}).get('exotics') or [])}
            day = race['start_time'][:10]
            rows = [by.get((day, rq_form.fold(x['name']))) for x in ran]
            if len(ran) < 6 or not ex or any(r is None for r in rows) or len({r.WIN_MARKET_ID for r in rows}) != 1:
                continue
            races += 1
            nums = [x['number'] for x in ran]
            odds = np.array([r.bb_off for r in rows])
            for name, key in (('market', 'market_probability'), ('blend', 'blend'), ('form-heavy', 'heavy'), ('value', 'value')):
                score = np.array([getattr(r, key) for r in rows])
                order = list(np.argsort(-score))
                # Owner's ladder on the selections' prices.
                count = 1
                while count <= 3 and odds[order[count - 1]] < 4:
                    count += 1
                picks = [nums[i] for i in order[:count]]
                top = rows[order[0]]
                add(f'{name}: win on top selection (BSP)', 1, (top.bsp - 1) * 0.95 + 1 if top.y == 1 else 0.0)
                if count == 1:
                    add(f'{name}: ladder', 1, (top.bsp - 1) * 0.95 + 1 if top.y == 1 else 0.0)
                else:
                    code = {2: 'QN', 3: 'TF', 4: 'FF'}[count]
                    if code not in ex:
                        continue
                    if code == 'QN':
                        add(f'{name}: ladder', 1, settle(ex, 'QN', picks, False) or 0)
                    else:
                        combos = list(itertools.permutations(picks, count))
                        add(f'{name}: ladder', len(combos), sum(settle(ex, code, list(c), True) or 0 for c in combos))
    rows_out = []
    for name, s in sorted(stats.items()):
        c = np.array(s['curve']); rng = np.random.default_rng(8)
        boots = [c[rng.integers(0, len(c), len(c))].sum() / s['stake'] for _ in range(500)]
        rows_out.append(dict(strategy=name, bets=len(c), units=s['stake'], hit_races=s['hits'],
                             roi=round((s['ret'] - s['stake']) / s['stake'], 3),
                             ci95=[round(float(np.percentile(boots, 2.5)), 3), round(float(np.percentile(boots, 97.5)), 3)],
                             max_drawdown=round(M.drawdown(c), 1)))
    report.update(dividend_races=races, strategies=rows_out)
    return report


if __name__ == '__main__':
    print(json.dumps(main(), indent=1))
