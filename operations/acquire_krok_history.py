"""Collect Krok research history into the private archive before the plan ends.

Owner-approved research use only (never live selections). Krok terms
§§6.1-6.2 permit personal automated tools and retention for permitted
purposes, including after a plan ends; attribution and restrictions persist.

Works backwards one date at a time from the last completed date:
  /api/v1/racing/results/<date>        whole-day results
  /api/v1/racing/meetings              AU thoroughbred meetings and races
  /api/v1/racing/field-form            per race, up to 10 prior runs per runner
Raw JSON is gzip-stored on Monty-Private-Archive branch `krok-research` with a
manifest (URL path, params, fetch time, SHA-256). Progress is saved after each
date. On HTTP 429 the run stops; 401/402/403 on an endpoint disables it for
the run. Never prints provider content.
"""
import argparse
import gzip
import hashlib
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone

from krok_client import ProviderError, get
from operations.acquire_rq_form import commit
from operations.quote_archive import encrypt

BRANCH = 'krok-research'
ATTRIBUTION = 'Data: Krok (krokodds.com.au). Personal research retention per Krok terms 6.1-6.2.'
PLAN_ENDS = date(2026, 12, 19)
POISON_STRIKES = 3


def read_state(token):
    import subprocess
    r = subprocess.run(['gh', 'api', f'repos/Spankman/Monty-Private-Archive/contents/krok/state.json?ref={BRANCH}',
                        '--jq', '.content'], capture_output=True, text=True, env=dict(os.environ, GH_TOKEN=token))
    if r.returncode:
        return {}
    import base64
    return json.loads(base64.b64decode(r.stdout.strip()))


