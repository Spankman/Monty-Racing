"""Save timestamped copies of permitted public tip pages to the private archive.

OLBG terms (olbg.com/use §§7.1, 9.2): personal, non-commercial use permitted;
copying is prohibited only for commercial purposes. This keeps private,
timestamped copies for Monty's own expert track-record research (published
time matters: a tip only counts if saved before the race). Not redistributed.
Polite: identified agent, a few seconds between requests, bounded pages.
"""
import gzip
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from operations.acquire_rq_form import commit

BRANCH = 'expert-research'
INDEX = 'https://www.olbg.com/betting-tips/Horse_Racing/AUS/2'
COURSE = re.compile(r'href="(?:https://www\.olbg\.com)?(/betting-tips/Horse_Racing/AUS/[A-Za-z0-9_%-]+/2)"')
AGENT = 'MontyRacing-personal-research/1.0 (non-commercial)'


def get(url):
    request = urllib.request.Request(url, headers={'User-Agent': AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, b''


def capture(fetch=get, max_pages=16, delay=3.0):
    now = datetime.now(timezone.utc)
    stamp = now.strftime('%Y%m%dT%H%M%SZ')
    status, index = fetch(INDEX)
    pages = [(INDEX, status, index, datetime.now(timezone.utc))]
    for path in sorted(set(COURSE.findall(index.decode('utf-8', 'replace'))))[:max_pages - 1]:
        time.sleep(delay)
        url = 'https://www.olbg.com' + path
        pages.append((url, *fetch(url), datetime.now(timezone.utc)))
    files, items = {}, []
    for url, code, body, fetched in pages:
        name = re.sub(r'[^A-Za-z0-9]+', '_', url.split('olbg.com/')[1]).strip('_')
        if code == 200 and body:
            files[f'olbg/{now:%Y-%m-%d}/{stamp}/{name}.html.gz'] = gzip.compress(body, mtime=0)
        items.append(dict(url=url, http=code, bytes=len(body), sha256=hashlib.sha256(body).hexdigest(),
                          fetched_at=fetched.isoformat()))
    files[f'olbg/{now:%Y-%m-%d}/{stamp}/manifest.json'] = json.dumps(dict(
        source='OLBG Australian horse racing tips', terms='olbg.com/use 7.1, 9.2 personal non-commercial use',
        items=items), indent=1).encode()
    return files, items


def main():
    files, items = capture()
    import operations.acquire_rq_form as rq
    rq.BRANCH = BRANCH
    commit(files, 'Expert tip pages capture [skip ci]', os.environ['MONTY_PRIVATE_RESULTS_TOKEN'])
    print(json.dumps(dict(pages=len(items), saved=len(files) - 1)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
