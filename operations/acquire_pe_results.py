"""One-off: PuntersEdge results (placings, win prices, exotic dividends) for research.

Owner approval 4 Dec 2026 (exotic dividends, ~600 credits). Fetches AU horse
results for each day from --end back to --start, newest first, at 2 credits
per call (50 races; paged), stopping before --budget credits. Saves each day
as gzip JSON with a manifest to Monty-Private-Archive branch
`pe-results-research` (licensed data stays private). Days already stored are
skipped. Prints the free coverage endpoint first.

python -m operations.acquire_pe_results --start 2026-07-09 --end 2026-12-03 --budget 600
"""
import argparse
import gzip
import hashlib
import json
import os
import time
import subprocess
from datetime import date, timedelta

from operations.acquire_rq_form import commit

BRANCH = 'pe-results-research'


def stored_days(token):
    r = subprocess.run(['gh', 'api', f'repos/Spankman/Monty-Private-Archive/contents/pe-results?ref={BRANCH}',
                        '--jq', '.[].name'], capture_output=True, text=True, env=dict(os.environ, GH_TOKEN=token))
    if r.returncode == 0:
        return {n.split('.')[0] for n in r.stdout.split()}
    # Astra audit #2: only a verified "no folder yet" (404) means nothing stored; any other failure (403, network)
    # must stop before buying results we may already have.
    if 'HTTP 404' in (r.stderr or '') or 'Not Found' in (r.stderr or ''):
        return set()
    raise RuntimeError('pe-results archive listing unavailable; not buying anything')


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', required=True)
    parser.add_argument('--end', required=True)
    parser.add_argument('--budget', type=int, default=600)
    args = parser.parse_args(argv)
    from puntersedge_adapter import Client
    from operations import quote_archive
    quote_archive.encrypt(b'preflight')   # raises before any paid read if encryption is broken
    import operations.acquire_rq_form as rq
    rq.BRANCH = BRANCH
    token = os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    client = Client(budget=args.budget)
    try:
        print('coverage', json.dumps(client.get('/v1/racing/results/coverage', {}))[:600])
    except Exception as error:  # noqa: BLE001
        print('coverage unavailable', type(error).__name__)
    have = stored_days(token)
    day, start = date.fromisoformat(args.end), date.fromisoformat(args.start)
    from operations import metered
    todo = sum(1 for n in range((day - start).days + 1) if str(day - timedelta(days=n)) not in have)
    metered.estimate('puntersedge results + exotic dividends', todo * 2, args.budget)  # ~2 pages a day
    files, manifest, spent = {}, [], 0
    while day >= start:
        if str(day) in have:
            day -= timedelta(days=1)
            continue
        races, keys = [], set()
        try:
            for page in range(4):
                if client.reserved + 2 > args.budget:
                    raise StopIteration
                time.sleep(1.2)  # stay under 60 requests/minute (HTTP 429 cost a duplicate run on 4 Dec)
                batch = client.get('/v1/racing/results', dict(date=str(day), categories='horse', country='AU',
                                                              limit=50, offset=50 * page))
                batch = batch if isinstance(batch, list) else []
                new = [r for r in batch if (r.get('venue'), r.get('race_number')) not in keys]
                keys.update((r.get('venue'), r.get('race_number')) for r in new)
                races += new
                if len(batch) < 50 or not new:
                    break
        except StopIteration:
            print('budget reached at', day)
            break
        except Exception as error:  # noqa: BLE001 - provider error: keep what is stored and stop
            print('stopped at', day, type(error).__name__, str(error)[:80])
            break
        raw = gzip.compress(json.dumps(races, separators=(',', ':')).encode(), mtime=0)
        try:   # owner 7 Dec 2026: licensed results are stored encrypted to the owner certificate, never plaintext
            files[f'pe-results/{day}.json.gz.cms'] = quote_archive.encrypt(raw)
        except Exception as error:  # noqa: BLE001 - fail closed
            print('encryption unavailable; nothing stored', type(error).__name__)
            break
        manifest.append(dict(day=str(day), races=len(races), sha256=hashlib.sha256(raw).hexdigest()))
        print(day, len(races), 'races; credits reserved', client.reserved)
        if len(files) >= 20:
            commit(files, f'PuntersEdge results batch to {day} [skip ci]', token)
            files = {}
        day -= timedelta(days=1)
    files['pe-results/manifest-last-run.json'] = json.dumps(dict(credits=client.reserved, days=manifest), indent=1).encode()
    commit(files, 'PuntersEdge results batch [skip ci]', token)
    metered.spent(client, 'puntersedge results + exotic dividends')
    print(json.dumps(dict(credits_reserved=client.reserved, days=len(manifest))))


if __name__ == '__main__':
    main()
