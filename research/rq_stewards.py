"""Collect Racing Queensland stewards reports for private, non-commercial research."""
import argparse
import base64
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
from html.parser import HTMLParser
import json
import os
import re
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

BASE = 'https://www.racingqueensland.com.au'
AGENT = 'MontyRacing-personal-research/1.0'
BRANCH = 'factor-research'
STATE = 'state/rq-stewards.json'
COVERAGE = 'coverage/rq-stewards.json'
YEARLY = 'coverage/rq-stewards-yearly.json'
ROBOTS_BASELINE = 'state/rq-stewards-backfill-robots.json'
ATTRIBUTION = 'Source: Racing Queensland / Queensland Racing Integrity Commission, State of Queensland.'
MEETING = re.compile(r'/racing/full-calendar/thoroughbred/meeting/([a-z0-9_-]+)/([0-9]{8})(?=[/?#"\s<])', re.I)
RACE = re.compile(r'^Race\s+(\d+)\b(?:\s*[:.\-–—]\s*|\s+)([$A-Z0-9].*?\d\s*(?:m|metres?)\s*\)?\s*[:.]?)$', re.I)
REPORT_TITLE = re.compile(r'^(?:Queensland\s*Racing Integrity Commission\s+)?(?:Race Day )?Stewards[’\x27]? Report$', re.I)
LEGACY_REPORT_TITLE = re.compile(r"^[\w .’'&-]{1,80} Stewards[’\x27]? Report[:.]?$", re.I)
ACTIVE_POSTPONEMENT = re.compile(
    r'\bStewards\b.{0,240}\b(?:abandoned|postponed) (?:the|this) meeting\b', re.I)
ABANDONED = re.compile(
    r'\b(?:meeting (?:was |has been |is )?(?:subsequently |officially )?(?:abandoned|postponed)|'
    r'(?:abandoned|postponed) meeting|(?:all races|racing) (?:were |was |has been )?abandoned|'
    # 29 Dec: pre-meeting inspection notices, e.g. 2021 "Stewards deemed the track to be unsuitable for racing".
    r'stewards (?:deemed|declared) the track (?:to be )?(?:unsuitable|unsafe) for racing)\b', re.I)
NO_REPORT = re.compile(
    r'^(?:no (?:stewards? report|races?) (?:is |are )?(?:available|scheduled)|'
    r'stewards? report (?:is )?(?:not available|unavailable|not published))[.!]?$', re.I)
NO_RACING = {'abandoned', 'no_report', 'trial'}
UNVERIFIED = {'unverified_abandonment', 'unverified_no_report', 'report_link_unresolved', '404', '410'}
DOOMBEN_UNRESOLVED = '2020-02-29/doom'
RUNNER = re.compile(r"^([^\W_][\w .’‘'()&/\-]+?)(?:\s+[–—-]\s*|[–—-]\s+)(.+)$")
# One historical text-only CMS format marks runner names by capitals, then
# starts a separate sentence without a dash. Restrict it to report race blocks
# with no normal runner lines, and to racing-comment sentence openers.
LEGACY_RUNNER = re.compile(
    r"^([A-Z][A-Z0-9’'/-]*(?: [A-Z][A-Z0-9’'/-]*){0,7}) "
    r"((?:Began|Buffered|Bumped|Jockey|Laid|Near|Passing|Raced|Rounding|Slow|"
    r"Steadied|Stood|Tightened|Trainer|Underwent)\b.+)$")

# 29 Dec: 2021 country reports write "HORSE NAME: comment" (colon, capitals). Fallback only,
# like LEGACY_RUNNER: used when no dash-style runner lines are found in at least two races.
_SMALL = r"(?:of|the|a|an|and|in|on|de|la|le|du|von|van|at|to|my|for|is|el)"
_TITLE_WORD = r"[A-Z][\w’‘'.&/()-]*"
COLON_RUNNER = re.compile(
    r"^([A-Z][A-Z0-9’‘'.,()&/ -]{0,40}[A-Z0-9)’']"                                  # capitals: MAN, ONA MISSION
    rf"|{_TITLE_WORD}(?: (?:{_TITLE_WORD}|{_SMALL})){{0,6}}):\s+(\S.+)$")         # 29 Dec: title case: God of Mischief
# 29 Dec: 2021 country reports also write "HORSE NAME, comment" (capitals, comment may start on the next line).
COMMA_RUNNER = re.compile(r"^([A-Z][A-Z0-9’‘'.()&/ -]{0,40}[A-Z0-9)’']),\s*(.*)$")
COLON_SKIP = {'GENERAL', 'OFFICIALS', 'WEATHER', 'TRACK', 'RAIL', 'PENETROMETER', 'STEWARDS', 'RACE',
              'JOCKEY', 'TRAINER', 'CHAIRMAN', 'JUDGE', 'STARTER', 'VETERINARIAN', 'CLERK', 'SWAB', 'NOTE',
              'SUMMARY', 'PROTEST', 'INQUIRY', 'SCRATCHINGS', 'LATE', 'GEAR', 'APPRENTICE'}

