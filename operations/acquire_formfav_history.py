"""Collect FormFav research data into the private archive (personal use).

FormFav terms: personal, non-commercial use; no scraping or redistribution;
stay within plan limits. This uses the official API within the plan's daily
limit and keeps everything private. Research only, never live selections.

Each run:
  1. dates from --lookback days ago (FormFav serves 30 days at most; probe 11 Dec) to tomorrow, newest
     first, not yet complete per country: /form/meetings (AU and NZ gallops), then per race /form,
     and /results for past dates (Pro, until the plan ends 24 Dec 2026)
  2. jockey and trainer stats (/stats/jockey|trainer, 365- and 90-day windows) for every name in
     the archive (--archive-dir) plus today's cards: one daily snapshot per name, resumable across
     the day's runs via state.json, committed in chunks (one large commit returned HTTP 502, 8-10 Dec)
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
from operations.quote_archive import encrypt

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


COUNTRIES = ('au', 'nz')
CHUNK = 250


def archive_names(root, decrypt=None):
    """Every jockey/trainer named in archived /form payloads (local checkout of formfav-research).
    Older files are plain gzip; from 11 Dec they are CMS-encrypted (.cms) and need `decrypt`."""
    import glob
    names = set()
    paths = glob.glob(os.path.join(root or '', 'formfav', '*', 'form', '*.json.gz*')) if root else []
    for path in paths:
        try:
            blob = open(path, 'rb').read()
            if path.endswith('.cms'):
                if decrypt is None:
                    continue
                blob = decrypt(blob)
            payload = json.loads(gzip.decompress(blob))
        except (OSError, ValueError):
            continue
        for runner in payload.get('runners', []) or []:
            for key in ('jockey', 'trainer'):
                if isinstance(runner, dict) and runner.get(key):
                    names.add((key, str(runner[key])))
    return names


def main(argv=None, client=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-requests', type=int, default=6000)
    parser.add_argument('--budget-minutes', type=int, default=100)   # end before the 120-minute job timeout
    parser.add_argument('--delay', type=float, default=0.3)
    parser.add_argument('--lookback', type=int, default=30)
    parser.add_argument('--archive-dir', default='')
    args = parser.parse_args(argv)
    deadline = time.monotonic() + 60 * args.budget_minutes
    token = os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    client = client or Client()
    today = datetime.now(timezone(timedelta(hours=10))).date()
    pro = today <= PRO_ENDS
    state = read_state(token)
    done = set(state.get('complete_dates', []))                 # AU (historic key)
    done_nz = set(state.get('complete_dates_nz', []))
    stats_today = state.get('stats_progress', {}) if state.get('stats_progress', {}).get('date') == today.isoformat() else {}
    stats_seen = set(stats_today.get('done', []))
    used = 0

    def get(path, params=None):
        nonlocal used
        used += 1
        time.sleep(args.delay)
        return client.get(path, params)

    def pack(files, items, name, path, params, payload):
        raw = json.dumps(payload, separators=(',', ':')).encode()
        name += '.cms'                                   # 11 Dec audit: licensed raw data encrypted to the owner cert
        files[name] = encrypt(gzip.compress(raw, mtime=0))
        items.append(dict(file=name, path=path, params=params, sha256=hashlib.sha256(raw).hexdigest(),
                          fetched_at=datetime.now(timezone.utc).isoformat()))

    names = set()
    stop = None
    for offset in sorted(range(-args.lookback, 2), key=lambda o: (o < 0, -o)):   # today/tomorrow, then newest-first
        day = today + timedelta(days=offset)
        # Past dates are final once complete; today/tomorrow are refreshed each run for stats names only.
        need = [c for c, d in (('au', done), ('nz', done_nz)) if offset >= 0 or day.isoformat() not in d]
        if not need or used >= args.max_requests or time.monotonic() >= deadline:
            continue
        files, items = {}, []
        base = f'formfav/{day.isoformat()}'
        try:
            query = dict(date=str(day), race_code='gallops', timezone='Australia/Brisbane')
            meetings = get('/form/meetings', query)
            pack(files, items, f'{base}/meetings.json.gz', '/form/meetings', query, meetings)
            complete = {c: True for c in need}
            for meeting in meetings.get('meetings', []):
                country = meeting.get('country')
                if country not in need:
                    continue
                for race in meeting.get('races', []):
                    if used + 2 > args.max_requests or time.monotonic() >= deadline:
                        complete[country] = False
                        break
                    params = dict(query, track=meeting['slug'], race=int(race['raceNumber']), country=country)
                    form = get('/form', params)
                    pack(files, items, f"{base}/form/{meeting['slug']}-{params['race']}.json.gz", '/form', params, form)
                    for runner in form.get('runners', []):
                        for key in ('jockey', 'trainer'):
                            if runner.get(key):
                                names.add((key, str(runner[key])))
                    if pro and offset < 0:
                        result = get('/results', params)
                        pack(files, items, f"{base}/results/{meeting['slug']}-{params['race']}.json.gz", '/results', params, result)
            if offset < 0:
                for c, ok in complete.items():
                    if ok:
                        (done if c == 'au' else done_nz).add(day.isoformat())
        except FormFavError as error:
            stop = str(error)
        if files:
            manifest = dict(schema='monty.formfav-research-manifest.v1', attribution=ATTRIBUTION, date=day.isoformat(),
                            complete=day.isoformat() in done, items=items)
            files[f'{base}/manifest-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json'] = json.dumps(manifest, indent=1).encode()
            state = dict(state, complete_dates=sorted(done), complete_dates_nz=sorted(done_nz))
            files['formfav/state.json'] = json.dumps(state, indent=1).encode()
            commit_branch(files, f'FormFav research {day} [skip ci]', token)
            print(json.dumps(dict(date=day.isoformat(), files=len(files) - 2, requests=used)), flush=True)
        if stop:
            break
    decrypt, cleanup = None, (lambda: None)
    if os.environ.get('MONTY_RECOVERY_KEY') and os.environ.get('MONTY_RECOVERY_PASSPHRASE'):
        from operations.recovery_check import decryptor
        decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    try:
        names |= archive_names(args.archive_dir, decrypt)
    finally:
        cleanup()
    pending = sorted(n for n in names if f'{n[0]}|{n[1]}' not in stats_seen)
    stats_used = 0
    if pro and not stop and pending:
        base = f'formfav/stats/{today.isoformat()}'
        files, items = {}, []

        def flush():
            nonlocal files, items, state
            if not files:
                return
            stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
            files[f'{base}/manifest-{stamp}.json'] = json.dumps(dict(attribution=ATTRIBUTION, items=items), indent=1).encode()
            state = dict(state, stats_progress=dict(date=today.isoformat(), done=sorted(stats_seen)))
            files['formfav/state.json'] = json.dumps(state, indent=1).encode()
            commit_branch(files, f'FormFav stats {today} [skip ci]', token)
            files, items = {}, []
        for kind, name in pending:
            if used + 2 > args.max_requests or time.monotonic() >= deadline:
                break
            for window in (365, 90):
                try:
                    payload = client.stats(kind, name, window); used += 1; stats_used += 1; time.sleep(args.delay)
                except FormFavError:
                    continue
                safe = hashlib.sha256(name.encode()).hexdigest()[:16]
                pack(files, items, f'{base}/{kind}-{safe}-{window}.json.gz', f'/stats/{kind}', dict(name=name, window=window), payload)
            stats_seen.add(f'{kind}|{name}')
            if len(files) >= CHUNK:
                flush()
        flush()
    print(json.dumps(dict(status=stop or 'OK', requests=used, stats_requests=stats_used, names=len(names),
                          stats_done_today=len(stats_seen), stats_pending=len(names) - len(stats_seen & {f'{k}|{n}' for k, n in names}),
                          complete_dates=len(done), complete_dates_nz=len(done_nz), pro=pro)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
