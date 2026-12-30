"""Acquire Racing Queensland official form guides into the private archive.

Source: Racing Queensland open data (thoroughbred racing data marked open
licence; free for non-commercial use, RQ reserves fees for commercial use):
https://www.racingqueensland.com.au/about/reports-and-data/open-data
Monty is personal, non-commercial research. Attribution and the policy link
travel with every manifest. Nothing is published to the public repository;
logs print counts only.

For each meeting in the RQ monthly calendar between --start and --end:
  frm_<CODE>_<YYYYMMDD>.pdf  -> pdftotext -layout -> gzip text
Stored on Monty-Private-Archive branch `rq-open-data` as
  rq/form/<YYYY-MM-DD>/<CODE>.txt.gz  (+ .pdf when --keep-pdf)
  rq/form/manifest/<run>.json         (url, fetched_at, status, sha256s)

Polite: one request at a time, delay between requests, identified agent.
"""
import argparse
import base64
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone

BASE = 'https://www.racingqueensland.com.au'
POLICY = BASE + '/about/reports-and-data/open-data'
AGENT = 'MontyRacing-personal-research/1.0 (non-commercial; github.com/Spankman/Monty-Racing)'
BRANCH = 'rq-open-data'
MEETING = re.compile(r'/racing/full-calendar/thoroughbred/meeting/([A-Za-z0-9%\s]+?)/(\d{8})\b')


