"""Pool-bias check (owner request 7 Dec 2026 22:12): are TAB place and exotic tote pools systematically
mispriced relative to the win market? Exploratory, derived aggregates only, inside GitHub Actions.

Data: encrypted PuntersEdge results (pe-results-research, Jul-Dec 2026): SP for every runner, finishing
positions, tote dividends. Market fair win probabilities = SP de-margined proportionally. Harville gives the
fair chance of each place/combination. A structural rule (decided from SP ranks only, before the race) is
"backed" in every eligible race; return = dividends collected / units staked.
Develop on Jul-Sep; anything that looks positive must repeat on Oct-Dec before it means anything.
"""
import gzip
import json
import os
import random
import sys
from collections import defaultdict
from itertools import permutations

SPLIT = '2026-10-01'


def harville_top(p, k):
    """P(runner i finishes in the top k) under Harville, for every runner."""
    n = len(p)
    out = [0.0] * n
    def rec(prob, used, depth):
        if depth == k:
            return
        rest = 1 - sum(p[j] for j in used)
        for i in range(n):
            if i in used or rest <= 0:
                continue
            q = prob * p[i] / rest
            out[i] += q
            rec(q, used | {i}, depth + 1)
    rec(1.0, frozenset(), 0)
    return out


def races_from(payload):
    for race in payload:
        if race.get('country') != 'AU' or race.get('category') != 'horse' or race.get('status') != 'final':
            continue
        ran = [r for r in race.get('runners', []) if r.get('status') == 'ran']
        if len(ran) < 5 or any(not isinstance(r.get('sp'), (int, float)) or r['sp'] <= 1 for r in ran):
            continue
        if any(r.get('dead_heat') for r in race['runners']):
            continue
        order = [str(r['number']) for r in sorted((r for r in ran if isinstance(r.get('position'), int)),
                                                   key=lambda r: r['position'])]
        if len(order) < 4:
            continue
        yield race, ran, order


def dividends(race):
    by = defaultdict(list)
    d = race.get('dividends') or {}
    for code, rows in d.items():
        if isinstance(rows, list):
            for e in rows:
                if isinstance(e, dict):
                    by[e.get('code') or code].append(e)
    return by


def first_product(rows):
    return sorted(rows, key=lambda e: str(e.get('product')))[0] if rows else None


def analyse(payloads):
    codes = defaultdict(int)
    res = defaultdict(lambda: defaultdict(list))   # rule -> period -> [(day, stake, ret)]
    calib = defaultdict(lambda: [0.0, 0.0, 0])     # place band -> [expected, actual, n]
    for day, payload in payloads:
        period = 'develop' if day < SPLIT else 'check'
        for race, ran, order in races_from(payload):
            divs = dividends(race)
            for c in divs:
                codes[c] += 1
            ranked = sorted(ran, key=lambda r: r['sp'])
            nums = [str(r['number']) for r in ranked]
            inv = [1 / r['sp'] for r in ranked]
            p = [x / sum(inv) for x in inv]
            n = len(nums)
            # place pool (3 places for 8+ runners, 2 for 5-7)
            places = 3 if n >= 8 else 2
            prow = divs.get('PLC') or divs.get('PLACE') or divs.get('place')
            if prow:
                paid = {str(e.get('runner') or e.get('number') or e.get('selection')): float(e['amount'])
                        for e in prow if e.get('amount') is not None}
                top = harville_top(p, places)
                for i, num in enumerate(nums):
                    band = 'fav' if i == 0 else '2nd-3rd fav' if i < 3 else '$5-10' if ranked[i]['sp'] < 10 else '$10+'
                    ret = paid.get(num, 0.0) if num in order[:places] else 0.0
                    res[f'PLACE {band}'][period].append((day, 1.0, ret))
                    if num in order[:places] and num in paid:
                        calib[band][0] += top[i] * paid[num]
                    calib[band][1] += ret
                    calib[band][2] += 1
            # quinella: every pair among the top 5 SP ranks
            qn = first_product(divs.get('QN', []))
            if qn:
                for a in range(5):
                    for b in range(a + 1, 5):
                        if b >= n:
                            continue
                        hit = {nums[a], nums[b]} == set(order[:2])
                        res[f'QN ranks {a + 1}+{b + 1}'][period].append((day, 1.0, float(qn['amount']) if hit else 0.0))
            # exacta: every ordered pair among SP ranks 1-4 (tests "favourite runs second")
            ex = first_product(divs.get('EX', []))
            if ex and n >= 4:
                for perm in permutations(range(4), 2):
                    hit = [nums[i] for i in perm] == order[:2]
                    res['EX ' + '-'.join(str(i + 1) for i in perm)][period].append((day, 1.0, float(ex['amount']) if hit else 0.0))
            # trifecta straight: every ordering of SP ranks 1-4
            tf = first_product(divs.get('TF', []))
            if tf and n >= 4:
                for perm in permutations(range(4), 3):
                    hit = [nums[i] for i in perm] == order[:3]
                    res['TF ' + '-'.join(str(i + 1) for i in perm)][period].append((day, 1.0, float(tf['amount']) if hit else 0.0))
    return codes, res, calib


def roi(rows, boot=1000, seed=3):
    if not rows:
        return None
    st = sum(s for _, s, _ in rows); rt = sum(r for _, _, r in rows)
    by = defaultdict(list)
    for d, s, r in rows:
        by[d].append((s, r))
    days, rng, outs = sorted(by), random.Random(seed), []
    for _ in range(boot):
        smp = [x for d in rng.choices(days, k=len(days)) for x in by[d]]
        outs.append(sum(r for _, r in smp) / sum(s for s, _ in smp) - 1)
    outs.sort()
    return dict(bets=len(rows), hits=sum(r > 0 for _, _, r in rows), roi=round(rt / st - 1, 4),
                lo=round(outs[int(.025 * boot)], 4), hi=round(outs[int(.975 * boot) - 1], 4))


def main():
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
    codes, res, calib = analyse(sorted(payloads))
    out = dict(days=len(payloads), dividend_codes=dict(codes),
               rules={k: {per: roi(v) for per, v in d.items()} for k, d in sorted(res.items())},
               place_calibration={b: dict(n=v[2], harville_expected_return=round(v[0] / v[2] - 1, 4) if v[2] else None,
                                          actual_return=round(v[1] / v[2] - 1, 4) if v[2] else None)
                                  for b, v in calib.items()})
    print('POOL_BIAS_RESULT ' + json.dumps(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
