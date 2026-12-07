"""PRICE-01 analysis (research/PRICE_INTELLIGENCE_PREREGISTRATION.md). Derived aggregates only.

Runs inside GitHub Actions: decrypts the encrypted price tape with the owner recovery secrets, computes
H1-H4 exactly as registered on 7 Dec 2026, and prints/stores aggregate numbers. No provider calls.
Must be reviewed before its first run on post-registration data (registration section 7).
"""
import argparse
import gzip
import json
import math
import os
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone

from operations.quote_archive import MAX_AGE_SECONDS, family, summarize

FIRST_DAY = '2026-12-08'
D_WINDOW = (20, 60)      # minutes to advertised start
C_WINDOW = (0, 15)
MIN_FAMILIES = 3
ROUGHIE = 10.0
OUTLIER = 1.10


def ts(text):
    return datetime.fromisoformat(str(text).replace('Z', '+00:00'))


def fresh(book):
    return (book.get('win_price') or 0) > 1 and not book.get('stale') and (book.get('age_seconds') or 1e9) <= MAX_AGE_SECONDS


def board_races(board):
    if isinstance(board, dict):
        board = board.get('races') or board.get('data') or []
    return board if isinstance(board, list) else []


def timelines(reads):
    """race_id -> list of (read_at, minutes_to_start, race summary), in read order."""
    out = defaultdict(list)
    for read in sorted(reads, key=lambda r: r.get('read_at', '')):
        if 'board' not in read:
            continue
        at = ts(read['read_at'])
        for race in summarize(dict(board=board_races(read['board'])))['races']:
            if not race.get('race_id') or not race.get('start_time'):
                continue
            mts = (ts(race['start_time']) - at).total_seconds() / 60
            out[race['race_id']].append((at, mts, race))
    return out


def consensus(race, exclude_family=None):
    """Runner number -> consensus fair probability, or None when fewer than 3 independent complete families."""
    active = [r for r in race['runners'] if not r['scratched']]
    per_family = {}
    for book in race.get('books_complete_fresh') or []:
        fam = family(book)
        if fam == exclude_family or fam in per_family:
            continue
        inv = {str(r['number']): 1 / r['books'][book]['win_price'] for r in active}
        total = sum(inv.values())
        per_family[fam] = {k: v / total for k, v in inv.items()}
    if len(per_family) < MIN_FAMILIES:
        return None
    avg = {k: sum(f[k] for f in per_family.values()) / len(per_family) for k in next(iter(per_family.values()))}
    total = sum(avg.values())
    return {k: v / total for k, v in avg.items()}


def best_quote(runner):
    books = [(b['win_price'], k) for k, b in runner['books'].items() if fresh(b)]
    return max(books) if books else None


def pick(timeline):
    d = next((o for o in timeline if D_WINDOW[0] <= o[1] <= D_WINDOW[1]), None)
    c = next((o for o in reversed(timeline) if C_WINDOW[0] <= o[1] <= C_WINDOW[1]
              and not o[2].get('market_closed_at')), None)
    return d, c


def next_read(timeline, d):
    i = timeline.index(d)
    return timeline[i + 1] if i + 1 < len(timeline) else None