INCIDENTS = {name: re.compile(pattern, re.I) for name, pattern in {
    'slow_or_awkward_begin': r'\b(?:slow (?:to begin|into stride)|(?:began|jumped|begun) (?:slowly|awkwardly)|awkward(?:ly)? (?:start|away|beginning))\b',
    'wide_without_cover': r'\bwide(?: [\w-]+){0,5} without cover\b',
    'held_up': r'\bheld up\b',
    'checked_hampered_crowded': r'\b(?:checked|hampered|crowded)\b',
    'over_raced': r'\bover[- ]?rac(?:e[ds]?|ing)\b',
    'laid_in_out': r'\b(?:laid|hung|laying) (?:in|out)\b',
    'vet_findings': r'\b(?:veterinar\w+|vet(?:ted)?|lame|lameness|bled)\b',
    'late_gear': r'\b(?:late gear|gear chang\w+|blinkers?|winkers?|tongue[- ]tie|plates?|bar plates|lugging bit|pacifiers?)\b',
    'gelding_mention': r'\bgeld(?:ing|ed)\b',
}.items()}


class ReportHTML(HTMLParser):
    """Read block lines in the page and in the CMS report body."""
    blocks = {'article', 'div', 'p', 'br', 'li', 'tr', 'td', 'h1', 'h2', 'h3', 'h4', 'h5'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.page, self.body = [], []
        self.depth = 0
        self.hidden = False
        self.links = []

    def boundary(self):
        self.page.append('\n')
        if self.depth:
            self.body.append('\n')

    def handle_starttag(self, tag, attrs):
        if tag in {'a', 'link'} and (href := dict(attrs).get('href')):
            self.links.append((dict(attrs).get('rel'), href))
        if tag in {'script', 'style'}:
            self.hidden = True
        if tag in self.blocks:
            self.boundary()
        if tag == 'div' and (self.depth or 'cke_editable' in dict(attrs).get('class', '').split()):
            self.depth += 1

    def handle_endtag(self, tag):
        if tag in {'script', 'style'}:
            self.hidden = False
        if tag in self.blocks:
            self.boundary()
        if tag == 'div' and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if not self.hidden:
            normalized = re.sub(r'\s+', ' ', data)
            self.page.append(normalized)
            if self.depth:
                self.body.append(normalized)


class MeetingHTML(HTMLParser):
    """Read meeting-owned headers and structured race statuses, excluding site chrome."""
    void = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link',
            'meta', 'param', 'source', 'track', 'wbr'}
    header = {'c-race-header__titles', 'c-race-header__update-time',
              'c-race-header__status', 'c-meeting-status', 'meeting-status'}
    chrome = ('c-nav', 'c-site-header', 'c-site-footer', 'c-news', 'c-banner',
              'site-nav', 'site-header', 'site-footer', 'ticker', 'news', 'banner', 'footer')

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.headers = []
        self.race_status = {}

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        classes = set((fields.get('class') or '').split())
        excluded = bool(self.stack and self.stack[-1][1]) or tag in {
            'nav', 'footer', 'aside', 'script', 'style'} or any(
            item.lower().startswith(self.chrome) for item in classes)
        active = bool(self.stack and self.stack[-1][2]) or tag == 'h1' or bool(classes & self.header)
        if not excluded and active and tag in ReportHTML.blocks:
            self.headers.append('\n')
        race = fields.get('data-race-number') or ''
        status = (fields.get('data-race-status') or '').lower()
        if not excluded and race.isdecimal() and status:
            self.race_status.setdefault(int(race), set()).add(status)
        if tag not in self.void:
            self.stack.append((tag, excluded, active))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.void:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                _, excluded, active = self.stack[index]
                if tag in ReportHTML.blocks and active and not excluded:
                    self.headers.append('\n')
                del self.stack[index:]
                return

    def handle_data(self, data):
        if self.stack and not self.stack[-1][1] and self.stack[-1][2]:
            self.headers.append(re.sub(r'\s+', ' ', data))


NEGATION = re.compile(r"\b(?:not|never|neither|no evidence of|denied|didn’t|didn't)\b", re.I)
ADVERSE_VET = re.compile(r'\b(?:lame(?:ness)?|bled|injur\w+|sore(?:ness)?|abrasion\w*|'
                         r'certificat\w+ of soundness|unfit to race|respiratory noise)\b', re.I)
ROUTINE_VET = re.compile(r'\b(?:no (?:significant |apparent )?(?:abnormalit\w+|findings|injur\w+)'
                         r'|no significant findings|passed fit|cleared to race|routine|swabb\w+)\b', re.I)


