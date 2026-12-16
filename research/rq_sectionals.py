"""QLD thoroughbred sectionals collector: owner 17 Dec 2026 (§7 sectionals, pace, track bias).

Racing Queensland's thoroughbred sectionals page lists one set of files per meeting:
  /RacingFile.ashx?path=/Sectional/<YYYYMMDD>_<Venue>_T.csv    (Sep 2023 on)
  /RacingFile.ashx?path=/Sectional/<YYYYMMDD>_<Venue>_T.zip    (Oct 2022 on)
  /RacingFile.ashx?path=/Sectional/<YYYYMMDD>_<Venue>_T.pdf    (Nov 2022 on)
  /RacingFile.ashx?path=/ThoroughbredPositionMap/<YYYYMMDD>_<Venue>_T_PM.pdf   (predicted maps, Feb 2025 on)
(_G files are greyhounds and are ignored.)

This first version only collects: per meeting it keeps the CSV and ZIP when listed (the PDF only when neither is),
plus the position map, gzipped, in the PRIVATE archive (branch factor-research, raw/rq-sectionals/). Parsing into
per-runner splits comes next, once the raw formats have been checked. Personal, non-commercial research only.

Same safeguards as research/rq_stewards.py: robots.txt read first (stop if it can't be read), disallowed paths
skipped, identified agent, 3 s between requests, no redirects, bounded runs, resumable private checkpoint.
Position maps were fetched after the fact: their pre-race publication time is NOT verified by this collector.
"""
import argparse
import base64
import gzip
import hashlib
import json
import os
import re
import subprocess
import time
from collections import Counter
from datetime import date, datetime
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener
from zoneinfo import ZoneInfo

from research.rq_stewards import AGENT, BASE, NoRedirect, robots_allowed

BRANCH = 'factor-research'
STATE = 'state/rq-sectionals.json'
COVERAGE = 'coverage/rq-sectionals.json'
INDEX = '/industry/thoroughbred/thoroughbred-sectionals'
LINK = re.compile(r'RacingFile\.ashx\?path=/(Sectional|ThoroughbredPositionMap)/(\d{8})_([A-Za-z0-9_-]+?)_T(_PM)?\.(csv|zip|pdf)')
MAX_BYTES = 25_000_000


def index_links(html):
    """{(date, venue): {'csv'|'zip'|'pdf'|'map': path}} for thoroughbred files only."""
    meetings = {}
    for folder, day, venue, pm, ext in LINK.findall(html):
        kind = 'map' if folder == 'ThoroughbredPositionMap' else ext
        if kind == 'map' and ext != 'pdf':
            continue
        key = (f'{day[:4]}-{day[4:6]}-{day[6:]}', venue)
        meetings.setdefault(key, {})[kind] = f"/RacingFile.ashx?path=/{folder}/{day}_{venue}_T{pm}.{ext}"
    return meetings


def wanted(files):
    """CSV and ZIP when listed; the PDF only if neither is; plus the position map."""
    picks = [k for k in ('csv', 'zip') if k in files] or [k for k in ('pdf',) if k in files]
    return picks + (['map'] if 'map' in files else [])


class QueenslandFiles:
    def __init__(self, delay=3.0):
        self.opener = build_opener(NoRedirect())
        self.delay, self.last, self.robots = delay, None, None

    def request(self, path):
        if not path.startswith('/') or '//' in path.split('?')[0] or '%' in path:
            raise ValueError('Expected a canonical Queensland path')
        if self.last is not None:
            time.sleep(max(0, self.delay - (time.monotonic() - self.last)))
        self.last = time.monotonic()
        try:
            with self.opener.open(Request(BASE + path, headers={'User-Agent': AGENT}), timeout=60) as response:
                body = response.read(MAX_BYTES + 1)
                return (response.status, body) if len(body) <= MAX_BYTES else ('oversize', b'')
        except HTTPError as error:
            return error.code, b''
        except (OSError, URLError):
            return 'network_error', b''

    def get(self, path):
        if self.robots is None:
            status, body = self.request('/robots.txt')
            if status not in (200, 404, 410) or body.lstrip().startswith(b'<'):
                return 'robots_unavailable', b''
            self.robots = body.decode('utf-8-sig', 'replace')
        if not robots_allowed(self.robots, path):
            return 'robots_skip', b''
        return self.request(path)


