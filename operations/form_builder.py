"""Point-in-time form feature builder for the smaller form test (research/FORM_TEST_PREREG.md, c6d7127).

Input: the encrypted PuntersEdge Plus backfill rows (branch `pe-backfill`, `pe-backfill/rows/**.json.gz.cms`),
decrypted ONLY inside GitHub Actions with the owner recovery key. Output:
* encrypted, inputs-only feature tables `form-builder/<run>/features-<YYYY-MM>.jsonl.gz.cms` on the same
  private branch (no target placing, margin, time, SP or settlement of the target race - labels stay sealed);
* a public, aggregate-only coverage summary (counts and rates; no horse, race or licensed values).

Point in time:
* Prior starts are admitted only from strictly earlier local calendar dates (the backfill keeps the race date,
  not the publication time, so same-day earlier races are never used). Barrier trials are not starts.
* Longitudinal identity is the provider's own per-horse history (one backfill row = one provider horse);
  rows the provider marks ambiguous or unavailable are excluded, never matched by name.
* Current-race facts (barrier, weight, distance, field size, jockey, trainer, class) come from a post-race
  export; they are emitted under `current` with provenance 'post_race_export' so the freeze step can admit
  or omit them under the preregistered provenance rule. Race-day going is not emitted (it can change on the day).
* Prior race time is left unavailable (no adequately supported within-track/distance/going reference yet).

Eligibility audit (label-free): a race is a whole field when every declared starter has a row; it passes
history when at least 70% of starters have an admitted prior start. Voids, dead heats and winner counts need
labels and are left to the sealed unsealing step.

Usage (Actions only):  python -m operations.form_builder --src <rows dir> --from 2025-06-01 --to 2025-07-31
"""
import argparse
import bisect
import glob
import gzip
import hashlib
import json
import os
import sys
from collections import defaultdict
from datetime import date

SCHEMA = 'monty.form_builder.v1'
DEV_END = '2026-06-30'
SHRINK = 10                 # connections rates: fixed 10-start shrinkage toward the development-only mean
HISTORY_SHARE = 0.70
CONNECTION_DAYS = 90
DIST_BAND = 200             # metres either side for distance-band prior performance
LABELS = ('position', 'margin_l', 'time_s', 'sp', 'prices', 'pir', 'placegetters', 'prize')


def fold(text):
    return ''.join(ch for ch in str(text or '').lower() if ch.isalnum())


def num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def ordinal(day):
    return date.fromisoformat(day[:10]).toordinal()


def percentile(position, field):
    p, f = num(position), num(field)
    if p is None or f is None or p < 1 or f < 2 or p > f:
        return None
    return 1 - (p - 1) / (f - 1)


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def load_runs(rows):
    """Flatten provider rows into one start per (horse, race). Returns (starts, audit)."""
    audit = defaultdict(int)
    starts, seen = [], set()
    for row in rows:
        audit['rows'] += 1
        form = row.get('form') or {}
        if not row.get('available', True):
            audit['rows_unavailable'] += 1
            continue
        if form.get('ambiguous'):
            audit['rows_ambiguous'] += 1
            continue
        horse = fold(row.get('horse') or row.get('name') or row.get('input'))
        if not horse:
            audit['rows_unnamed'] += 1
            continue
        for run in form.get('runs') or []:
            venue, number, day = fold(run.get('venue') or run.get('track')), run.get('race_number'), run.get('date')
            if not (venue and number and day):
                audit['runs_unkeyed'] += 1
                continue
            key = (day[:10], venue, str(number), horse)
            if key in seen:
                audit['runs_duplicate'] += 1
                continue
            seen.add(key)
            starts.append(dict(run, _day=day[:10], _ord=ordinal(day), _venue=venue, _race=str(number), _horse=horse,
                               _trial=bool(run.get('trial'))))
    import re
    shapes = defaultdict(int)
    for s in starts:
        v = s.get('position')
        shape = ('missing' if v in (None, '') else 'number' if isinstance(v, (int, float)) else
                 re.sub(r'[A-Za-z]', 'a', re.sub(r'[0-9]+', '9', str(v)))[:8])
        shapes[shape] += 1
    audit['position_shapes'] = dict(sorted(shapes.items(), key=lambda kv: -kv[1])[:12])
    fsz = defaultdict(int)
    for s in starts:
        fsz['field_size_' + ('ok' if num(s.get('field_size')) else 'missing')] += 1
    audit.update(fsz)
    audit['venues'] = len({s['_venue'] for s in starts})
    audit['starts'] = len(starts)
    audit['trials'] = sum(s['_trial'] for s in starts)
    return starts, audit


