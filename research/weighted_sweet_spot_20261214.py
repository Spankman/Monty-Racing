"""One-day private Sweet Spot overlay from the already archived daily capture."""
from datetime import datetime, timezone
import json
from math import isfinite
import re
import time

from operations.daily_best_bets import pick_sweet_spot, race_key
from operations.private_delivery import Sink, encoded, sha

DAY = '2026-12-14'
PREFIX = 'provisional/sweet-spot/2026-12-14/'


def verified(sink, path, digest):
    raw = sink.read(path)
    if not raw or sha(raw) != digest:
        raise ValueError('Retained evidence hash mismatch')
    return json.loads(raw)


def stamp(value):
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError('Unqualified timestamp')
    return result


def compare(rows):
    base = []
    for row in rows:
        original = {k: v for k, v in row.items() if k != 'provisional_intelligence'}
        base.append(original)
    keys = [(race_key(r), r['primary_number']) for r in base]
    if len({k[0] for k in keys}) != len(keys):
        raise ValueError('Duplicate rank-one candidates')
    weighted = []
    for row in base:
        probability, odds = row['probability'], row['odds']
        if not (isfinite(probability) and 0 < probability <= 1 and isfinite(odds) and odds > 1):
            raise ValueError('Invalid saved model probability or quote')
        score = probability * 1.05 if 6 <= odds < 8 else probability
        weighted.append(dict(row, provisional_intelligence={'pi_probability': score}))
    return pick_sweet_spot(base), pick_sweet_spot(weighted)


def materialize(sink, pointer, now):
    run = pointer['run_id']
    if pointer.get('date') != DAY or not re.fullmatch(r'[A-Za-z0-9_-]+', run):
        raise ValueError('Unexpected private pointer')
    stem = f'runs/{DAY}/{run}/'
    receipt = verified(sink, stem + 'receipt.json', pointer['receipt_sha256'])
    forecast = verified(sink, stem + 'forecast.json', receipt['forecast_sha256'])
    pool_hash = receipt['files']['candidate-pool.json']
    pool = verified(sink, stem + 'candidate-pool.json', pool_hash)
    if (forecast.get('date') != DAY or forecast.get('run_id') != run
            or receipt.get('date') != DAY or receipt.get('run_id') != run
            or pool.get('run_id') != run or pool.get('captured_at') != forecast.get('captured_at')
            or stamp(forecast['captured_at']) > now):
        raise ValueError('Mixed capture identity')
    engine = pool['engines']['V6']
    assessed = {race_key(r): r for r in engine['assessed_races'] if r.get('country') == 'AU'}
    rows = []
    for row in engine['sweet_candidates']:
        if row.get('country') != 'AU':
            continue
        source = assessed.get(race_key(row))
        if not source or source['scheduled_start'] != row['scheduled_start']:
            raise ValueError('Candidate not matched to assessed roster')
        if stamp(source['scheduled_start']) > now:
            rows.append(row)
    baseline, weighted = compare(rows)
    if not baseline or not weighted:
        raise ValueError('No eligible open-race Sweet Spot candidates')
    base_keys = {race_key(r) + (str(r['primary_number']),) for r in baseline}
    weighted_keys = {race_key(r) + (str(r['primary_number']),) for r in weighted}
    summary = dict(date=DAY, assessed_v6=len(assessed), baseline=len(baseline), weighted=len(weighted),
                   added=len(weighted_keys - base_keys), removed=len(base_keys - weighted_keys),
                   bonus_band_weighted=sum(6 <= r['odds'] < 8 for r in weighted))

    def ticket(title, picks):
        lines = [title, DAY, 'Provisional assessment only · No approved wagers',
                 f"Retained V6 capture {forecast['captured_at']}",
                 'Archived quote times shown. Recheck prices and scratchings before acting.', '']
        for rank, row in enumerate(picks, 1):
            horse = row['selections'][0]
            lines.append(f"{rank}. {row['meeting']} R{row['race']} · #{horse['number']} {horse['horse']} "
                         f"${row['odds']:.2f} · quote {row['price_observed_at']}")
        return ('\n'.join(lines) + '\n').encode()

    return summary, {
        PREFIX + 'baseline.txt': ticket('SWEET SPOT · UNWEIGHTED BASELINE', baseline),
        PREFIX + 'weighted.txt': ticket('SWEET SPOT · PROVISIONAL 5% RANKING PREFERENCE', weighted),
        PREFIX + 'comparison.json': encoded(dict(summary, run_id=run, evaluated_at=now.isoformat(),
            receipt_sha256=pointer['receipt_sha256'], forecast_sha256=receipt['forecast_sha256'],
            candidate_pool_sha256=pool_hash, baseline_picks=baseline, weighted_picks=weighted)),
    }


def main():
    sink = Sink()
    end = time.monotonic() + 1800
    if sink.read(PREFIX + 'comparison.json'):
        raise SystemExit('Separate overlay already published')
    while time.monotonic() < end:
        raw = sink.read(f'daily/{DAY}/latest.json')
        if raw:
            pointer = json.loads(raw)
            if pointer.get('receipt_sha256') and pointer.get('provider') == 'PuntersEdge':
                summary, files = materialize(sink, pointer, datetime.now(timezone.utc))
                commit = sink.commit(files, create_only=(PREFIX + 'comparison.json',),
                                     message='Separate 14 December provisional Sweet Spot comparison [skip ci]')
                print(json.dumps(dict(summary, private_commit=commit), sort_keys=True))
                return
        time.sleep(30)
    raise SystemExit('No verified 14 December daily capture appeared within 30 minutes')


if __name__ == '__main__':
    main()