def get(url, delay):
    time.sleep(delay)
    request = urllib.request.Request(url, headers={'User-Agent': AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, b''


def months(start, end):
    current = date(start.year, start.month, 1)
    while current <= end:
        yield current.year, current.month
        current = date(current.year + (current.month == 12), current.month % 12 + 1, 1)


def meetings(start, end, delay):
    found = set()
    for year, month in months(start, end):
        status, body = get(f'{BASE}/racing/full-calendar/{year}/{month}', delay)
        if status != 200:
            raise RuntimeError(f'calendar {year}-{month} HTTP {status}')
        for code, day in MEETING.findall(body.decode('utf-8', 'replace')):
            code = urllib.request.unquote(code).strip()
            when = datetime.strptime(day, '%Y%m%d').date()
            if start <= when <= end:
                found.add((when, code))
    return sorted(found)


def file_code(code):
    return code.upper().replace(' ', '_')


def acquire(start, end, *, delay=1.5, keep_pdf=False, limit=None):
    fetched, files = [], {}
    for when, code in meetings(start, end, delay)[:limit]:
        name = f'frm_{file_code(code)}_{when:%Y%m%d}.pdf'
        url = f'{BASE}/RacingFile.ashx?path=/ThoroughbredMeetingFiles/{name}'
        status, body = get(url, delay)
        entry = dict(date=when.isoformat(), code=code, url=url, http_status=status,
                     fetched_at=datetime.now(timezone.utc).isoformat(), bytes=len(body))
        if status == 200 and body.startswith(b'%PDF'):
            entry['pdf_sha256'] = hashlib.sha256(body).hexdigest()
            with tempfile.TemporaryDirectory() as temp:
                path = os.path.join(temp, name)
                open(path, 'wb').write(body)
                text = subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, check=True).stdout
            entry['text_sha256'] = hashlib.sha256(text).hexdigest()
            base = f'rq/form/{when.isoformat()}/{file_code(code)}'
            files[base + '.txt.gz'] = gzip.compress(text, mtime=0)
            if keep_pdf:
                files[base + '.pdf'] = body
            entry['stored'] = base
        else:
            entry['stored'] = None  # trials/abandoned meetings often have no guide
        fetched.append(entry)
    return fetched, files


def commit(files, message, token):
    def api(path, method='GET', body=None, optional=False):
        args = ['gh', 'api', 'repos/Spankman/Monty-Private-Archive' + ('/' + path if path else ''), '--method', method]
        if body is not None:
            args += ['--input', '-']
        result = subprocess.run(args, input=json.dumps(body) if body is not None else None, text=True,
                                capture_output=True, env=dict(os.environ, GH_TOKEN=token), timeout=60)
        if result.returncode and not (optional and 'HTTP 404' in result.stderr):
            # One bounded retry for transient/secondary-rate-limit failures.
            time.sleep(30)
            result = subprocess.run(args, input=json.dumps(body) if body is not None else None, text=True,
                                    capture_output=True, env=dict(os.environ, GH_TOKEN=token), timeout=120)
        if result.returncode:
            if optional and 'HTTP 404' in result.stderr:
                return None
            raise RuntimeError('private archive API failure: ' + result.stderr.strip()[-120:].replace(token, '***'))
        return json.loads(result.stdout)
    if api('').get('private') is not True:
        raise RuntimeError('private repository required')
    ref = api('git/ref/heads/' + BRANCH, optional=True)
    if ref is None:
        main = api('git/ref/heads/main')['object']['sha']
        api('git/refs', 'POST', dict(ref='refs/heads/' + BRANCH, sha=main))
        ref = api('git/ref/heads/' + BRANCH)
    tree = []
    for name, raw in files.items():
        blob = api('git/blobs', 'POST', dict(content=base64.b64encode(raw).decode(), encoding='base64'))
        tree.append(dict(path=name, mode='100644', type='blob', sha=blob['sha']))
    # 31 Dec: two jobs saving to the same branch at once made one fail with "not a fast forward".
    # Re-read the branch head and re-commit on top (never force); the blobs are reused.
    for attempt in range(5):
        head = ref['object']['sha']
        made_tree = api('git/trees', 'POST', dict(base_tree=api('git/commits/' + head)['tree']['sha'], tree=tree))
        made = api('git/commits', 'POST', dict(message=message, tree=made_tree['sha'], parents=[head]))
        try:
            api('git/refs/heads/' + BRANCH, 'PATCH', dict(sha=made['sha'], force=False))
            return made['sha']
        except RuntimeError as exc:
            if 'fast forward' not in str(exc) or attempt == 4:
                raise
            time.sleep(2 + 3 * attempt)
            ref = api('git/ref/heads/' + BRANCH)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', required=True)
    parser.add_argument('--end', required=True)
    parser.add_argument('--keep-pdf', action='store_true')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--delay', type=float, default=1.5)
    args = parser.parse_args(argv)
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    if (end - start).days > 400:
        raise SystemExit('Range limited to about 13 months per run')
    run = os.getenv('GITHUB_RUN_ID', 'local') + '-' + os.getenv('GITHUB_RUN_ATTEMPT', '1')
    totals = dict(meetings=0, stored=0, commits=0)
    # Acquire and save one month at a time so progress survives a later failure.
    for year, month in months(start, end):
        first = max(start, date(year, month, 1))
        last = min(end, date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1))
        fetched, files = acquire(first, last, delay=args.delay, keep_pdf=args.keep_pdf, limit=args.limit)
        manifest = dict(schema='monty.rq-open-data-manifest.v1', source='Racing Queensland', policy=POLICY,
                        attribution='Data: Racing Queensland. Personal non-commercial research use.',
                        range=[first.isoformat(), last.isoformat()], run=run, items=fetched)
        files[f'rq/form/manifest/{first}_{last}_{run}.json'] = json.dumps(manifest, indent=1, sort_keys=True).encode()
        commit(files, f'RQ form guides {first}..{last} [skip ci]', os.environ['MONTY_PRIVATE_RESULTS_TOKEN'])
        totals['meetings'] += len(fetched); totals['stored'] += sum(1 for i in fetched if i['stored']); totals['commits'] += 1
        print(json.dumps(dict(month=f'{year}-{month:02}', meetings=len(fetched), stored=sum(1 for i in fetched if i['stored']))), flush=True)
    print(json.dumps(totals))

if __name__ == '__main__':
    sys.exit(main())
