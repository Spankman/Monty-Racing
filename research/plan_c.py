"""FORM Plan C (results-availability assumption) -- owner decision 14 Dec 2026 (#560).

Reuses the frozen FORM Plan B specification (research/FORM_PLAN_B_PREREG_20261212.md, Work 17a8ee7) unchanged except
for one stated assumption: a prior start's official result, margin, SP and comment are treated as available from the
day after that race (same-day starts excluded). Runs only inside GitHub Actions on encrypted inputs.

Three stages, each a separate dispatch, in order:
  freeze    inputs only: admitted cohort manifest + SHA-256 of manifest, spec and this script (no labels read)
  fit       requires --manifest-sha; reads development (Jun-Aug) winners only; fits the two form arms; prints weights
            and their SHA-256 (no holdout labels read)
  evaluate  requires --manifest-sha and --weights-sha; reads holdout (Sep-Nov) winners once; reports the arms
Outputs are aggregates only.
"""
import argparse
import csv
import glob
import gzip
import hashlib
import json
import math
import os
import random
import sys

DEV = ('2026-06', '2026-07', '2026-08')
HOLDOUT = ('2026-09', '2026-10', '2026-11')
L2 = 0.01
NUMERIC = ('days_since', 'pct_last1', 'pct_last3', 'pct_last5', 'margin_last3')     # may be missing -> indicator
COUNTS = ('observed_last1', 'observed_last3', 'observed_last5', 'missing_last1', 'missing_last3', 'missing_last5')
SPEC = 'research/FORM_PLAN_C_PREREG_20261214.md'


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def load_races(src, decrypt):
    races = []
    for path in sorted(glob.glob(os.path.join(src, 'features-2026-*.jsonl.gz.cms'))):
        body = gzip.decompress(decrypt(open(path, 'rb').read())).decode()
        races += [json.loads(line) for line in body.splitlines() if line.strip()]
    return races


def admitted(races):
    """Plan B admission screen on inputs only: complete Betfair roster, >=70% prior history, whole field."""
    out = []
    for r in races:
        bf = r.get('betfair') or {}
        if r['day'][:7] not in DEV + HOLDOUT or not (bf.get('roster_complete') and r.get('history_ok') and r.get('whole_field')):
            continue
        runners = [o for o in r['runners'] if o.get('selection_id')]
        if len(runners) < 2:
            continue
        out.append(dict(race_id=r['race_id'], day=r['day'], market_id=bf['market_id'],
                        runners=sorted(runners, key=lambda o: str(o['selection_id'])),
                        market=bf['market_baseline']['probability']))
    return out


def manifest_bytes(cohort):
    rows = [dict(race_id=c['race_id'], market_id=c['market_id'], runners=[str(o['selection_id']) for o in c['runners']])
            for c in sorted(cohort, key=lambda c: c['race_id'])]
    return json.dumps(rows, separators=(',', ':'), sort_keys=True).encode()


def raw_row(o):
    f = o['features']
    row = [math.log1p(f.get('prior_starts') or 0)]
    for k in NUMERIC:
        v = f.get(k)
        if k == 'days_since' and v is not None:
            v = math.log1p(max(v, 0))
        row.append(v)
    row += [float(f.get(k) or 0) for k in COUNTS]
    return row


