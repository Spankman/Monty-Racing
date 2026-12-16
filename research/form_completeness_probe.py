"""Owner 15 Dec 2026: form-blend modelling, step 2. Per-year completeness of the Krok results archive.
Aggregates only (counts and fill rates), never provider content."""
import argparse
import glob
import gzip
import json
import os
import sys
from collections import defaultdict

from operations.recovery_check import decryptor


def load(path, decrypt):
    raw = open(path, 'rb').read()
    if path.endswith('.cms'):
        raw = decrypt(raw)
    if '.gz' in path:
        raw = gzip.decompress(raw)
    return json.loads(raw)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--krok', required=True)
    a = p.parse_args(argv)
    decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    years = defaultdict(lambda: defaultdict(int))
    try:
        for day in sorted(d for d in os.listdir(a.krok) if d[:4].isdigit()):
            files = sorted(glob.glob(f'{a.krok}/{day}/results*'))
            y = years[day[:4]]
            if not files:
                y['days_without_results'] += 1
                continue
            y['days'] += 1
            seen = set()
            for path in files:
                try:
                    doc = load(path, decrypt)
                except Exception:
                    y['unreadable_files'] += 1
                    continue
                meta = doc.get('meta') or {}
                y['pages'] += 1
                y['has_more_true'] += bool(meta.get('has_more'))
                y['truncated_true'] += bool(meta.get('truncated'))
                for race in doc.get('data') or []:
                    if race.get('id') in seen:
                        continue
                    seen.add(race.get('id'))
                    kind = str(race.get('race_type') or 'unknown').lower()
                    y[f'races_{kind}'] += 1
                    if kind not in ('t', 'thoroughbred', 'gallops', 'r', 'horse'):
                        continue
                    y['tb_races'] += 1
                    for f in ('distance_m', 'going', 'race_class'):
                        y[f'tb_race_{f}'] += race.get(f) not in (None, '')
                    for r in race.get('runners') or []:
                        if r.get('is_scratched'):
                            continue
                        y['tb_runners'] += 1
                        for f in ('jockey', 'trainer', 'weight', 'barrier', 'finish_position', 'margin',
                                  'starting_price', 'win_bsp', 'age'):
                            y[f'tb_runner_{f}'] += r.get(f) not in (None, '')
            y['max_races_in_a_day'] = max(y['max_races_in_a_day'], len(seen))
        for year in sorted(years):
            print(year, json.dumps(dict(sorted(years[year].items()))))
    finally:
        cleanup()


if __name__ == '__main__':
    sys.exit(main())
