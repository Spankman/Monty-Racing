"""Read-only replay of private captured feeds against receipt-bound forecasts."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json

from operations.tip_feeds_parse import article_candidates, bind_article_rows, dedupe, parse_capture


def replay(feeds, operational, start):
    totals, current = Counter(), Counter()
    matched, captures, no_field = [], 0, 0
    for manifest_path in sorted(feeds.glob('*/*/manifest.json')):
        if manifest_path.parent.parent.name < start:
            continue
        manifest = json.loads(manifest_path.read_text())
        blobs, clocks = {}, {}
        for item in manifest['items']:
            name = item['name']
            extension = '.json.gz' if name.startswith('betfair-hub-') else '.xml.gz'
            path = manifest_path.with_name(name + extension)
            if not path.is_file() or item.get('http') != 200:
                continue
            blob = path.read_bytes()
            import gzip
            try:
                raw = gzip.decompress(blob)
            except (ValueError, OSError):
                continue
            if sha256(raw).hexdigest() != item.get('sha256'):
                continue
            blobs[path.name] = blob
            clocks[name] = item.get('fetched_at') or manifest['captured_at']
        captures += 1
        for row in parse_capture(blobs, manifest['captured_at']):
            current[row['source'].split(':')[0]] += 1
        rows = article_candidates(blobs, manifest['captured_at'], clocks)
        totals.update(row['source'] for row in rows)
        for day in {row['date'] for row in rows if row['date'] >= start}:
            index_path = operational / 'daily' / day / 'latest.json'
            if not index_path.is_file():
                no_field += 1
                continue
            index = json.loads(index_path.read_text())
            relative = Path(index.get('forecast_path') or '')
            if relative.is_absolute() or '..' in relative.parts or relative.parts[:2] != ('runs', day):
                no_field += 1
                continue
            forecast_path = operational / relative
            if not forecast_path.is_file():
                no_field += 1
                continue
            data = forecast_path.read_bytes()
            if sha256(data).hexdigest() != index.get('forecast_sha256'):
                no_field += 1
                continue
            matched.extend(bind_article_rows(rows, json.loads(data)))
    return dict(captures=captures, unmatched_capture_days=no_field, legacy_by_source=current,
                candidates_by_source=totals, matched_by_source=Counter(r['source'] for r in dedupe(matched)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('feeds', type=Path)
    parser.add_argument('operational', type=Path)
    parser.add_argument('--start', default='2026-12-01')
    args = parser.parse_args()
    print(json.dumps(replay(args.feeds, args.operational, args.start), sort_keys=True))


if __name__ == '__main__':
    main()