def incident_evidence(comment):
    incidents = []
    for sentence in re.split(r'(?<=[.!?])\s+|;\s*', comment):
        for category, pattern in INCIDENTS.items():
            for match in pattern.finditer(sentence):
                before = sentence[:match.start()]
                after = sentence[match.end():]
                words = before.lower().split()[-5:]
                negated = bool(NEGATION.search(' '.join(words)))
                role = 'unclear'
                if category == 'checked_hampered_crowded' and re.search(r'\b(?:caus\w+|forc\w+)\b', before, re.I):
                    role = 'cause'
                elif category in {'held_up', 'checked_hampered_crowded'}:
                    if re.search(r'^(?:\s+\w+){0,3}\s+another runner\b', after, re.I):
                        role = 'cause'
                    elif category == 'held_up' or re.search(r'\b(?:was|were|being|became)\b', ' '.join(words), re.I):
                        role = 'victim'
                elif category in {'slow_or_awkward_begin', 'over_raced', 'laid_in_out'}:
                    role = 'own_action'
                item = {'incident': category, 'role': role, 'negated': negated, 'evidence': sentence.strip()}
                if category == 'vet_findings':
                    routine = ROUTINE_VET.search(sentence)
                    adverse = ADVERSE_VET.search(sentence)
                    item['vet_finding'] = ('unclear' if routine and adverse else 'routine' if routine else
                                           'adverse' if adverse and not negated else 'unclear')
                if item not in incidents:
                    incidents.append(item)
    return incidents


def lines(parts):
    return [line for value in ''.join(parts).splitlines() if (line := ' '.join(value.split()))]


def parse_report(raw):
    html = ReportHTML()
    html.feed(raw.decode('utf-8', 'replace'))
    page, report = lines(html.page), join_split_race_headings(lines(html.body))
    commission_report = any(re.fullmatch(r'Queensland\s*Racing Integrity Commission', line, re.I)
                            for line in report[:5]) and any(RACE.fullmatch(line) for line in report)
    legacy_title = (any(LEGACY_REPORT_TITLE.fullmatch(line) for line in report[:12])
                    and any(RACE.fullmatch(line) for line in report))
    # 29 Dec: some reports (e.g. Gold Coast Jan 2022) drop the title line; accept a body with 2+ race headings
    # on a page that names the Integrity Commission.
    untitled = (sum(bool(RACE.fullmatch(line)) for line in report) >= 2
                and any(re.search(r'Integrity Commission', line, re.I) for line in page))
    if (not commission_report and not legacy_title and not untitled
            and not any(REPORT_TITLE.fullmatch(line) for line in report)):
        status, reason = meeting_notice(report)
        return {'header': {}, 'races': {}, 'runner_roster': False, 'status': status or 'parse_no_runner_rows',
                'status_reason': reason}
    header = {}
    for field, label in {'track_rating': r'Track(?: Rating| Condition)?', 'rail': 'Rail',
                         'penetrometer': 'Penetrometer(?: Reading)?'}.items():
        for group in (report[:20], page):
            for i, line in enumerate(group):
                match = re.search(
                    rf'(?:^|\s){label}\s*[:–-]\s*(.*?)(?=\s*(?:RAIL|PENETROMETER|TRACK RATING)\s*[:–-]|$)',
                    line, re.I) or re.fullmatch(rf'({label})', line, re.I)
                if match:
                    value = match[1] if match[1].lower() != line.lower() else (group[i + 1] if i + 1 < len(group) else '')
                    if field == 'track_rating':
                        value = re.match(r'(?i)(?:Dirt(?:\s+(?:Firm|Good|Soft|Heavy))?|Firm|Good|Soft|Heavy|Synthetic)(?:\s*\(?\d+\)?)?', value)
                        value = value[0] if value else ''
                    if value and value not in {'–', '-', 'N/A'}:
                        header[field] = value
                        break
            if field in header:
                break
    races = report_runners(report, RUNNER)
    if not any(races.values()):
        legacy = report_runners(report, LEGACY_RUNNER)
        if sum(bool(runners) for runners in legacy.values()) >= 2:
            races = legacy
    for fallback in (COLON_RUNNER, COMMA_RUNNER):
        if not any(races.values()):
            found = report_runners(report, fallback)
            if sum(bool(runners) for runners in found.values()) >= 2:
                races = found
    for row in (row for race in races.values() for row in race):
        row['incidents'] = incident_evidence(row['comment'])
        row['mentions'] = list(dict.fromkeys(e['incident'] for e in row['incidents'] if not e['negated']))
    status, reason = meeting_notice(report) if not any(races.values()) else ('stored', None)
    return {'header': header, 'races': races, 'runner_roster': False, 'status': status or 'parse_no_runner_rows',
            'status_reason': reason}


# 29 Dec: dividend and refund notes look like runner lines ("1st- 9cents the win", "Win Bets – NAME").
JUNK_NAME = re.compile(r'^(?:\d+(?:st|nd|rd|th)|(?:win|place|each[- ]way|exotic) bets?\b.*|dividends?\b.*|refunds?\b.*)$', re.I)


def join_split_race_headings(report):
    """29 Dec: join a race heading split over two lines ("Race 1: NAME QTIS 2-Y-O" / "Handicap 1200 metres")."""
    out, i = [], 0
    while i < len(report):
        line = report[i]
        if (re.match(r'^Race\s+\d+\b', line, re.I) and not RACE.fullmatch(line) and i + 1 < len(report)
                and RACE.fullmatch(f'{line} {report[i + 1]}') and not re.match(r'^Race\s+\d+\b', report[i + 1], re.I)):
            out.append(f'{line} {report[i + 1]}')
            i += 2
            continue
        out.append(line)
        i += 1
    return out