class Connections:
    """Trailing-window starts/wins per jockey or trainer from races strictly before the target date."""

    def __init__(self, starts, field, prior_mean):
        by = defaultdict(list)
        for s in starts:
            if not s['_trial'] and s.get(field) and num(s.get('position')) is not None:
                by[fold(s[field])].append((s['_ord'], num(s['position']) == 1))
        self.index = {}
        for who, items in by.items():
            items.sort()
            ords = [o for o, _ in items]
            wins = [0]
            for _, w in items:
                wins.append(wins[-1] + w)
            self.index[who] = (ords, wins)
        self.prior = prior_mean

    def at(self, who, day_ord):
        ords, wins = self.index.get(fold(who), ([], [0]))
        hi = bisect.bisect_left(ords, day_ord)                     # strictly before the race date
        lo = bisect.bisect_left(ords, day_ord - CONNECTION_DAYS)
        n, w = hi - lo, wins[hi] - wins[lo]
        return dict(starts=n, wins=w, rate_shrunk=(w + SHRINK * self.prior) / (n + SHRINK) if who else None)


def dev_win_rate(starts):
    """Development-only mean win rate (the shrinkage target); never touches holdout results."""
    dev = [s for s in starts if not s['_trial'] and s['_day'] <= DEV_END and num(s.get('position')) is not None]
    return sum(num(s['position']) == 1 for s in dev) / len(dev) if dev else 0.1


def runner_features(history, target, jockeys, trainers):
    """history: this horse's non-trial starts strictly before the target date, oldest first."""
    pct = [percentile(h.get('position'), h.get('field_size')) for h in history]
    last = history[-1] if history else {}
    dist = num(target.get('distance_m'))
    near = [p for h, p in zip(history, pct) if dist is not None and num(h.get('distance_m')) is not None
            and abs(num(h['distance_m']) - dist) <= DIST_BAND]
    going = fold(target.get('going'))
    same_going = [p for h, p in zip(history, pct) if going and fold(h.get('going')) == going]
    field = num(target.get('field_size'))
    barrier = num(target.get('barrier'))
    jockey, trainer = target.get('jockey'), target.get('trainer')
    return dict(
        prior_starts=len(history),
        pct_last1=pct[-1] if pct else None,
        pct_last3=mean(pct[-3:]),
        pct_last5=mean(pct[-5:]),
        margin_last3=mean([num(h.get('margin_l')) for h in history[-3:]]),
        days_since=(target['_ord'] - last['_ord']) if last else None,
        distance_change=(dist - num(last.get('distance_m'))) if last and dist is not None and num(last.get('distance_m')) is not None else None,
        class_changed=(fold(target.get('race_class')) != fold(last.get('race_class'))) if last and target.get('race_class') and last.get('race_class') else None,
        weight_change=(num(target.get('weight_kg')) - num(last.get('weight_kg'))) if last and num(target.get('weight_kg')) is not None and num(last.get('weight_kg')) is not None else None,
        barrier_fraction=(barrier / field) if barrier is not None and field else None,
        distance_band_pct=mean(near), distance_band_n=len(near),
        going_pct=mean(same_going), going_n=len(same_going),
        jockey=jockeys.at(jockey, target['_ord']) if jockey else None,
        trainer=trainers.at(trainer, target['_ord']) if trainer else None,
        prior_time=None,
        # Plan B/C spec: observed and missing official positions in the last 1/3/5 prior starts (never inferred).
        **{f'observed_last{k}': sum(x is not None for x in pct[-k:]) for k in (1, 3, 5)},
        **{f'missing_last{k}': sum(x is None for x in pct[-k:]) for k in (1, 3, 5)},
    )


