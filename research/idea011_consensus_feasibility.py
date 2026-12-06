"""IDEA-011 feasibility: independent bookmaker consensus from the private price tape (no provider calls).

Usage (inside a folder of price-tape *.json.gz copies from the private archive `price-tape` branch):
    python research/idea011_consensus_feasibility.py /path/to/tape
Prints aggregates only (no licensed raw prices).
"""
import collections
import glob
import gzip
import itertools
import json
import math
import statistics as st
import sys

MAX_AGE = 300


def reads(folder):
    for p in sorted(glob.glob(folder + '/*.gz')):
        d = json.load(gzip.open(p))
        for snap in (d if isinstance(d, list) else [d]):
            yield snap['read_at'], snap['board']


def fresh_book_prices(race):
    """{book: {runner_number: win_price}} for books quoting EVERY runner freshly (complete field)."""
    runners = [r for r in race['runners'] if str(r.get('number')) not in {str(s) for s in (race.get('scratchings') or [])}]
    out = collections.defaultdict(dict)
    for r in runners:
        for b in r.get('bookmakers') or []:
            if b.get('win_price') and not b.get('stale') and (b.get('age_seconds') or 1e9) <= MAX_AGE:
                out[b['key']][str(r['number'])] = float(b['win_price'])
    n = len(runners)
    return {k: v for k, v in out.items() if len(v) == n and n >= 4}


def norm(prices):
    inv = {k: 1 / v for k, v in prices.items()}
    s = sum(inv.values())
    return {k: x / s for k, x in inv.items()}, s


def main(folder):
    races = []
    for read_at, board in reads(folder):
        for race in board:
            if race.get('refresh_tier') == 'live':
                races.append((read_at, race))
    print('live-tier race reads', len(races))
    # 1. mirror detection: share of identical win prices per book pair
    same, both = collections.Counter(), collections.Counter()
    books_per_race = []
    for _, race in races:
        bp = fresh_book_prices(race)
        books_per_race.append(len(bp))
        for a, b in itertools.combinations(sorted(bp), 2):
            for k in bp[a]:
                both[(a, b)] += 1
                same[(a, b)] += bp[a][k] == bp[b][k]
    print('complete fresh books per race: median', st.median(books_per_race), 'min', min(books_per_race), 'max', max(books_per_race))
    pairs = sorted(((same[p] / both[p], p) for p in both if both[p] >= 50), reverse=True)
    print('most similar book pairs (share identical prices):')
    for share, p in pairs[:8]:
        print(f'  {p[0]}–{p[1]}: {share:.0%} of {both[p]}')
    mirrors = {p for share, p in pairs if share >= 0.9}
    group = {}
    for a, b in mirrors:
        g = group.get(a) or group.get(b) or {a, b}
        g |= {a, b}
        for x in g:
            group[x] = g

    def family(b):
        return frozenset(group.get(b, {b}))

    # 2. margins and leave-one-out consensus edges
    margins = collections.defaultdict(list)
    edges, abstain = [], 0
    by_race = collections.defaultdict(list)
    for read_at, race in races:
        bp = fresh_book_prices(race)
        normed = {}
        for b, prices in bp.items():
            normed[b], s = norm(prices)
            margins[b].append(s - 1)
        for b in bp:
            others = {x for x in bp if family(x) != family(b)}
            if len({family(x) for x in others}) < 3:
                abstain += 1
                continue
            reps = {}
            for x in others:   # one representative per family
                reps.setdefault(family(x), x)
            cons = {k: st.mean(normed[x][k] for x in reps.values()) for k in bp[b]}
            tot = sum(cons.values())
            for k, price in bp[b].items():
                e = price * cons[k] / tot - 1
                edges.append(e)
                by_race[race['race_id']].append((read_at, b, k, price, e))
    print('book margins (median overround):', {b: f'{st.median(m):.1%}' for b, m in sorted(margins.items(), key=lambda x: st.median(x[1]))})
    print('book-runner quotes evaluated', len(edges), 'abstained (fewer than 3 independent families)', abstain)
    for t in (0.0, 0.05, 0.10, 0.20):
        print(f'  share of quotes above consensus fair price by >{t:.0%}: {sum(e > t for e in edges) / len(edges):.1%}')
    # 3. persistence: does an above-consensus price shorten at the next read of the same race?
    moved = collections.defaultdict(list)
    for rid, rows in by_race.items():
        times = sorted({r[0] for r in rows})
        if len(times) < 2:
            continue
        first, later = times[0], times[-1]
        now = {(b, k): (p, e) for t, b, k, p, e in rows if t == first}
        nxt = {(b, k): p for t, b, k, p, e in rows if t == later}
        for key, (p, e) in now.items():
            if key in nxt:
                bucket = 'above +10%' if e > 0.10 else 'above +5–10%' if e > 0.05 else 'at/below consensus'
                moved[bucket].append(math.log(nxt[key] / p))
    for bucket, ch in moved.items():
        print(f'  {bucket}: n={len(ch)}, median log price change at next read {st.median(ch):+.3f}, shortened {sum(c < -0.02 for c in ch) / len(ch):.0%}')
    print('mirror families used:', sorted({tuple(sorted(g)) for g in group.values()}))


if __name__ == '__main__':
    main(sys.argv[1])