def report_runners(report, matcher):
    races = {}
    runner = None
    race = None
    for line in report:
        if re.fullmatch(r'(?:STEWARDS )?RACE DAY SUMMARY.*|Summary of action concerning.*', line, re.I):
            break
        heading = RACE.fullmatch(line)
        if heading:
            race = races.setdefault(int(heading[1]), [])
            runner = None
        elif race is not None and (entry := matcher.fullmatch(line)):
            name, comment = entry[1].strip(), entry[2]
            if JUNK_NAME.match(name):
                runner = None
                continue
            if (matcher in (COLON_RUNNER, COMMA_RUNNER)
                    and name.split()[0].upper().rstrip('S') in {w.rstrip('S') for w in COLON_SKIP}):
                runner = None
                continue
            if matcher is LEGACY_RUNNER and name.split()[0] in {'GENERAL', 'STEWARDS', 'RACE', 'JOCKEY', 'TRAINER'}:
                runner = None
                continue
            runner = next((row for row in race if row['horse'] == name), None)
            if runner:
                runner['comment'] += ' ' + comment
            else:
                runner = {'horse': name, 'comment': comment}
                race.append(runner)
        elif runner and not re.match(r'^(Race\s+\d+|GENERAL|STEWARDS)', line, re.I):
            runner['comment'] += ' ' + line
    return races


def meeting_notice(report):
    for line in report:
        if match := ABANDONED.search(line) or ACTIVE_POSTPONEMENT.search(line):
            return 'abandoned', line[match.start():].strip(' *')[:240]
        if NO_REPORT.fullmatch(line):
            return 'no_report', 'official report or racing unavailable notice'
    return None, None


def confirm_missing_report(http, meeting_path):
    # A report 404 alone is ambiguous. Confirm that the same official thoroughbred
    # meeting exists and is showing no report link, or has an explicit notice.
    status, raw = http.get(meeting_path)
    if status != 200:
        return status, None, None, raw
    return (*classify_meeting(raw, meeting_path), raw)


def classify_meeting(raw, meeting_path):
    document = raw.decode('utf-8', 'replace')
    html = ReportHTML()
    html.feed(document)
    canonical = any(rel == 'canonical' and urlsplit(href).path.rstrip('/') == meeting_path
                    for rel, href in html.links)
    race_links = any(re.fullmatch(re.escape(meeting_path) + r'/race/\d+/?', urlsplit(href).path)
                     for _, href in html.links)
    if not (canonical or race_links):
        return 'meeting_unverified', None, None
    scoped = MeetingHTML()
    scoped.feed(document)
    page = lines(scoped.headers)
    notice_status, reason = meeting_notice(page)
    declared = {int(match[1]) for _, href in html.links
                if (match := re.fullmatch(re.escape(meeting_path) + r'/race/(\d+)/?', urlsplit(href).path))}
    if (declared and declared == scoped.race_status.keys()
            and all(status <= {'abandoned', 'postponed'} for status in scoped.race_status.values())):
        return 200, 'abandoned', 'all races in the official meeting race list marked abandoned or postponed'
    if not notice_status and any(re.search(r'\|\s*Barrier Trials?$', line, re.I) for line in page):
        return 200, 'trial', 'official meeting classified as a barrier trial'
    if not notice_status:
        heading = next((line for line in page if re.search(
            r'(?:Turf Club|Jockey Club|Race Club|Racing Club) (?:Abandoned|Postponed)$', line, re.I)), None)
        if heading:
            return 200, 'abandoned', heading[:240]
    if notice_status:
        return 200, notice_status, reason
    report_path = meeting_path + '/stewards-report'
    if not any(urlsplit(urljoin(BASE + meeting_path + '/', href)).path.rstrip('/') == report_path
               for _, href in html.links):
        return 200, 'no_report', 'official thoroughbred meeting page has no stewards report link'
    return 200, None, None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def robots_allowed(body, path):
    """Apply robots rules to canonical paths, including wildcard and longest-match precedence."""
    groups = []
    agents, rules = [], []
    for line in body.splitlines():
        key, sep, value = line.partition('#')[0].partition(':')
        if not sep:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == 'user-agent':
            if rules:
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(value.lower())
        elif agents and key in {'allow', 'disallow'}:
            rules.append((key == 'allow', value))
    groups.append((agents, rules))
    product = AGENT.split('/')[0].lower()
    exact = [r for a, r in groups if product in a]
    applicable = exact or [r for a, r in groups if '*' in a]
    matches = [(0, True)]
    for group in applicable:
        for allow, value in group:
            if not value:
                continue
            pattern = re.escape(value.removesuffix('$')).replace(r'\*', '.*')
            if re.match(pattern + ('$' if value.endswith('$') else ''), path):
                matches.append((len(value.removesuffix('$').replace('*', '').encode()), allow))
    return max(matches)[1]


