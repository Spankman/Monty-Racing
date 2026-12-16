"""Owner 15 Dec 2026: form-factor blend modelling. Step 1: learn the archive's field names and coverage.
Prints key paths, types and fill rates only, never provider content (licensed data stays private)."""
import argparse
import csv
import glob
import gzip
import io
import json
import os
import sys
from collections import Counter

from operations.recovery_check import decryptor


def paths(obj, prefix='', out=None, depth=0):
    out = out if out is not None else Counter()
    if depth > 6:
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f'{prefix}.{k}' if prefix else k
            out[f'{key}:{type(v).__name__}'] += 1
            paths(v, key, out, depth + 1)
    elif isinstance(obj, list):
        for item in obj[:50]:
            paths(item, prefix + '[]', out, depth + 1)
    return out


def load(path, decrypt):
    raw = open(path, 'rb').read()
    if path.endswith('.cms'):
        raw = decrypt(raw)
    if path.endswith('.gz') or path.endswith('.gz.cms'):
        raw = gzip.decompress(raw)
    return json.loads(raw)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--krok', required=True)
    p.add_argument('--betfair', required=True)
    a = p.parse_args(argv)
    decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    try:
        days = sorted(d for d in os.listdir(a.krok) if d[:4].isdigit())
        print(json.dumps(dict(krok_days=len(days), first=days[:1], last=days[-1:])))
        for day in (days[0], days[len(days) // 2], days[-1]) if days else ():
            for kind in ('results', 'meetings'):
                files = glob.glob(f'{a.krok}/{day}/{kind}*')
                if files:
                    c = paths(load(files[0], decrypt))
                    print(f'== krok {kind} {day[:4]}: {len(c)} paths')
                    for k, n in sorted(c.items())[:120]:
                        print(f'  {k} x{n}')
            forms = glob.glob(f'{a.krok}/{day}/form/*')
            print(f'== krok form files {day[:4]}: {len(forms)}')
            if forms:
                c = paths(load(forms[0], decrypt))
                for k, n in sorted(c.items())[:120]:
                    print(f'  {k} x{n}')
        form_days = sum(1 for d in days if os.path.isdir(f'{a.krok}/{d}/form'))
        print(json.dumps(dict(krok_days_with_form=form_days)))
        months = sorted(glob.glob(f'{a.betfair}/ANZ_Thoroughbreds_*.csv.gz'))
        print(json.dumps(dict(betfair_months=len(months), first=os.path.basename(months[0]) if months else None,
                              last=os.path.basename(months[-1]) if months else None)))
        if months:
            with gzip.open(months[-1], 'rt', newline='') as f:
                reader = csv.DictReader(f)
                rows = [r for _, r in zip(range(5000), reader)]
            print('== betfair columns:', reader.fieldnames)
            print('== betfair fill:', {k: sum(bool(r[k]) for r in rows) for k in reader.fieldnames})
    finally:
        cleanup()


if __name__ == '__main__':
    sys.exit(main())
