"""Tasmanian stewards reports → live S3 flags only (owner 30 Dec 2026: "3", flags only, no archive).

Terms (Grok, #260, 30 Dec): personal, caching-only use; no database or archive. So each report is read, the S3 flag
(raced wide without cover, the exact Study 7 definition and QLD regex) is extracted, and the report is DISCARDED.
Only {normalised horse: [dates]} and a processed-URL receipt are kept, privately. Live dates from 1 Nov 2026 only.
robots.txt is honoured with a 10-second minimum delay.
"""
from datetime import date, datetime
import io
import json
import os
import re
import sys
import time
import urllib.request
import urllib.robotparser
from urllib.parse import unquote, urljoin
from zoneinfo import ZoneInfo

HOST = 'https://tasracing.com.au'
UA = 'MontyResearchBot/1.0 (+https://github.com/Spankman/Monty-Racing; personal non-commercial research)'
DELAY = 10
LIVE_FROM = date(2026, 11, 1)
LIMIT = 20
FLAGS = 'stewards/live-index/tas_s3.json'
STATE = 'state/tas-stewards.json'
HEADING = re.compile(r'^\s*race\s*\d+\b', re.I)
# A runner row: optional finishing position, saddlecloth, then the horse in capitals.
ROW = re.compile(r"^\s*(?:\d+\s+)?\d+\s+([A-Z][A-Z'’.\- ]*[A-Z'’])\s+(?:\(\w+\)\s+)?\d")
PDF_DATE = re.compile(r'/(\d{4}-\d{2}-\d{2})[^/]*stewards[^/]*\.pdf$', re.I)


def season_pages(today):
    first = today.year if today.month >= 8 else today.year - 1
    return [f'{HOST}/integrity/thoroughbred/stewards-reports-thoroughbreds-{first}-{first + 1}']


def runners(text):
    """{horse: comment} per race from extracted text. Continuation lines join the current runner."""
    out, current = [], None
    for line in (l.strip() for l in text.splitlines()):
        if not line:
            continue
        if HEADING.match(line):
            current = None
            continue
        m = ROW.match(line)
        if m:
            current = dict(horse=m.group(1).strip(), comment=line[m.end(1):].strip())
            out.append(current)
        elif current is not None and not re.match(r'^\d', line):
            current['comment'] += ' ' + line
    return out


def flagged(text):
    from research.rq_stewards import incident_evidence
    from research.study7_stewards_20261230 import flags
    from research.form_blend_dataset import horse_name
    names = []
    for row in runners(text):
        f = flags(dict(incidents=incident_evidence(row['comment'])))
        if f and f['S3']:
            names.append(horse_name(row['horse']))
    return [n for n in dict.fromkeys(names) if n]


class Polite:
    def __init__(self):
        raw = self.get(f'{HOST}/robots.txt', wait=False)
        self.robots = urllib.robotparser.RobotFileParser()
        self.robots.parse(raw.decode('utf-8', 'replace').splitlines())
        self.delay = max(DELAY, self.robots.crawl_delay(UA) or 0)

    def get(self, url, wait=True):
        if wait:
            if not self.robots.can_fetch(UA, url):
                raise PermissionError(f'robots_disallow:{url}')
            time.sleep(self.delay)
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()


def collect(http, state, flags_doc, today, limit=LIMIT):
    from pypdf import PdfReader
    todo = []
    for page in season_pages(today):
        html = http.get(page).decode('utf-8', 'replace')
        for href in dict.fromkeys(re.findall(r'''href=["']([^"']+\.pdf)''', html, re.I)):
            url = urljoin(HOST, href)
            m = PDF_DATE.search(unquote(url))
            if m and LIVE_FROM.isoformat() <= m.group(1) <= today.isoformat() and url not in state:
                todo.append((m.group(1), url))
    done = 0
    for day, url in sorted(todo)[:limit]:
        try:
            text = '\n'.join(p.extract_text() or '' for p in PdfReader(io.BytesIO(http.get(url))).pages)
        except Exception as exc:  # noqa: BLE001
            state[url] = dict(date=day, status='error', reason=type(exc).__name__)
            continue
        names = flagged(text)
        rows = len(runners(text))
        del text                                    # terms: no archive — nothing of the report is kept
        for name in names:
            flags_doc.setdefault(name, [])
            if day not in flags_doc[name]:
                flags_doc[name].append(day)
        state[url] = dict(date=day, status='stored_flags' if rows else 'parse_no_runner_rows', runners=rows,
                          flagged=len(names))
        done += 1
    return dict(pending=len(todo), processed=done)


def main(argv):
    from operations.private_delivery import Sink
    from operations import acquire_rq_form
    token = os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    sink = Sink(token=token, branch='factor-research')
    state = json.loads(sink.read(STATE) or b'{}')
    flags_doc = json.loads(sink.read(FLAGS) or b'{}').get('horses', {})
    today = datetime.now(ZoneInfo('Australia/Brisbane')).date()
    summary = collect(Polite(), state, flags_doc, today, int(argv[0]) if argv else LIMIT)
    acquire_rq_form.BRANCH = 'factor-research'
    acquire_rq_form.commit({
        STATE: json.dumps(state, sort_keys=True, indent=1).encode(),
        FLAGS: json.dumps(dict(schema='monty-stewards-s3-live/1', state='TAS', built_for=today.isoformat(),
                               horses={k: sorted(v) for k, v in sorted(flags_doc.items())}), sort_keys=True,
                          indent=1).encode()}, 'TAS stewards S3 flags (flags only) [skip ci]', token)
    print(json.dumps(dict(summary, reports_seen=len(state), flagged_horses=len(flags_doc)), sort_keys=True))


if __name__ == '__main__':
    main(sys.argv[1:])