class QueenslandHTTP:
    def __init__(self):
        self.opener = build_opener(NoRedirect())
        self.last = None
        self.robots = None

    def request(self, path):
        target = urlsplit(path)
        if not path.startswith('/') or target.netloc or target.scheme or '%' in path:
            raise ValueError('Expected a canonical Queensland path')
        if self.last is not None:
            time.sleep(max(0, 3.0 - (time.monotonic() - self.last)))
        self.last = time.monotonic()
        try:
            with self.opener.open(Request(BASE + path, headers={'User-Agent': AGENT}), timeout=30) as response:
                body = response.read(4_000_001)
                return (response.status, body) if len(body) <= 4_000_000 else ('oversize', b'')
        except HTTPError as error:
            return error.code, b''
        except (OSError, URLError):
            return 'network_error', b''

    def load_robots(self):
        if self.robots is None:
            status, body = self.request('/robots.txt')
            if status not in (200, 404, 410) or body.lstrip().startswith(b'<'):
                return False
            self.robots = body.decode('utf-8-sig', 'replace')
            self.robots_sha256 = hashlib.sha256(str(status).encode() + b'\n' + body).hexdigest()
        return True

    def get(self, path):
        if not self.load_robots():
            return 'robots_unavailable', b''
        if not robots_allowed(self.robots, path):
            return 'robots_skip', b''
        return self.request(path)


def encode(item):
    return json.dumps(item, ensure_ascii=False, indent=1, sort_keys=True).encode()


def state_from_archive(token, path=STATE):
    # A fetch error prevents writes. Only a verified 404 means no existing state.
    env = dict(os.environ, GH_TOKEN=token)
    repo = 'repos/Spankman/Monty-Private-Archive'
    result = subprocess.run(['gh', 'api', repo, '--jq', '.private'], env=env, text=True,
                            capture_output=True, timeout=60, check=True)
    if result.stdout.strip() != 'true':
        raise RuntimeError('Private archive required')
    result = subprocess.run(['gh', 'api', f'{repo}/contents/{path}?ref={BRANCH}', '--jq', '[.content, .sha] | @tsv'],
                            env=env, text=True, capture_output=True, timeout=60)
    if result.returncode:
        if 'HTTP 404' in result.stderr:
            return {}
        raise RuntimeError('Private checkpoint read failed')
    content, sha = (result.stdout.rstrip('\n').split('\t') + [''])[:2]
    if not content.strip():
        # 30 Dec: files over 1 MB come back from the contents API with no content; read the blob by SHA instead.
        if not sha:
            raise RuntimeError('Private checkpoint read failed')
        result = subprocess.run(['gh', 'api', f'{repo}/git/blobs/{sha}', '--jq', '.content'],
                                env=env, text=True, capture_output=True, timeout=120, check=True)
        content = result.stdout
    return json.loads(base64.b64decode(content.replace('\\n', '').replace('\n', '')))


def coverage(state):
    items = list(state.values())
    keys = set(INCIDENTS) | {'comment', 'rail', 'track_rating', 'penetrometer'}
    fill = Counter()
    for entry in items:
        fill.update(entry.get('fields', {}))
    rows = sum(entry.get('rows', 0) for entry in items)
    reports = sum(entry.get('status') == 'stored' for entry in items)
    skips = sum(entry.get('robots_skips', 0) for entry in items)
    failures = Counter(str(entry['status']) for entry in items
                       if entry['status'] not in {'stored', 'robots_skip'} | NO_RACING)
    # Header fractions use reports; mention fractions use identifiable comment rows.
    denominator = {key: reports if key in {'rail', 'track_rating', 'penetrometer'} else rows for key in keys}
    counted_rows = sum(entry['rows'] for entry in items if 'flagged_rows' in entry)
    flagged = sum(entry.get('flagged_rows', 0) for entry in items)
    return dict(rows=rows, reports=reports, robots_skips=skips, failures=failures,
                confirmed_abandoned=sum(entry.get('status') == 'abandoned' and
                                        entry.get('classification_verified') is True for entry in items),
                unverified=sum(is_unverified(entry) for entry in items),
                meetings=sum(not key.startswith('calendar/') for key in state),
                incident_rows=flagged, incident_evaluated_rows=counted_rows,
                incident_percent=round(100 * flagged / counted_rows, 2) if counted_rows else None,
                statuses=Counter(str(entry['status']) for entry in items),
                fill={key: {'count': fill[key], 'denominator': denominator[key],
                            'percent': round(100 * fill[key] / denominator[key], 2) if denominator[key] else None}
                      for key in sorted(keys)})


def yearly_coverage(state):
    years = {}
    for key, entry in state.items():
        year = key.removeprefix('calendar/').split('/', 1)[0].split('-', 1)[0]
        years.setdefault(year, {})[key] = entry
    return {year: coverage(items) for year, items in sorted(years.items())}


class ReportLimit(Exception):
    """A resumable in-workflow chunk hit the existing request cap."""


