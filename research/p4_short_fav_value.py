"""Short-favourite races (favourite < $4): which exotic structure gives the best value?

Owner question (4 Dec 22:58): replace the $4 progression with the best-value
bet when the favourite is under $4. Races: PuntersEdge tote dividends
2026-07-09..12-03 joined to Betfair win/place markets (decision = scheduled
off; favourite = shortest exchange price). $1 per combination, published
dividends. Halves: Jul-Sep vs Oct-Dec. Many structures are compared, so a
single positive interval is not proof.
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import market_lab as M  # noqa: E402
from p4_exotic_returns import races, settle, tri_probs, quin, PLACE  # noqa: E402


def box(ex, code, picks, size):
    return sum(settle(ex, code, list(c), True) or 0 for c in itertools.permutations(picks, size)), \
        len(list(itertools.permutations(picks, size)))


def standout(ex, code, first, others, size):
    combos = [(first,) + c for c in itertools.permutations(others, size - 1)]
    return sum(settle(ex, code, list(c), True) or 0 for c in combos), len(combos)


def main():
    stats = {}

    def add(name, half, stake, ret):
        s = stats.setdefault(name, dict(stake=0, ret=0.0, hits=0, curve=[], halves=[[0, 0.0], [0, 0.0]]))
        s['stake'] += stake; s['ret'] += ret; s['hits'] += ret > 0; s['curve'].append(ret - stake)
        s['halves'][half][0] += stake; s['halves'][half][1] += ret
    n = 0
    for r in races():
        p, q, nums, ex = r['p'], r['q'], r['numbers'], r['ex']
        rank = list(np.argsort(-p)); odds = 1 / p
        if odds[rank[0]] >= 4 or len(p) < 6:
            continue
        n += 1
        half = int(r['day'] >= '2026-10-01')
        t = [nums[i] for i in rank]
        short = [odds[i] < 4 for i in rank[:3]]
        # Current ladder (best bet = favourite): QN if 2nd >= $4; TF box if top two short; FF box if top three short.
        if 'QN' in ex and not short[1]:
            add('Current $4 ladder', half, 1, settle(ex, 'QN', t[:2], False) or 0)
        elif 'TF' in ex and short[1] and not short[2]:
            ret, k = box(ex, 'TF', t[:3], 3); add('Current $4 ladder', half, k, ret)
        elif 'FF' in ex and all(short):
            ret, k = box(ex, 'FF', t[:4], 4); add('Current $4 ladder', half, k, ret)
        if 'QN' in ex:
            add('QN fav + 2nd', half, 1, settle(ex, 'QN', t[:2], False) or 0)
            add('QN fav with 2nd-4th (3 combos)', half, 3, sum(settle(ex, 'QN', [t[0], x], False) or 0 for x in t[1:4]))
            add('QN box 2nd-4th, fav out (3 combos)', half, 3, sum(settle(ex, 'QN', list(c), False) or 0 for c in itertools.combinations(t[1:4], 2)))
        if 'TF' in ex:
            ret, k = box(ex, 'TF', t[:3], 3); add('TF box top 3 (6)', half, k, ret)
            ret, k = standout(ex, 'TF', t[0], t[1:4], 3); add('TF fav 1st, 2nd-4th (6)', half, k, ret)
            ret, k = standout(ex, 'TF', t[0], t[1:5], 3); add('TF fav 1st, 2nd-5th (12)', half, k, ret)
            ret, k = box(ex, 'TF', t[1:4], 3); add('TF box 2nd-4th, fav out (6)', half, k, ret)
            model = tri_probs(p, p ** PLACE[0] * q ** PLACE[1], p ** PLACE[2] * q ** PLACE[3])
            best = sorted(model, key=model.get, reverse=True)[:4]
            add('TF model top 4 combos (4)', half, 4, sum(settle(ex, 'TF', [nums[i] for i in c], True) or 0 for c in best))
        if 'FF' in ex:
            ret, k = box(ex, 'FF', t[:4], 4); add('FF box top 4 (24)', half, k, ret)
            ret, k = standout(ex, 'FF', t[0], t[1:4], 4); add('FF fav 1st, 2nd-4th (6)', half, k, ret)
            ret, k = standout(ex, 'FF', t[0], t[1:5], 4); add('FF fav 1st, 2nd-5th (24)', half, k, ret)
    rows = []
    for name, s in stats.items():
        c = np.array(s['curve']); rng = np.random.default_rng(4)
        boots = [c[rng.integers(0, len(c), len(c))].sum() / s['stake'] for _ in range(500)]
        rows.append(dict(strategy=name, races=len(c), units=s['stake'], hit_races=s['hits'],
                         roi=round((s['ret'] - s['stake']) / s['stake'], 3),
                         ci95=[round(float(np.percentile(boots, 2.5)), 3), round(float(np.percentile(boots, 97.5)), 3)],
                         roi_jul_sep=round(s['halves'][0][1] / s['halves'][0][0] - 1, 3) if s['halves'][0][0] else None,
                         roi_oct_dec=round(s['halves'][1][1] / s['halves'][1][0] - 1, 3) if s['halves'][1][0] else None,
                         max_drawdown=round(M.drawdown(c), 1)))
    return dict(short_fav_races=n, strategies=sorted(rows, key=lambda r: -r['roi']))


if __name__ == '__main__':
    print(json.dumps(main(), indent=1))
