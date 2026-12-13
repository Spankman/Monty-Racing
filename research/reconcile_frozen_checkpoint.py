"""Aggregate-only replay of the historical join, confined to May–June 2025."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path


def reconcile(predictions, market):
    v6, duplicate = {}, 0
    for row in predictions:
        market_id = row['WIN_MARKET_ID']
        tab = row.get('TAB_NUMBER') or ''
        if (market_id, tab) in v6:
            duplicate += 1
        v6[market_id, tab] = row
    markets = {}
    for row in market:
        markets.setdefault(row['WIN_MARKET_ID'], []).append(row)
    result = Counter(v6_markets=len({m for m, _ in v6}), v6_unique_runner_keys=len(v6),
                     duplicate_v6_runner_keys=duplicate)
    expected = {}
    for m, tab in v6:
        expected.setdefault(m, set()).add(tab)
    for m, tabs in expected.items():
        raw = markets.get(m, [])
        if not raw:
            result['market_absent'] += 1
            result['v6_lost_runner_keys'] += len(tabs)
            continue
        priced = []
        for row in raw:
            try:
                price = float(row['BEST_AVAIL_BACK_AT_SCHEDULED_OFF'])
            except (ValueError, TypeError):
                continue
            if (price > 1 and row['STATE_CODE'] != 'NZ' and row['RACE_TYPE'] not in ('Hrd', 'Stpl')
                    and row['WIN_RESULT'] in ('WINNER', 'LOSER')):
                priced.append(row)
        if not priced:
            reason = 'market_present_no_eligible_quotes_or_status'
        elif sum(row['WIN_RESULT'] == 'WINNER' for row in priced) != 1:
            reason = 'market_present_non_single_winner_after_filter'
        else:
            keys = {r['TAB_NUMBER'] for r in priced if r['TAB_NUMBER']}
            overlap = (tabs & keys) - {''}
            if overlap:
                result['legacy_joined_races'] += 1
                result['v6_joined_runner_keys'] += len(overlap)
                result['v6_lost_runner_keys'] += len(tabs - overlap)
                result['market_only_runner_keys_in_joined_races'] += len(keys - tabs)
                partial = len(overlap) != len(tabs) or len(overlap) != len(priced)
                result['legacy_partial_or_duplicate_roster_races'] += partial
                if not partial:
                    result['legacy_equal_tab_rosters'] += 1
                continue
            reason = 'eligible_market_no_matching_tab'
        result[reason] += 1
        result['v6_lost_runner_keys'] += len(tabs)
    return dict(result)


def csv_rows(path):
    with gzip.open(path, 'rt', encoding='utf-8-sig', newline='') as stream:
        yield from csv.DictReader(stream)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('market', nargs='+', type=Path)
    args = p.parse_args()
    relative = 'results/diagnostic_predictions.csv.gz'
    path = args.root / relative
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = json.loads((args.root / 'artifact_hashes.json').read_text())
    if digest != manifest.get(relative):
        raise SystemExit('Frozen diagnostic prediction manifest mismatch')
    if len(args.market) != 2 or any('2025' not in f.name for f in args.market):
        raise SystemExit('Expected the two pinned May–June 2025 archive files')
    from datetime import datetime
    months = set()
    def historic_market():
        for f in args.market:
            for row in csv_rows(f):
                raw = row['LOCAL_MEETING_DATE']
                dt = datetime.strptime(raw, '%d/%m/%Y' if '/' in raw else '%Y-%m-%d')
                if dt.year != 2025 or dt.month not in (5, 6):
                    raise SystemExit('Unexpected archive date')
                months.add(dt.month)
                yield row
    report = reconcile(csv_rows(path), historic_market())
    if months != {5, 6}:
        raise SystemExit('Missing required archive month')
    print(json.dumps(dict(prediction_sha256=digest,
                          market_file_sha256=sorted(hashlib.sha256(f.read_bytes()).hexdigest() for f in args.market),
                          counts=report), sort_keys=True))


if __name__ == '__main__':
    main()