def collect(start, end, *, http, state, save, limit, quarterly=False,
            inventories=None, attempted_keys=None, retained=None, archive_replay=False):
    from operations.acquire_rq_form import months

    files, attempted = {}, 0

    def checkpoint():
        if not files:
            return
        files.update({STATE: encode(state), COVERAGE: encode(coverage(state)), YEARLY: encode(yearly_coverage(state))})
        save(files)
        files.clear()

    for year, month in months(start, end):
        calendar = f'/racing/full-calendar/{year}/{month}'
        saved = inventories.get(f'{year}-{month:02d}') if inventories is not None else None
        status, body = http.get(calendar) if saved is None else (200, b'')
        calendar_key = f'calendar/{year}/{month}'
        if status != 200:
            state[calendar_key] = dict(status=status, robots_skips=int(status == 'robots_skip') +
                                       state.get(calendar_key, {}).get('robots_skips', 0))
            files[COVERAGE] = b''
            print(f'{calendar}: {status}', flush=True)
            checkpoint()
            if quarterly:
                raise SystemExit(f'Quarter stopped: {calendar} {status}')
            continue
        if calendar_key in state and not archive_replay:
            del state[calendar_key]
            files[COVERAGE] = b''
        declared = (MEETING.findall(body.decode('utf-8', 'replace')) if saved is None
                    else [(key.split('/')[1], key.split('/')[0].replace('-', '')) for key in saved])
        meetings = sorted({(day, code.lower()) for code, day in declared
                           if start.strftime('%Y%m%d') <= day <= end.strftime('%Y%m%d')})
        if not meetings:
            state[calendar_key] = dict(status='calendar_no_matches')
            files[COVERAGE] = b''
        meetings.sort(key=lambda pair: (
            f'{pair[0][:4]}-{pair[0][4:6]}-{pair[0][6:]}/{pair[1]}' in state, pair))
        scheduled = {f'{compact[:4]}-{compact[4:6]}-{compact[6:]}/{code}' for compact, code in meetings}
        if quarterly:
            check_month_unverified(year, month, [state.get(key, {}) for key in scheduled])
        for compact, code in meetings:
            day = date.fromisoformat(f'{compact[:4]}-{compact[4:6]}-{compact[6:]}').isoformat()
            key = f'{day}/{code}'
            previous = state.get(key, {})
            if previous.get('status') == 'stored' or (quarterly and previous.get('status') in NO_RACING
                                                           and previous.get('classification_verified') is True):
                continue
            if attempted_keys is not None and key in attempted_keys:
                continue
            if attempted >= limit:
                checkpoint()
                if attempted_keys is not None:
                    raise ReportLimit
                if quarterly:
                    raise SystemExit('Quarter incomplete: report limit reached')
                return coverage(state)
            attempted += 1
            path = f'/racing/full-calendar/thoroughbred/meeting/{code}/{compact}/stewards-report'
            if attempted_keys is not None:
                attempted_keys.add(key)
            cached = retained(key, previous) if retained is not None else None
            status, raw = (200, cached) if cached is not None else http.get(path)
            entry = dict(status=status, robots_skips=previous.get('robots_skips', 0) + int(status == 'robots_skip'))
            if status == 404 and key == DOOMBEN_UNRESOLVED and previous.get('status') == 'report_link_unresolved':
                # The same official meeting page and advertised path were verified offline.
                # Retain that evidence and avoid downloading the meeting page again.
                entry = dict(previous, retry_http_status=status, robots_skips=entry['robots_skips'])
            elif status == 404:
                verification, classified, reason, evidence = confirm_missing_report(
                    http, path.rsplit('/', 1)[0])
                entry.update(report_http_status=404, verification=verification)
                if verification == 'robots_skip':
                    entry['robots_skips'] += 1
                    if attempted_keys is None:
                        print(f"{path.rsplit('/', 1)[0]}: robots_skip", flush=True)
                if classified:
                    digest = hashlib.sha256(evidence).hexdigest()
                    evidence_path = f'raw/rq-stewards/{day}/{code}-meeting-{digest}.html.gz'
                    files[evidence_path] = gzip.compress(evidence, mtime=0)
                    entry.update(status=classified, status_reason=reason, evidence_path=evidence_path,
                                 classification_verified=classified in NO_RACING)
            if status == 200:
                doc = parse_report(raw)
                rows = [row for race in doc['races'].values() for row in race]
                digest = hashlib.sha256(raw).hexdigest()
                raw_path = f'raw/rq-stewards/{day}/{code}-{digest}.html.gz'
                if cached is None:
                    files[raw_path] = gzip.compress(raw, mtime=0)
                if rows:
                    counts = Counter(mention for row in rows for mention in row['mentions'])
                    counts.update(doc['header'].keys())
                    counts['comment'] = len(rows)
                    entry.update(status='stored', rows=len(rows), flagged_rows=sum(bool(row['mentions']) for row in rows), fields=counts)
                    doc.update(date=day, meeting=code, source_url=BASE + path, sha256=digest,
                               source_published_at=None, observed_at=datetime.now(timezone.utc).isoformat(),
                               raw_path=raw_path, attribution=ATTRIBUTION)
                    files[f'stewards/{key}.json'] = encode(doc)
                else:
                    entry.update(status=doc['status'], status_reason=doc['status_reason'], evidence_path=raw_path,
                                 classification_verified=doc['status'] in NO_RACING)
            if (key == DOOMBEN_UNRESOLVED and previous.get('status') == 'report_link_unresolved'
                    and status not in {200, 404, 'robots_skip', 'robots_unavailable'}):
                entry = dict(previous, retry_http_status=status, robots_skips=entry['robots_skips'])
            if attempted_keys is None and entry['status'] in ('robots_skip', 'robots_unavailable'):
                print(f"{path}: {entry['status']}", flush=True)
            state[key] = entry
            files[COVERAGE] = b''
            if quarterly and (entry['status'] in {'robots_skip', 'robots_unavailable'}
                              or entry.get('verification') in {'robots_skip', 'robots_unavailable'}):
                checkpoint()
                target = path if attempted_keys is None else day[:7]
                raise SystemExit(f"Quarter stopped: robots blocked {target}")
            if attempted % 10 == 0:
                checkpoint()
        checkpoint()
        if quarterly:
            check_month_unverified(year, month, [state.get(key, {}) for key in scheduled])
    return coverage(state)