def build(rows, start, end):
    """Return (races, summary). races: inputs-only feature records for target races in [start, end]."""
    starts, audit = load_runs(rows)
    by_horse = defaultdict(list)
    for s in starts:
        if not s['_trial']:
            by_horse[s['_horse']].append(s)
    for runs in by_horse.values():
        runs.sort(key=lambda s: s['_ord'])
    horse_ords = {h: [s['_ord'] for s in runs] for h, runs in by_horse.items()}
    prior = dev_win_rate(starts)
    jockeys, trainers = Connections(starts, 'jockey', prior), Connections(starts, 'trainer', prior)

    targets = defaultdict(list)
    for s in starts:
        if not s['_trial'] and start <= s['_day'] <= end:
            targets[(s['_day'], s['_venue'], s['_race'])].append(s)

    races, counts = [], defaultdict(int)
    missing = defaultdict(int)
    for (day, venue, race), runners in sorted(targets.items()):
        declared = max((int(num(r.get('field_size')) or 0) for r in runners), default=0)
        whole = declared > 0 and len(runners) == declared
        out = []
        for r in sorted(runners, key=lambda x: (num(x.get('barrier')) or 99, x['_horse'])):
            hist = by_horse[r['_horse']][:bisect.bisect_left(horse_ords[r['_horse']], r['_ord'])]
            feats = runner_features(hist, r, jockeys, trainers)
            for k, v in feats.items():
                missing[k] += v is None
            current = {k: r.get(k) for k in ('barrier', 'weight_kg', 'distance_m', 'field_size', 'jockey', 'trainer', 'race_class')}
            out.append(dict(runner=hashlib.sha256(r['_horse'].encode()).hexdigest()[:16], number=str(r.get('number') or ''),
                            features=feats,
                            current=dict(current, provenance='post_race_export')))
        with_history = sum(o['features']['prior_starts'] > 0 for o in out)
        history_ok = declared > 0 and with_history >= HISTORY_SHARE * declared
        counts['races'] += 1
        counts['whole_field'] += whole
        counts['history_ok'] += history_ok
        counts['eligible'] += whole and history_ok
        counts['runners'] += len(out)
        counts['declared_starters'] += declared
        if declared and not whole:
            counts['partial_field'] += 1
        if not declared:
            counts['no_declared_field'] += 1
        races.append(dict(race_id=f'{day}|{venue}|{race}', day=day, venue=venue, race_number=race, declared=declared,
                          observed=len(out), whole_field=whole, history_ok=history_ok, eligible=whole and history_ok,
                          runners=out))
        assert not any(k in o['current'] for o in out for k in LABELS)   # target labels never leave
    n = max(counts['runners'], 1)
    summary = dict(schema=SCHEMA, window=[start, end], audit=dict(audit), counts=dict(counts),
                   runner_share_of_declared=round(counts['runners'] / max(counts['declared_starters'], 1), 4),
                   missing_rate={k: round(v / n, 4) for k, v in sorted(missing.items())},
                   months=sorted({r['day'][:7] for r in races}),
                   eligible_by_month={m: sum(r['eligible'] for r in races if r['day'][:7] == m) for m in sorted({r['day'][:7] for r in races})},
                   by_month={m: dict(races=sum(1 for r in races if r['day'][:7] == m),
                                     whole_field=sum(r['whole_field'] for r in races if r['day'][:7] == m),
                                     history_ok=sum(r['history_ok'] for r in races if r['day'][:7] == m),
                                     eligible=sum(r['eligible'] for r in races if r['day'][:7] == m),
                                     runner_share=round(sum(r['observed'] for r in races if r['day'][:7] == m) /
                                                        max(1, sum(r['declared'] for r in races if r['day'][:7] == m)), 3))
                             for m in sorted({r['day'][:7] for r in races})},
                   shrink_prior=round(prior, 4))
    return races, summary


BF_LABEL_FIELDS = ('WIN_RESULT', 'PLACE_RESULT', 'WIN_BSP', 'PLACE_BSP', 'ACTUAL_OFF_TIME')   # never read here


def load_betfair(bf_dir, months):
    """Betfair ANZ thoroughbred monthly files -> {(date, track, race_no): [runner rows]} with pre-off fields only."""
    import csv
    index = {}
    for month in months:
        path = os.path.join(bf_dir, f"ANZ_Thoroughbreds_{month.replace('-', '_')}.csv.gz")
        if not os.path.exists(path):
            continue
        with gzip.open(path, 'rt', newline='') as fh:
            for row in csv.DictReader(fh):
                if row.get('RACING_TYPE') not in (None, '', 'Thoroughbred'):
                    continue
                key = (row['LOCAL_MEETING_DATE'][:10], fold(row['TRACK']), str(row['RACE_NO']).split('.')[0])
                index.setdefault(key, []).append(dict(
                    market_id=row['WIN_MARKET_ID'], selection_id=row['SELECTION_ID'],
                    number=str(row['TAB_NUMBER']).split('.')[0], scheduled=row['SCHEDULED_RACE_TIME'],
                    name=hashlib.sha256(fold(str(row.get('SELECTION_NAME') or '').split('. ', 1)[-1]).encode()).hexdigest()[:16],
                    back=num(row.get('BEST_AVAIL_BACK_AT_SCHEDULED_OFF'))))
    return index


