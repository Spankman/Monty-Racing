"""Collect FormFav research data into the private archive (personal use).

FormFav terms: personal, non-commercial use; no scraping or redistribution;
stay within plan limits. This uses the official API within the plan's daily
limit and keeps everything private. Research only, never live selections.

Each run:
  1. dates from 30 days ago to tomorrow that are not yet complete:
     /form/meetings (AU gallops), then per race /form, and /results for past
     dates (Pro, until the plan ends 24 Dec 2026)
  2. jockey and trainer stats (/stats/jockey|trainer, 365- and 90-day
     windows) for names on today's cards, once per name per day (Pro)
Stored gzip with SHA-256 manifests on Monty-Private-Archive branch
`formfav-research`. A per-run request budget keeps usage under the limit.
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
from datetime import date, datetime, timedelta, timezone

from formfav_client import Client, FormFavError
from operations.acquire_rq_form import commit

BRANCH = 'formfav-research'
PRO_ENDS = date(2026, 12, 24)
ATTRIBUTION = 'Data: FormFav (formfav.com). Personal non-commercial research; not redistributed.'


def read_state(token):
    r = subprocess.run(['gh', 'api', f'repos/Spankman/Monty-Private-Archive/contents/formfav/state.json?ref={BRANCH}',
                        '--jq', '.content'], capture_output=True, text=True, env=dict(os.environ, GH_TOKEN=token))
    return json.loads(base64.b64decode(r.stdout.strip())) if r.returncode == 0 and r.stdout.strip() else {}


def commit_branch(files, message, token):
    import operations.acquire_rq_form as rq
    old, rq.BRANCH = rq.BRANCH, BRANCH
    try:
        return commit(files, message, token)
    finally:
        rq.BRANCH = old


def main(argv=None, client=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-requests', type=int, default=6000)
    parser.add_argument('--delay', type=float, default=0.3)
    args = parser.parse_args(argv)
    token = os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    client = client or Client()
    today = datetime.now(timezone(timedelta(hours=10))).date()
    pro = today <= PRO_ENDS
    state = read_state(token)
    done = set(state.get('complete_dates', []))
    stats_done = state.get('stats_date') == today.isoformat()
    used = 0

    def get(path, params=None):
        nonlocal used
        used += 1
        time.sleep(args.delay)
        return client.get(path, params)

    def pack(files, items, name, path, params, payload):
        raw = json.dumps(payload, separators=(',', ':')).encode()
        files[name] = gzip.compress(raw, mtime=0)
        items.append(dict(file=name, path=path, params=params, sha256=hashlib.sha256(raw).hexdigest(),
                          fetched_at=datetime.now(timezone.utc).isoformat()))

    names = set()
    stop = None
    for offset in range(-30, 2):
        day = today + timedelta(days=offset)
        # Past dates are final once complete; today/tomorrow are refreshed each run for stats names only.
        if day.isoformat() in done or used >= args.max_requests:
            continue
        files, items = {}, []
        base = f'formfav/{day.isoformat()}'
        try:
            query = dict(date=str(day), race_code='gallops', timezone='Australia/Brisbane')
            meetings = get('/form/meetings', query)
            pack(files, items, f'{base}/meetings.json.gz', '/form/meetings', query, meetings)
            complete = True
            for meeting in meetings.get('meetings', []):
                if meeting.get('country') != 'au':
                    continue
                for race in meeting.get('races', []):
                    if used + 2 > args.max_requests:
                        complete = False
                        break
                    params = dict(query, track=meeting['slug'], race=int(race['raceNumber']), country='au')
                    form = get('/form', params)
                    pack(files, items, f"{base}/form/{meeting['slug']}-{params['race']}.json.gz", '/form', params, form)
                    for runner in form.get('runners', []):
                        for key in ('jockey', 'trainer'):
                            if offset >= 0 and runner.get(key):
                                names.add((key, str(runner[key])))
                    if pro and offset < 0:
                        result = get('/results', params)
                        pack(files, items, f"{base}/results/{meeting['slug']}-{params['race']}.json.gz", '/results', params, result)
            if complete and offset < 0:
                done.add(day.isoformat())
        except FormFavError as error:
            stop = str(error)
            complete = False
        if files:
            manifest = dict(schema='monty.formfav-research-manifest.v1', attribution=ATTRIBUTION, date=day.isoformat(),
                            complete=day.isoformat() in done, items=items)
            files[f'{base}/manifest-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json'] = json.dumps(manifest, indent=1).encode()
            files['formfav/state.json'] = json.dumps(dict(state, complete_dates=sorted(done)), indent=1).encode()
            commit_branch(files, f'FormFav research {day} [skip ci]', token)
            print(json.dumps(dict(date=day.isoformat(), files=len(files) - 2, requests=used)), flush=True)
        if stop:
            break
    if pro and not stats_done and not stop and names:
        files, items = {}, []
        base = f'formfav/stats/{today.isoformat()}'
        for kind, name in sorted(names):
            if used + 2 > args.max_requests:
                break
            for window in (365, 90):
                try:
                    payload = client.stats(kind, name, window); used += 1; time.sleep(args.delay)
                except FormFavError:
                    continue
                safe = hashlib.sha256(name.encode()).hexdigest()[:16]
                pack(files, items, f'{base}/{kind}-{safe}-{window}.json.gz', f'/stats/{kind}', dict(name=name, window=window), payload)
        files[f'{base}/manifest.json'] = json.dumps(dict(attribution=ATTRIBUTION, items=items), indent=1).encode()
        files['formfav/state.json'] = json.dumps(dict(state, complete_dates=sorted(done), stats_date=today.isoformat()), indent=1).encode()
        commit_branch(files, f'FormFav stats {today} [skip ci]', token)
    print(json.dumps(dict(status=stop or 'OK', requests=used, complete_dates=len(done), pro=pro)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
