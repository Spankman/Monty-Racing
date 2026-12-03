"""Download Betfair Data Scientists' free monthly ANZ thoroughbred files.

Source: betfair-datascientists.github.io/data/assets/ANZ_Thoroughbreds_YYYY_MM.csv
(published for customers' modelling). Personal research only; stored
privately, never redistributed.

Each run fetches months not yet stored, newest first back to --earliest,
gzip-stores each CSV with a SHA-256 manifest on Monty-Private-Archive branch
`betfair-research`, and records months that do not exist (HTTP 404).
"""
import argparse
import base64
import gzip
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone

from operations.acquire_rq_form import commit

BRANCH = 'betfair-research'
URL = 'https://betfair-datascientists.github.io/data/assets/ANZ_Thoroughbreds_{y}_{m:02d}.csv'


def read_state(token):
    r = subprocess.run(['gh', 'api', f'repos/Spankman/Monty-Private-Archive/contents/betfair/state.json?ref={BRANCH}',
                        '--jq', '.content'], capture_output=True, text=True, env=dict(os.environ, GH_TOKEN=token))
    return json.loads(base64.b64decode(r.stdout.strip())) if r.returncode == 0 and r.stdout.strip() else {}


def commit_branch(files, message, token):
    import operations.acquire_rq_form as rq
    old, rq.BRANCH = rq.BRANCH, BRANCH
    try:
        return commit(files, message, token)
    finally:
        rq.BRANCH = old


def months_back(start, earliest):
    y, m = start.year, start.month
    while (y, m) >= (earliest.year, earliest.month):
        yield y, m
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)


def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'MontyRacing-personal-research/1.0'})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, b''


def main(argv=None, get=fetch):
    parser = argparse.ArgumentParser()
    parser.add_argument('--earliest', default='2016-01-01')
    parser.add_argument('--max-months', type=int, default=200)
    args = parser.parse_args(argv)
    token = os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    state = read_state(token)
    stored, missing = set(state.get('stored', [])), set(state.get('missing', []))
    today = datetime.now(timezone.utc).date()
    done = 0
    for y, m in months_back(today, date.fromisoformat(args.earliest)):
        key = f'{y}-{m:02d}'
        # The current and previous month may still be published later: retry them.
        recent = (today.year - y) * 12 + today.month - m <= 1
        if key in stored or (key in missing and not recent) or done >= args.max_months:
            continue
        url = URL.format(y=y, m=m)
        status, body = get(url)
        done += 1
        time.sleep(1)
        if status == 200 and body:
            stored.add(key); missing.discard(key)
            files = {f'betfair/ANZ_Thoroughbreds_{y}_{m:02d}.csv.gz': gzip.compress(body, mtime=0)}
            manifest = dict(url=url, fetched_at=datetime.now(timezone.utc).isoformat(), bytes=len(body),
                            sha256=hashlib.sha256(body).hexdigest(), rows=body.count(b'\n'))
            files[f'betfair/manifest/{key}.json'] = json.dumps(manifest, indent=1).encode()
        else:
            missing.add(key); files = {}
        files['betfair/state.json'] = json.dumps(dict(stored=sorted(stored), missing=sorted(missing),
                                                      updated_at=datetime.now(timezone.utc).isoformat()), indent=1).encode()
        commit_branch(files, f'Betfair monthly {key} [skip ci]', token)
        print(json.dumps(dict(month=key, http=status, bytes=len(body))), flush=True)
    print(json.dumps(dict(stored=len(stored), missing=len(missing), fetched_this_run=done)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