def evaluate(reads):
    """Per-race rows for H1-H4 plus an exclusion count, following the registration's fixed definitions."""
    rows, excluded = defaultdict(list), defaultdict(int)
    for race_id, tl in timelines(reads).items():
        d, c = pick(tl)
        if not d or not c:
            excluded['no valid D or C'] += 1
            continue
        rd, rc = d[2], c[2]
        if {str(x) for x in rd.get('scratchings') or []} != {str(x) for x in rc.get('scratchings') or []}:
            excluded['scratching between D and C'] += 1
            continue
        cd, cc = consensus(rd), consensus(rc)
        if not cd or not cc:
            excluded['fewer than 3 independent families'] += 1
            continue
        day = d[0].astimezone(timezone.utc).date().isoformat()
        ranked = sorted(cd.items(), key=lambda kv: -kv[1])
        if len(ranked) > 1 and math.isclose(ranked[0][1], ranked[1][1]):
            excluded['tied market top pick'] += 1
            continue
        runners_d = {str(r['number']): r for r in rd['runners'] if not r['scratched']}
        runners_c = {str(r['number']): r for r in rc['runners'] if not r['scratched']}
        nxt = next_read(tl, d)
        runners_n = {str(r['number']): r for r in nxt[2]['runners']} if nxt else {}

        def clv_row(number):
            best = best_quote(runners_d[number])
            if not best:
                return None
            price, book = best
            close = consensus(rc, exclude_family=family(book)) or cc
            later = (runners_n.get(number) or {}).get('books', {}).get(book)
            survived = bool(later and fresh(later) and later['win_price'] >= price)
            return dict(day=day, clv=price * close[number] - 1, survived=survived, book=book)

        mtp = ranked[0][0]
        row = clv_row(mtp)
        if row:
            rows['H1'].append(row)
        for number, prob in cd.items():
            if 1 / prob >= ROUGHIE and number in runners_c:
                r = clv_row(number)
                if r:
                    rows['H2'].append(r)
        for number, label in [(mtp, 'MTP')] + [(n, 'R10') for n, p in cd.items() if 1 / p >= ROUGHIE]:
            moves = [math.log(runners_c[number]['books'][k]['win_price'] / b['win_price'])
                     for k, b in runners_d[number]['books'].items()
                     if number in runners_c and fresh(b) and fresh(runners_c[number]['books'].get(k, {}))]
            if moves:
                rows['H3_' + label].append(dict(day=day, drift=sum(moves) / len(moves)))
        for number, r in runners_d.items():
            for book, b in r['books'].items():
                loo = consensus(rd, exclude_family=family(book))
                if not fresh(b) or not loo or number not in cc:
                    continue
                if b['win_price'] > OUTLIER / loo[number]:
                    closing = consensus(rc, exclude_family=family(book)) or cc
                    rows['H4'].append(dict(day=day, toward=1 / closing[number] > 1 / loo[number],
                                           clv=b['win_price'] * closing[number] - 1))
    return rows, dict(excluded)


def outlier_share(race):
    """(outliers, fresh quotes) where a quote is >10% above its leave-one-out consensus fair price."""
    hits = total = 0
    for r in race['runners']:
        if r['scratched']:
            continue
        for book, b in r['books'].items():
            loo = consensus(race, exclude_family=family(book))
            if fresh(b) and loo and str(r['number']) in loo:
                total += 1
                hits += b['win_price'] > OUTLIER / loo[str(r['number'])]
    return hits, total


def secondary(reads):
    """Amendment 1: H5 (late scratchings) and H6 (track condition changes). Exploratory, descriptive."""
    rows = defaultdict(list)
    tls = timelines(reads)
    changes = {}
    for race_id, tl in tls.items():
        for at, mts, race in tl:
            changed = race.get('track_condition_changed_at')
            if changed:
                changes.setdefault(race['meeting'], ts(changed))
        for (a, _, ra), (b, _, rb) in zip(tl, tl[1:]):
            new_scratch = {str(x) for x in rb.get('scratchings') or []} - {str(x) for x in ra.get('scratchings') or []}
            hits, total = outlier_share(rb)
            if total:
                rows['H5_after' if new_scratch else 'H5_baseline'].append(
                    dict(day=b.astimezone(timezone.utc).date().isoformat(), v=hits / total))
    for race_id, tl in tls.items():
        d, c = pick(tl)
        if not d or not c:
            continue
        change = changes.get(d[2]['meeting'])
        if not change:
            continue
        cd = consensus(d[2])
        if not cd:
            continue
        mtp = max(cd, key=cd.get)
        rd = {str(r['number']): r for r in d[2]['runners']}
        rc = {str(r['number']): r for r in c[2]['runners']}
        moves = [abs(math.log(rc[mtp]['books'][k]['win_price'] / bk['win_price']))
                 for k, bk in rd.get(mtp, {}).get('books', {}).items()
                 if mtp in rc and fresh(bk) and fresh(rc[mtp]['books'].get(k, {}))]
        if moves:
            after = ts(d[2]['start_time']) > change
            day = d[0].astimezone(timezone.utc).date().isoformat()
            rows['H6_after' if after else 'H6_before'].append(dict(day=day, v=sum(moves) / len(moves)))
    return {k: boot(v, 'v') for k, v in rows.items()}


