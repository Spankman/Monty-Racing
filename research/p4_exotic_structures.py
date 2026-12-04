"""P4c exotic structures with verified dividends (research, no new data).

Same races as research/p4_exotic_returns.py (PuntersEdge dividends Jul–Dec 2026
joined to Betfair win/place markets). Tests structures built from the place
market rather than the win ranking alone:
  * place-roughie: the $10+ runner whose place-market probability is highest
    relative to its win probability ("can fill a placing")
  * vulnerable favourite: place-market probability of placing below 0.85x the
    Harville placing probability implied by the win market
Strategies ($1 per combination, published tote dividends):
  TF top-3 box (baseline); TF 1-2 standout with place-roughie third (2 combos);
  TF top-3 box swapping a vulnerable favourite for the place-roughie;
  QN favourite + place-roughie; QN top pair (baseline).
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import market_lab as M  # noqa: E402
from p4_exotic_returns import races, settle  # noqa: E402


def main():
    stats = {}

    def add(name, stake, ret):
        s = stats.setdefault(name, dict(stake=0, ret=0.0, hits=0, curve=[]))
        s['stake'] += stake; s['ret'] += ret; s['hits'] += ret > 0; s['curve'].append(ret - stake)
    for r in races():
        p, q, nums, ex = r['p'], r['q'], r['numbers'], r['ex']
        rank = list(np.argsort(-p))
        odds = 1 / p
        rough = [i for i in range(len(p)) if odds[i] >= 10]
        if not rough:
            continue
        pr = max(rough, key=lambda i: q[i] / p[i])
        fav = rank[0]
        places = 2 if len(p) <= 7 else 3
        from p4_exotic_returns import tri_probs
        hv = tri_probs(p, p, p)
        harville_place = sum(v for k, v in hv.items() if fav in k[:places])
        vulnerable = q[fav] < 0.85 * harville_place   # place market rates its placing chance well below the win market
        top = [nums[i] for i in rank]
        if 'TF' in ex:
            add('TF top-3 box (baseline)', 6, sum(settle(ex, 'TF', list(c), True) or 0 for c in itertools.permutations(top[:3])))
            two = top[:2]
            add('TF 1-2 standout, place-roughie 3rd', 2,
                sum(settle(ex, 'TF', [a, b, nums[pr]], True) or 0 for a, b in itertools.permutations(two)))
            box = ([nums[pr]] + top[1:3]) if vulnerable and nums[pr] not in top[:3] else top[:3]
            add('TF top-3 box, vulnerable fav swapped for place-roughie', 6,
                sum(settle(ex, 'TF', list(c), True) or 0 for c in itertools.permutations(box)))
        if 'QN' in ex:
            add('QN top pair (baseline)', 1, settle(ex, 'QN', top[:2], False) or 0)
            add('QN favourite + place-roughie', 1, settle(ex, 'QN', [top[0], nums[pr]], False) or 0)
    rows = []
    for name, s in stats.items():
        c = np.array(s['curve']); rng = np.random.default_rng(2)
        boots = [c[rng.integers(0, len(c), len(c))].sum() / s['stake'] for _ in range(400)]
        rows.append(dict(strategy=name, races=len(c), units=s['stake'], hit_races=s['hits'], net=round(s['ret'] - s['stake'], 1),
                         roi=round((s['ret'] - s['stake']) / s['stake'], 4),
                         roi_ci95=[round(float(np.percentile(boots, 2.5)), 3), round(float(np.percentile(boots, 97.5)), 3)],
                         max_drawdown=round(M.drawdown(c), 1)))
    return rows


if __name__ == '__main__':
    print(json.dumps(main(), indent=1))
