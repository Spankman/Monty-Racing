"""Read-only count: do Krok results for 2015-2019 carry usable prices? Prints names, counts and aggregates only."""
import json, math, os, sys
from collections import Counter, defaultdict
from pathlib import Path
from operations.recovery_check import decryptor
from research.form_blend_dataset import load, num, TB_KINDS, betfair_month, horse_name

YEARS = ('2015', '2016', '2017', '2018', '2019', '2021')      # 2021 is an open development year, for comparison. 2024 on is never listed.
decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
S = defaultdict(Counter); keys = defaultdict(Counter); labels = defaultdict(Counter); over = defaultdict(list); bands = defaultdict(lambda: [0, 0, 0.0]); ll = defaultdict(list); krok21 = {}
try:
    for path in sorted(Path('private-krok/krok').glob('*/results.json.gz.cms')):
        y = path.parent.name[:4]
        assert y in YEARS, 'unlisted year'
        try: data = load(str(path), decrypt).get('data') or []
        except Exception as e: S[y]['bad ' + type(e).__name__] += 1; continue
        S[y]['days'] += 1
        for race in data:
            if str(race.get('race_type') or '').lower() not in TB_KINDS: S[y]['not thoroughbred'] += 1; continue
            country = str(race.get('country') or '').upper(); S[y]['country ' + (country or 'blank')] += 1
            if country not in ('AU', 'AUS', ''): continue
            S[y]['races'] += 1
            for k, v in race.items():
                if v not in (None, '', [], {}): keys[y]['race.' + k] += 1
            rows = race.get('runners') or race.get('results') or []
            live = [r for r in rows if isinstance(r, dict) and not r.get('scratched')]
            prices, wins = [], []
            for r in live:
                S[y]['runners'] += 1
                for k, v in r.items():
                    if v not in (None, '', [], {}): keys[y]['runner.' + k] += 1
                p = num(r.get('starting_price')); pos = num(r.get('finish_position') or r.get('position') or r.get('place'))
                if p and p > 1: S[y]['priced'] += 1; prices.append(p); wins.append(pos == 1)
                for k in r:
                    if 'source' in k.lower() and isinstance(r[k], str): labels[y][k + '=' + r[k][:30]] += 1
                if y == '2021' and p and p > 1: krok21[(str(race.get('local_date') or race.get('date'))[:10], horse_name(r.get('name') or r.get('horse_name') or ''))] = p
            if live and len(prices) == len(live) >= 5:
                S[y]['races fully priced'] += 1; t = sum(1 / p for p in prices); over[y].append(t)
                if sum(wins) == 1:
                    S[y]['priced races with one winner'] += 1
                    ll[y].append((-math.log(1 / prices[wins.index(True)] / t), math.log(len(prices)), wins[prices.index(min(prices))]))
                    for p, w in zip(prices, wins):
                        b = next(i for i, c in enumerate((3, 5, 10, 20, 50, 1e9)) if p < c); z = bands[y, b]; z[0] += 1; z[1] += w; z[2] += 1 / p / t
finally:
    cleanup()
# Is Krok's 2021 price the same thing as the price the form ledger already trusts?
pairs = []
for path in sorted(Path('private-betfair/betfair').glob('ANZ_Thoroughbreds_2021_*.csv.gz')):
    for day, races in betfair_month(str(path)).items():
        for race in races.values():
            for r in race['runners']:
                p = krok21.get((day, r['name']))
                if p and r['back'] and r['back'] > 1: pairs.append((math.log(p), math.log(r['back'])))
if pairs:
    n = len(pairs); mx, my = (sum(c) / n for c in zip(*pairs)); sx, sy = (math.sqrt(sum((p[i] - m) ** 2 for p in pairs) / n) for i, m in ((0, mx), (1, my)))
    gap = sorted(a - b for a, b in pairs)
    print('2021 Krok v Betfair: runners %d, correlation %.3f, median Krok/Betfair %.3f' % (n, sum((a - mx) * (b - my) for a, b in pairs) / n / sx / sy, math.exp(gap[n // 2])))
for y in YEARS:
    print('YEAR', y, json.dumps(S[y]))
    n = S[y]['runners'] or 1; m = S[y]['races'] or 1
    print('  filled %', json.dumps({k: round(100 * v / (n if k.startswith('runner') else m)) for k, v in sorted(keys[y].items())}))
    print('  labels', json.dumps(labels[y].most_common(8)))
    o = sorted(over[y])
    if o: print('  book total: p5 %.3f median %.3f p95 %.3f' % tuple(o[int(len(o) * q)] for q in (.05, .5, .95)))
    if ll[y]: k = len(ll[y]); print('  log-loss price %.4f, no-information %.4f, favourite wins %.1f%%, races %d' % (sum(a for a, _, _ in ll[y]) / k, sum(b for _, b, _ in ll[y]) / k, 100 * sum(c for *_, c in ll[y]) / k, k))
    print('  bands <3,<5,<10,<20,<50,50+:', [(z[0], z[1], round(z[2], 1)) for b in range(6) for z in [bands[y, b]]])