def encode(item):
    return json.dumps(item, ensure_ascii=False, indent=1, sort_keys=True).encode()


def coverage(state):
    items = [v for k, v in state.items() if not k.startswith('_')]
    kinds = Counter(kind for v in items for kind in v.get('files', {}))
    return dict(meetings=len(items), statuses=Counter(v['status'] for v in items), files=kinds,
                bytes=sum(f['bytes'] for v in items for f in v.get('files', {}).values()),
                first=min((v['date'] for v in items), default=None), last=max((v['date'] for v in items), default=None))


def collect(start, end, *, http, state, save, limit):
    """Fetch the index, then each meeting's files in [start, end], oldest first, at most `limit` files per run."""
    status, body = http.get(INDEX)
    if status != 200:
        raise SystemExit(f'index: {status}')
    meetings = index_links(body.decode('utf-8', 'replace'))
    state['_index'] = dict(fetched_at=datetime.now(ZoneInfo('UTC')).isoformat(timespec='seconds'),
                           meetings=len(meetings))
    files, fetched = {}, 0
    for (day, venue), links in sorted(meetings.items()):
        if not (start.isoformat() <= day <= end.isoformat()):
            continue
        key = f'{day}/{venue}'
        entry = state.get(key) or dict(date=day, venue=venue, files={}, status='pending')
        for kind in wanted(links):
            if kind in entry['files']:
                continue
            if fetched >= limit:
                break
            code, raw = http.get(links[kind])
            fetched += 1
            if code == 'robots_unavailable':
                raise SystemExit('robots.txt unavailable: stopping')
            if code != 200 or not raw:
                entry.setdefault('errors', {})[kind] = str(code)
                continue
            ext = 'pdf' if kind == 'map' else kind
            name = f"raw/rq-sectionals/{day}/{venue}{'_PM' if kind == 'map' else ''}.{ext}.gz"
            files[name] = gzip.compress(raw, mtime=0)
            entry['files'][kind] = dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                                        source=links[kind])
        entry['status'] = 'stored' if all(k in entry['files'] for k in wanted(links)) else (
            'partial' if entry['files'] else 'failed')
        state[key] = entry
        if len(files) >= 20:
            files.update({STATE: encode(state), COVERAGE: encode(coverage(state))})
            save(files)
            files = {}
        if fetched >= limit:
            break
    files.update({STATE: encode(state), COVERAGE: encode(coverage(state))})
    save(files)
    return coverage(state)


def state_from_archive(token):
    env = dict(os.environ, GH_TOKEN=token)
    repo = 'repos/Spankman/Monty-Private-Archive'
    private = subprocess.run(['gh', 'api', repo, '--jq', '.private'], env=env, text=True,
                             capture_output=True, timeout=60, check=True)
    if private.stdout.strip() != 'true':
        raise RuntimeError('Private archive required')
    result = subprocess.run(['gh', 'api', f'{repo}/contents/{STATE}?ref={BRANCH}', '--jq', '.content'],
                            env=env, text=True, capture_output=True, timeout=60)
    if result.returncode:
        if 'HTTP 404' in result.stderr:
            return {}
        raise RuntimeError('Private checkpoint read failed')
    return json.loads(base64.b64decode(result.stdout))


def main():
    from operations import acquire_rq_form
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', type=date.fromisoformat, required=True)
    parser.add_argument('--end', type=date.fromisoformat, required=True)
    parser.add_argument('--limit', type=int, default=150)
    args = parser.parse_args()
    today = datetime.now(ZoneInfo('Australia/Brisbane')).date()
    if not (date(2022, 1, 1) <= args.start <= args.end <= today and 1 <= args.limit <= 300):
        parser.error('Use a date range from 2022 to today and a limit of 1-300 files')
    token = os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    acquire_rq_form.BRANCH = BRANCH
    state = state_from_archive(token)
    summary = collect(args.start, args.end, http=QueenslandFiles(), state=state, limit=args.limit,
                      save=lambda files: acquire_rq_form.commit(files, 'QLD sectionals research checkpoint [skip ci]', token))
    print(json.dumps(summary, sort_keys=True))     # aggregate only: no data in public logs


if __name__ == '__main__':
    main()