def boot(rows, key, n=2000, seed=7):
    """Mean and day-clustered 95% percentile interval, plus the bootstrap share at or below zero."""
    if not rows:
        return None
    by_day = defaultdict(list)
    for r in rows:
        by_day[r['day']].append(r[key])
    days, rng, means = sorted(by_day), random.Random(seed), []
    for _ in range(n):
        sample = [v for d in rng.choices(days, k=len(days)) for v in by_day[d]]
        means.append(sum(sample) / len(sample))
    means.sort()
    flat = [v for d in days for v in by_day[d]]
    return dict(n=len(flat), days=len(days), mean=sum(flat) / len(flat),
                lo=means[int(0.025 * n)], hi=means[int(0.975 * n) - 1], p_le_0=sum(m <= 0 for m in means) / n)


def holm(pvals):
    order = sorted(pvals, key=pvals.get)
    out, running = {}, 0
    for i, k in enumerate(order):
        running = max(running, min(1, (len(order) - i) * pvals[k]))
        out[k] = running
    return out


def report(rows, excluded, interim=False):
    h1 = boot(rows['H1'], 'clv')
    h1x = boot([r for r in rows['H1'] if r['survived']], 'clv')
    out = dict(schema='monty.price01.v1', interim=interim, excluded=excluded,
               H1=h1, H1_executable=h1x, H1_survival=(sum(r['survived'] for r in rows['H1']) / len(rows['H1'])) if rows['H1'] else None,
               H2=boot(rows['H2'], 'clv'),
               H3_MTP=boot(rows['H3_MTP'], 'drift'), H3_R10=boot(rows['H3_R10'], 'drift'),
               H4_toward=boot([dict(day=r['day'], v=float(r['toward'])) for r in rows['H4']], 'v'),
               H4_clv=boot(rows['H4'], 'clv'),
               book_share={b: c / len(rows['H1']) for b, c in
                           sorted(__import__('collections').Counter(r['book'] for r in rows['H1']).items())} if rows['H1'] else {})
    p = {k: out[k]['p_le_0'] for k in ('H1', 'H2', 'H4_clv') if out.get(k)}
    if out.get('H3_MTP'):
        p['H3_MTP'] = 1 - out['H3_MTP']['p_le_0']           # H3 expects MTP to shorten (negative drift)
    out['holm_adjusted'] = holm(p) if p else {}
    if h1:
        supported = h1['lo'] > 0 and bool(h1x) and h1x['mean'] > 0
        futile = h1['mean'] <= 0 and h1['hi'] < 0.01
        out['decision'] = ('H1 SUPPORTED' if supported else 'H1 FUTILE (stop)' if interim and futile
                           else 'H1 NOT SUPPORTED' if not interim else 'CONTINUE')
        out['minimum_sample_met'] = h1['n'] >= 300
    return out


def load(sink, days):
    """Decrypt every tape file for the given days (inside Actions only)."""
    from operations.recovery_check import decryptor
    decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    reads = []
    try:
        for day in days:
            listing = sink.api(f'contents/price-tape/{day}?ref={sink.branch}', optional=True) or []
            for name in sorted(item['name'] for item in listing if isinstance(item, dict)):
                if name.endswith('.json.gz.cms'):
                    reads += json.loads(gzip.decompress(decrypt(sink.read(f'price-tape/{day}/{name}'))))
    finally:
        cleanup()
    return reads


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--through', required=True, help='last day to include (YYYY-MM-DD)')
    parser.add_argument('--interim', action='store_true')
    args = parser.parse_args(argv)
    from datetime import date, timedelta
    from operations.private_delivery import Sink
    sink = Sink(branch='price-tape')
    start, end = date.fromisoformat(FIRST_DAY), date.fromisoformat(args.through)
    days = [(start + timedelta(n)).isoformat() for n in range((end - start).days + 1)]
    reads = load(sink, days)
    rows, excluded = evaluate(reads)
    out = report(rows, excluded, interim=args.interim)
    out['secondary_amendment_1'] = secondary(reads)
    out.update(first_day=FIRST_DAY, through=args.through)
    text = json.dumps(out, indent=1)
    print(text)
    sink.commit({f'analysis/price01-{args.through}{"-interim" if args.interim else ""}.json': text.encode()},
                message='PRICE-01 aggregate analysis [skip ci]')
    return 0


if __name__ == '__main__':
    sys.exit(main())