def verify_sample(state, day):
    expected = {
        date(2026, 2, 21): {'doom', 'gcst', 'goon', 'inni', 'twba'},
        date(2026, 7, 25): {'athn', 'bbrg', 'gcst', 'lrch', 'midd', 'mkay', 'twba'},
    }[day]
    sampled = {key.split('/', 1)[1]: value for key, value in state.items()
               if key.startswith(f'{day}/')}
    if (f'calendar/{day.year}/{day.month}' in state or not expected.issubset(sampled)
            or any(value['status'] not in {'stored'} | NO_RACING for value in sampled.values())):
        raise SystemExit(f'{day}: sample acceptance failed; see private coverage and checkpoint')


def is_unverified(entry):
    status = entry.get('status')
    return str(status) in UNVERIFIED or (
        status in {'abandoned', 'no_report'} and entry.get('classification_verified') is not True)


def check_month_unverified(year, month, entries):
    entries = [entry for entry in entries if entry.get('status') != 'trial']
    unverified = sum(is_unverified(entry) for entry in entries)
    if entries and unverified * 100 > 5 * len(entries):
        raise SystemExit(f'Quarter stopped: {year}-{month:02d} unverified {unverified}/{len(entries)} exceeds 5%')


def quarter_metrics(scoped, keys, parsed, unparsed, start, end):
    missing = sum(not (scoped.get(k, {}).get('status') == 'stored'
                       or (scoped.get(k, {}).get('status') in NO_RACING
                           and scoped[k].get('classification_verified') is True)) for k in keys)
    parse_total = parsed + unparsed
    parse_pct = 100 * unparsed / parse_total if parse_total else 0
    missing_pct = 100 * missing / len(keys) if keys else 0
    return (f'Quarter {start} to {end}: parse failures {unparsed}/{parse_total} ({parse_pct:.2f}%, cap 2%); '
               f'missing {missing}/{len(keys)} ({missing_pct:.2f}%, monthly unverified cap 5%)')


def check_quarter(state, start, end, *, expected=None):
    keys = ({k for k in state if start.isoformat() <= k[:10] <= end.isoformat()}
            if expected is None else set(expected))
    scoped = {key: state[key] for key in keys if key in state}
    summary = coverage(scoped)
    failures = summary['failures']
    parsed = summary['reports']
    unparsed = failures.get('parse_no_runner_rows', 0)
    parse_total = parsed + unparsed
    metrics = quarter_metrics(scoped, keys, parsed, unparsed, start, end)
    print(metrics, flush=True)
    calendar_failures = any(
        f'calendar/{year}/{month}' in state for year, month in calendar_months(start, end))
    for year, month in calendar_months(start, end):
        prefix = f'{year}-{month:02d}-'
        try:
            check_month_unverified(year, month, [scoped.get(key, {}) for key in keys if key.startswith(prefix)])
        except SystemExit as exc:
            raise SystemExit(f'{metrics}. {exc}') from None
    reasons = []
    if calendar_failures:
        reasons.append('calendar incomplete')
    if not parsed:
        reasons.append('no parsed reports')
    other = set(failures) - {'parse_no_runner_rows'} - UNVERIFIED
    if other:
        reasons.append('other failure statuses: ' + ', '.join(sorted(other)))
    if unparsed * 100 > 2 * parse_total:
        reasons.append('parse failures exceed 2%')
    if reasons:
        raise SystemExit(f'{metrics}. Gate failed: ' + ', '.join(reasons))


def calendar_months(start, end):
    from operations.acquire_rq_form import months
    return months(start, end)