def race_ids(meetings, day):
    for meeting in meetings.get('data', []):
        if meeting.get('country') != 'AU' or meeting.get('type') not in ('T', None):
            continue
        for race in meeting.get('races', []):
            rid = race.get('id') or race.get('race_id')
            if not rid and meeting.get('venue') and race.get('number'):
                rid = f"{day}_{str(meeting['venue']).lower().replace(' ', '_')}_T_{race['number']}"
            if rid:
                yield str(rid)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-calls', type=int, default=400)
    parser.add_argument('--budget-minutes', type=int, default=60)   # 11 Dec: runs were killed at the job timeout before re-dispatching
    parser.add_argument('--delay', type=float, default=1.2)
    args = parser.parse_args(argv)
    if datetime.now(timezone.utc).date() > PLAN_ENDS:
        print(json.dumps(dict(status='PLAN_ENDED')))
        return 0
    key, token = os.environ['KROK_API_KEY'], os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    state = read_state(token)
    day = date.fromisoformat(state['next_date']) if state.get('next_date') else datetime.now(timezone.utc).date() - timedelta(days=1)
    done_races = set(state.get('partial_races', [])) if state.get('partial_date') == day.isoformat() else set()
    disabled = set(state.get('disabled', []))
    strikes = dict(state.get('strikes', {}))       # race id -> runs in a row that hit a 5xx on it
    calls = stored = 0
    stop = None

    def fetch(path, params):
        nonlocal calls
        calls += 1
        time.sleep(args.delay)
        try:
            return get(path, params, key)
        except (TimeoutError, ConnectionError, OSError) as error:
            # Network timeouts used to crash the run and lose the day's progress;
            # treat them like a server error so partial work is committed and retried.
            if isinstance(error, ProviderError):
                raise
            raise ProviderError(599) from None

    deadline = time.monotonic() + 60 * args.budget_minutes
    while calls < args.max_calls and stop is None and time.monotonic() < deadline:
        files, items = {}, []
        base = f'krok/{day.isoformat()}'

        def keep(name, path, params, payload):
            raw = json.dumps(payload, separators=(',', ':')).encode()
            files[f'{base}/{name}.json.gz.cms'] = encrypt(gzip.compress(raw, mtime=0))   # 11 Dec audit: encrypted
            items.append(dict(name=name, path=path, params=params, fetched_at=datetime.now(timezone.utc).isoformat(),
                              sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw)))

        complete = True
        meetings_raw = {}
        try:
            if not done_races:
                for name, path, params in (('results', f'/api/v1/racing/results/{day}', {}),
                                           ('meetings', '/api/v1/racing/meetings',
                                            dict(date=str(day), country='AU', race_type='T', limit=50))):
                    if path.split('/')[4] in disabled:
                        continue
                    try:
                        payload = fetch(path, params)
                        meetings_raw[name] = payload
                        keep(name, path, params, payload)
                    except ProviderError as error:
                        if error.status in (401, 402, 403, 404):
                            disabled.add(path.split('/')[4]); continue
                        raise
            meetings_file = meetings_raw.get('meetings')
            meetings = meetings_file if meetings_file else dict(data=[])
            ids = sorted(set(race_ids(meetings, day))) if meetings_file else state.get('partial_ids', [])
            if 'field-form' not in disabled:
                for rid in ids:
                    if rid in done_races:
                        continue
                    if calls >= args.max_calls or time.monotonic() >= deadline:
                        complete = False
                        break
                    try:
                        keep(f'form/{rid}', '/api/v1/racing/field-form', dict(race_id=rid, form_limit=10),
                             fetch('/api/v1/racing/field-form', dict(race_id=rid, form_limit=10)))
                    except ProviderError as error:
                        if error.status >= 500 and error.status != 599 and strikes.get(rid, 0) + 1 >= POISON_STRIKES:
                            # 11 Dec: one race returned 503 on every run and stalled the collector for hours.
                            items.append(dict(name=f'form/{rid}', status=error.status, skipped='repeated_server_error'))
                            strikes.pop(rid, None)
                            done_races.add(rid)
                            continue
                        if error.status == 429 or error.status >= 500:
                            if error.status >= 500:
                                strikes[rid] = strikes.get(rid, 0) + 1
                            raise  # transient: stop, keep progress, retry this race next run
                        if error.status in (401, 402, 403):
                            disabled.add('field-form'); break
                        items.append(dict(name=f'form/{rid}', status=error.status))
                    done_races.add(rid)
        except ProviderError as error:
            stop = f'HTTP {error.status}'
            complete = False
            ids = locals().get('ids', [])
        stored += len(files)
        nxt = day - timedelta(days=1) if complete else day
        new_state = dict(next_date=nxt.isoformat(), disabled=sorted(disabled), strikes=strikes, updated_at=datetime.now(timezone.utc).isoformat(),
                         partial_date=None if complete else day.isoformat(),
                         partial_races=[] if complete else sorted(done_races), partial_ids=[] if complete else list(ids),
                         oldest_completed=day.isoformat() if complete else state.get('oldest_completed'))
        manifest = dict(schema='monty.krok-research-manifest.v1', attribution=ATTRIBUTION, date=day.isoformat(),
                        complete=complete, items=items)
        files[f'{base}/manifest-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json'] = json.dumps(manifest, indent=1).encode()
        files['krok/state.json'] = json.dumps(new_state, indent=1).encode()
        commit_branch(files, f'Krok research {day} [skip ci]', token)
        print(json.dumps(dict(date=day.isoformat(), complete=complete, files=len(files) - 2, calls=calls)), flush=True)
        state, day = new_state, nxt
        done_races = set(new_state['partial_races'])
        if len(disabled) >= 3:
            stop = 'all endpoints unavailable'
    print(json.dumps(dict(status=stop or 'CALL_BUDGET_USED', calls=calls, stored=stored, next_date=state['next_date'],
                          disabled=sorted(disabled))))
    return 0


def commit_branch(files, message, token):
    import operations.acquire_rq_form as rq
    old = rq.BRANCH
    rq.BRANCH = BRANCH
    try:
        return commit(files, message, token)
    finally:
        rq.BRANCH = old


if __name__ == '__main__':
    sys.exit(main())