def design(cohort, stats=None):
    """Median-impute (development runners), missing indicators, development mean/SD scaling."""
    rows = [raw_row(o) for c in cohort for o in c['runners']]
    if stats is None:
        cols = list(zip(*rows))
        med = [sorted(x for x in col if x is not None)[len([x for x in col if x is not None]) // 2]
               if any(x is not None for x in col) else 0.0 for col in cols]
        filled = [[(med[j] if v is None else v) for j, v in enumerate(r)] + [float(r[1 + i] is None) for i in range(len(NUMERIC))]
                  for r in rows]
        cols = list(zip(*filled))
        mean = [sum(c) / len(c) for c in cols]
        sd = [math.sqrt(sum((x - m) ** 2 for x in c) / len(c)) or 1.0 for c, m in zip(cols, mean)]
        stats = dict(median=med, mean=mean, sd=sd)
    med, mean, sd = stats['median'], stats['mean'], stats['sd']
    out, i = [], 0
    for c in cohort:
        block = []
        for o in c['runners']:
            r = rows[i]; i += 1
            x = [(med[j] if v is None else v) for j, v in enumerate(r)] + [float(r[1 + k] is None) for k in range(len(NUMERIC))]
            block.append([(v - m) / s for v, m, s in zip(x, mean, sd)])
        out.append(block)
    return out, stats


def offsets(c):
    return [math.log(max(c['market'].get(str(o.get('number')), 1e-6), 1e-6)) for o in c['runners']]


def fit(X, winners, offs=None):
    import numpy as np
    from scipy.optimize import minimize
    blocks = [np.array(b) for b in X]
    offs = [np.array(o) for o in offs] if offs else [np.zeros(len(b)) for b in blocks]
    n = len(blocks)

    def f(w):
        loss, grad = 0.0, np.zeros_like(w)
        for B, o, y in zip(blocks, offs, winners):
            z = B @ w + o
            z -= z.max()
            p = np.exp(z); p /= p.sum()
            loss -= math.log(p[y])
            grad += B.T @ p - B[y]
        return loss / n + L2 * (w @ w) / 2, grad / n + L2 * w
    res = minimize(f, np.zeros(blocks[0].shape[1]), jac=True, method='L-BFGS-B',
                   options=dict(maxiter=1000, ftol=1e-12, gtol=1e-8))
    if not res.success:
        raise SystemExit(f'ABORT: L-BFGS-B did not converge: {res.message}')
    return [float(x) for x in res.x], float(res.fun)


def probs(block, w, off):
    z = [sum(a * b for a, b in zip(x, w)) + o for x, o in zip(block, off)]
    m = max(z)
    e = [math.exp(v - m) for v in z]
    s = sum(e)
    return [v / s for v in e]


def winners_for(cohort, bf_dir, months):
    """Official Betfair WIN_RESULT for admitted markets in `months` only. Races without exactly one winner in the
    admitted roster (dead heats, voids, missing) are outcome-stage attrition."""
    want = {c['market_id'] for c in cohort if c['day'][:7] in months}
    res = {}
    for month in months:
        path = os.path.join(bf_dir, f"ANZ_Thoroughbreds_{month.replace('-', '_')}.csv.gz")
        with gzip.open(path, 'rt', newline='') as fh:
            for row in csv.DictReader(fh):
                if row['WIN_MARKET_ID'] in want:
                    res.setdefault(row['WIN_MARKET_ID'], {})[str(row['SELECTION_ID'])] = row.get('WIN_RESULT')
    kept, attrition = [], dict(no_result=0, not_one_winner=0)
    for c in cohort:
        if c['day'][:7] not in months:
            continue
        r = res.get(c['market_id'])
        if not r:
            attrition['no_result'] += 1
            continue
        ids = [str(o['selection_id']) for o in c['runners']]
        won = [i for i, s in enumerate(ids) if r.get(s) == 'WINNER']
        if len(won) != 1:
            attrition['not_one_winner'] += 1
            continue
        kept.append((c, won[0]))
    return kept, attrition


def bootstrap(days, diffs, reps=2000, seed=20261214):
    by = {}
    for d, x in zip(days, diffs):
        by.setdefault(d, []).append(x)
    keys = sorted(by)
    rng = random.Random(seed)
    stats = []
    for _ in range(reps):
        pick = [by[rng.choice(keys)] for _ in keys]
        flat = [x for g in pick for x in g]
        stats.append(sum(flat) / len(flat))
    stats.sort()
    return round(stats[int(0.0125 * reps)], 5), round(stats[int(0.9875 * reps) - 1], 5)


def evaluate(rows, arms):
    """rows: [(race, winner_index)]; arms: {name: [probability lists]}."""
    days = [c['day'] for c, _ in rows]
    out = {}
    for name, P in arms.items():
        ll = [-math.log(max(p[y], 1e-12)) for p, (_, y) in zip(P, rows)]
        top = [max(range(len(p)), key=lambda i: (p[i], -i)) == y for p, (_, y) in zip(P, rows)]
        brier = [sum((q - (i == y)) ** 2 for i, q in enumerate(p)) for p, (_, y) in zip(P, rows)]
        cal = [[0, 0.0, 0] for _ in range(10)]
        for p, (_, y) in zip(P, rows):
            for i, q in enumerate(p):
                b = cal[min(int(q * 10), 9)]; b[0] += 1; b[1] += q; b[2] += (i == y)
        out[name] = dict(races=len(rows), log_loss=round(sum(ll) / len(ll), 5), top_pick_strike=round(sum(top) / len(top), 4),
                         brier=round(sum(brier) / len(brier), 5), _ll=ll,
                         calibration=[dict(bin=f'{k/10:.1f}-{(k+1)/10:.1f}', n=n, mean_p=round(s / n, 4), win_rate=round(w / n, 4))
                                      for k, (n, s, w) in enumerate(cal) if n])
    form, market = out['form_only']['_ll'], out['market']['_ll']
    diff = [a - b for a, b in zip(form, market)]
    lo, hi = bootstrap(days, diff)
    verdict = 'POSITIVE' if hi < 0 else ('FUTILITY' if lo >= 0 else 'INCONCLUSIVE')
    for v in out.values():
        v.pop('_ll')
    return dict(arms=out, primary=dict(comparison='form_only minus market (race log loss; negative favours form)',
                                       mean=round(sum(diff) / len(diff), 5), ci_97_5=[lo, hi], verdict=verdict,
                                       v6_arm='UNAVAILABLE (no frozen V6 at the same clock for these races)'))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('stage', choices=('freeze', 'fit', 'evaluate'))
    ap.add_argument('--features', required=True)
    ap.add_argument('--betfair-dir', required=True)
    ap.add_argument('--manifest-sha', default='')
    ap.add_argument('--weights', default='', help='path to the frozen weights JSON (committed after the fit stage)')
    ap.add_argument('--weights-sha', default='')
    a = ap.parse_args(argv)
    from operations.recovery_check import decryptor
    decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    try:
        cohort = admitted(load_races(a.features, decrypt))
    finally:
        cleanup()
    manifest = manifest_bytes(cohort)
    hashes = dict(manifest=sha(manifest), spec=sha(open(SPEC, 'rb').read()), script=sha(open(__file__, 'rb').read()))
    counts = {p: sum(c['day'][:7] in m for c in cohort) for p, m in (('development', DEV), ('holdout', HOLDOUT))}
    if a.stage == 'freeze':
        print(json.dumps(dict(stage='freeze', hashes=hashes, admitted=counts,
                              by_month={m: sum(c['day'][:7] == m for c in cohort) for m in DEV + HOLDOUT}), indent=1))
        return 0
    if a.manifest_sha != hashes['manifest']:
        raise SystemExit('ABORT: cohort manifest does not match the frozen SHA-256')
    dev = [c for c in cohort if c['day'][:7] in DEV]
    if a.stage == 'fit':
        rows, attrition = winners_for(dev, a.betfair_dir, DEV)
        X, stats = design([c for c, _ in rows])
        y = [w for _, w in rows]
        w_form, loss_form = fit(X, y)
        w_mkt, loss_mkt = fit(X, y, [offsets(c) for c, _ in rows])
        weights = dict(stats=stats, form_only=w_form, form_plus_market=w_mkt)
        blob = json.dumps(weights, sort_keys=True, separators=(',', ':')).encode()
        print(json.dumps(dict(stage='fit', hashes=hashes, development_races=len(rows), attrition=attrition,
                              train_objective=dict(form_only=round(loss_form, 5), form_plus_market=round(loss_mkt, 5)),
                              weights_sha256=sha(blob), weights=weights), indent=1))
        return 0
    weights_blob = open(a.weights, 'rb').read()
    if sha(weights_blob) != a.weights_sha:
        raise SystemExit('ABORT: weights do not match the frozen SHA-256')
    weights = json.loads(weights_blob)
    hold = [c for c in cohort if c['day'][:7] in HOLDOUT]
    rows, attrition = winners_for(hold, a.betfair_dir, HOLDOUT)
    X, _ = design([c for c, _ in rows], weights['stats'])
    arms = dict(form_only=[probs(b, weights['form_only'], [0] * len(b)) for b in X],
                form_plus_market=[probs(b, weights['form_plus_market'], offsets(c)) for b, (c, _) in zip(X, rows)],
                market=[[c['market'].get(str(o.get('number')), 0) / max(1e-12, sum(c['market'].get(str(r.get('number')), 0)
                         for r in c['runners'])) for o in c['runners']] for c, _ in rows])
    print(json.dumps(dict(stage='evaluate', hashes=hashes, holdout_races=len(rows), attrition=attrition,
                          days=len({c['day'] for c, _ in rows}), **evaluate(rows, arms)), indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