def quarter_windows():
    from operations.acquire_rq_form import months
    first, last = date(2020, 2, 1), date(2023, 12, 31)
    starts = [date(year, month, 1) for year, month in months(first, last)][::3]
    return list(zip(starts, [start - timedelta(days=1) for start in starts[1:]] + [last]))


def quarter_receipt(start, end):
    return f'state/rq-stewards-quarters/{start}_{end}.json'


def publish_quarter_summary(start, end, summary):
    percentage = summary['incident_percent']
    flagged = f'{percentage:.2f}%' if percentage is not None else 'unavailable'
    text = (f'RQ stewards {start} to {end} — {summary["meetings"]} meetings, '
            f'{summary["reports"]} reports, {summary["statuses"].get("trial", 0)} trials, '
            f'{summary["confirmed_abandoned"]} confirmed abandoned, {summary["unverified"]} unverified, '
            f'{summary["rows"]} runner-comment rows, {flagged} with an incident flag.')
    if output := os.environ.get('GITHUB_OUTPUT'):
        with open(output, 'a', encoding='utf-8') as stream:
            stream.write(f'coverage_line={text}\n')
            windows = quarter_windows()
            following = windows[windows.index((start, end)) + 1:]
            if following:
                next_start, next_end = following[0]
                stream.write(f'next_start={next_start}\nnext_end={next_end}\n')
    print(text)


def main():
    from operations import acquire_rq_form
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', type=date.fromisoformat)
    parser.add_argument('--end', type=date.fromisoformat)
    parser.add_argument('--quarterly', action='store_true')
    parser.add_argument('--verify-sample', action='store_true')
    parser.add_argument('--study7', action='store_true', help='Run the remaining May 2020–Dec 2023 windows in one job')
    parser.add_argument('--limit', type=int, default=90)
    args = parser.parse_args()
    if args.study7:
        if args.start or args.end or args.quarterly or args.verify_sample or not 1 <= args.limit <= 180:
            parser.error('Study 7 uses the fixed May 2020–December 2023 scope and the existing 1–180 chunk cap')
        from research.rq_stewards_study7 import main as study7
        study7(args.limit)
        return
    today = datetime.now(ZoneInfo('Australia/Brisbane')).date()
    end = args.end or today
    start = args.start or end - timedelta(days=3)
    if not (date(2020, 1, 1) <= start <= end <= today and (end - start).days <= 366 and 1 <= args.limit <= 180):
        parser.error('Use a bounded date range starting in 2020 and a limit of 1–180 reports')
    # 30 Dec: research holdout. 2024 to 31 Oct 2026 is sealed; collection resumes only for live dates from 1 Nov 2026.
    if start <= date(2026, 10, 31) and end >= date(2024, 1, 1) and not args.verify_sample:
        parser.error('2024 to 31 Oct 2026 is sealed; use dates to 2023 or from 1 Nov 2026')
    if args.verify_sample and (start != end or start not in {date(2026, 2, 21), date(2026, 7, 25)}):
        parser.error('Sample verification is limited to the two approved dates')
    quarters = quarter_windows() if args.quarterly else []
    if args.quarterly and (start, end) not in quarters:
        parser.error('Select the next consecutive backfill window beginning February 2020')
    token = os.environ['MONTY_PRIVATE_RESULTS_TOKEN']
    state = state_from_archive(token)
    acquire_rq_form.BRANCH = BRANCH
    def save(files):
        acquire_rq_form.commit(files, 'QLD stewards research checkpoint [skip ci]', token)

    http = QueenslandHTTP()
    if args.quarterly:
        existing = state_from_archive(token, quarter_receipt(start, end))
        if existing.get('accepted'):
            publish_quarter_summary(start, end, existing['coverage'])
            return
        index = quarters.index((start, end))
        if index and not state_from_archive(token, quarter_receipt(*quarters[index - 1])).get('accepted'):
            raise SystemExit('Quarter stopped: prior window has no accepted checkpoint')
        if not http.load_robots():
            raise SystemExit('Quarter stopped: robots.txt unavailable')
        baseline = state_from_archive(token, ROBOTS_BASELINE)
        if baseline and baseline['sha256'] != http.robots_sha256:
            raise SystemExit('Quarter stopped: robots.txt changed')
        if not baseline:
            save({ROBOTS_BASELINE: encode({'sha256': http.robots_sha256})})
    summary = collect(start, end, http=http, state=state, limit=args.limit, save=save,
                      quarterly=args.quarterly)
    selected = {key: value for key, value in state.items() if start.isoformat() <= key[:10] <= end.isoformat()}
    print(json.dumps(dict(start=start.isoformat(), end=end.isoformat(), scoped=coverage(selected),
                          cumulative=summary), sort_keys=True))
    if args.verify_sample:
        verify_sample(state, start)
    if args.quarterly:
        check_quarter(state, start, end)
        quarter_summary = coverage(selected)
        save({quarter_receipt(start, end): encode(
            {'accepted': True, 'robots_sha256': http.robots_sha256, 'coverage': quarter_summary})})
        publish_quarter_summary(start, end, quarter_summary)


if __name__ == '__main__':
    main()