def attach_betfair(races, index):
    """Canonical roster and same-clock market baseline (best back at scheduled off, de-margined) per race.
    Identity is Betfair market + TAB number, never horse name. Results, BSP and in-play fields are not read."""
    for race in races:
        rows = index.get((race['day'], race['venue'], str(race['race_number'])))
        race['betfair'] = None
        if not rows:
            continue
        roster = [r for r in rows if r['back'] and r['back'] > 1]
        total = sum(1 / r['back'] for r in roster)
        # 12 Dec: PE backfill rows carry no TAB number, so match within this one Betfair market by the runner's
        # name (hashed, race-scoped -- never a longitudinal name join); the TAB number and selection id then come
        # from Betfair. Each match records its method for Work's identity review.
        by_name = {o['runner']: o for o in race['runners']}
        ours = {o['number']: o for o in race['runners'] if o.get('number')}
        for r in rows:
            o = ours.get(r['number']) or by_name.get(r['name'])
            if o is None:
                continue
            o.setdefault('match_method', 'tab_number' if o.get('number') else 'race_scoped_name')
            o['number'], o['selection_id'] = r['number'], r['selection_id']
            ours[r['number']] = o
        race['betfair'] = dict(
            market_id=rows[0]['market_id'], scheduled_off=rows[0]['scheduled'], roster_size=len(roster),
            roster_matched=sum(r['number'] in ours for r in roster),
            roster_complete=bool(roster) and all(r['number'] in ours for r in roster),
            overround=round(total, 4) if total else None,
            market_baseline=dict(source='betfair_best_back_at_scheduled_off_demargined',
                                 probability={r['number']: (1 / r['back']) / total for r in roster}) if total else None)
    return races


def betfair_summary(races):
    months = sorted({r['day'][:7] for r in races})
    out = {}
    for m in months:
        rs = [r for r in races if r['day'][:7] == m]
        matched = [r for r in rs if r.get('betfair')]
        complete = [r for r in matched if r['betfair']['roster_complete']]
        out[m] = dict(races=len(rs), market_matched=len(matched), roster_complete=len(complete),
                      roster_complete_and_history=sum(r['history_ok'] for r in complete),
                      admissible_share=round(sum(r['history_ok'] for r in complete) / max(1, len(rs)), 3))
    return out


def read_rows(src, decrypt):
    rows, files, digest = [], 0, hashlib.sha256()
    for path in sorted(glob.glob(os.path.join(src, '**', '*.json.gz.cms'), recursive=True)):
        cipher = open(path, 'rb').read()
        digest.update(hashlib.sha256(cipher).digest())
        rows.extend(json.loads(gzip.decompress(decrypt(cipher))))
        files += 1
    return rows, dict(files=files, source_sha256=digest.hexdigest())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--betfair-dir', default='', help='Betfair ANZ monthly CSVs: canonical roster + scheduled-off market')
    ap.add_argument('--from', dest='start', default='2025-06-01')
    ap.add_argument('--to', dest='end', default='2025-07-31')
    ap.add_argument('--commit', default=os.environ.get('SOURCE_COMMIT', ''))
    ap.add_argument('--no-store', action='store_true')
    args = ap.parse_args(argv)
    key, passphrase = os.environ.get('MONTY_RECOVERY_KEY', ''), os.environ.get('MONTY_RECOVERY_PASSPHRASE', '')
    if 'PRIVATE KEY' not in key or not passphrase:
        print(json.dumps(dict(status='BLOCKED', reason='recovery secrets missing or malformed')))
        return 1
    from operations.recovery_check import decryptor
    decrypt, cleanup = decryptor(key, passphrase)
    try:
        rows, source = read_rows(args.src, decrypt)
    finally:
        cleanup()
    races, summary = build(rows, args.start, args.end)
    del rows
    if args.betfair_dir:
        attach_betfair(races, load_betfair(args.betfair_dir, summary['months']))
        summary['betfair_by_month'] = betfair_summary(races)
    summary['source'] = dict(source, pe_backfill_commit=args.commit)
    if not args.no_store:
        from operations.private_delivery import Sink
        from operations.quote_archive import encrypt
        run = os.environ.get('GITHUB_RUN_ID', 'local')
        files = {}
        for month in summary['months']:
            body = '\n'.join(json.dumps(r, separators=(',', ':')) for r in races if r['day'][:7] == month).encode()
            files[f'form-builder/{run}/features-{month}.jsonl.gz.cms'] = encrypt(gzip.compress(body, mtime=0))
        manifest = dict(summary, files={k: hashlib.sha256(v).hexdigest() for k, v in files.items()})
        files[f'form-builder/{run}/manifest.json'] = json.dumps(manifest, indent=1).encode()
        summary['stored'] = Sink(branch='pe-backfill').commit(
            files, message=f'Form builder {args.start}..{args.end} (inputs only, encrypted) [skip ci]')
    text = json.dumps(summary, indent=1)
    print(text)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as fh:
            fh.write('## Form builder (aggregates only)\n```json\n' + text + '\n```\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
