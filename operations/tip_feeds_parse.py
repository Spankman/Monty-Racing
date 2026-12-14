"""Turn captured tip feeds into one row per tip, then count tips per horse (owner 14 Dec: simple count, no tipster
ranking). Sources: Just Horse Racing RSS (one human tip per race, posted the evening before) and Betfair's hub
ratings (the top-rated runner of each race is that model's tip). Only text inside the feed documents is used.

Row: date, meeting, race, number, horse, source, published_at, captured_at.
A tip only counts for a race if published_at is before that race's start (checked where the start is known).
"""
import gzip
import html
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime
from email.utils import parsedate_to_datetime

WORDS = {w: i for i, w in enumerate('One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen '
                                    'Fourteen Fifteen Sixteen'.split(), 1)}
TITLE = re.compile(r'^(?P<meeting>.+?) Horse Racing Tips and Best Bets\s*[–-]\s*(?:(?P<venue>[A-Za-z .\'-]+?) races\s+)?'
                   r'[A-Za-z]+day (?P<d>\d{1,2})/(?P<m>\d{1,2})/(?P<y>\d{4})')
PICK = re.compile(r'Race (?P<race>' + '|'.join(WORDS) + r'|\d{1,2}):\s*(?P<number>\d{1,2})\s+(?P<horse>.+?)'
                  r'(?=\s+Race (?:' + '|'.join(WORDS) + r'|\d{1,2}):|\s+BEST BET|\s+NEXT BEST|\s+VALUE|\.\.\.|$)')
CARDS = re.compile(r'\b(Cup day|Stakes day|Guineas day|Raceday|day)$', re.I)


def text(raw):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', raw or ''))).strip()


def meeting_name(match):
    """'Nowra Cup day ... – Nowra races Sunday' -> Nowra; 'Terang ...' -> Terang."""
    return (match.group('venue') or CARDS.sub('', match.group('meeting'))).strip()


def jhr(raw, captured_at):
    rows = []
    root = ET.fromstring(raw)
    for item in root.iter('item'):
        title = text(item.findtext('title'))
        found = TITLE.match(title)
        if not found or 'Hong Kong' in title:
            continue
        day = f"{found['y']}-{int(found['m']):02d}-{int(found['d']):02d}"
        published = parsedate_to_datetime(item.findtext('pubDate')).isoformat()
        body = text(item.findtext('description'))
        body = body.split(' Read More')[0]
        for pick in PICK.finditer(body):
            race = WORDS.get(pick['race']) or int(pick['race'])
            rows.append(dict(date=day, meeting=meeting_name(found), race=race, number=int(pick['number']),
                             horse=pick['horse'].strip(), source='justhorseracing', published_at=published,
                             captured_at=captured_at))
    return rows


def betfair(raw, day, captured_at):
    rows = []
    for meeting in json.loads(raw).get('meetings') or []:
        for race in meeting.get('races') or []:
            rated = [r for r in race.get('runners') or [] if isinstance(r.get('ratedPrice'), (int, float))]
            if not rated:
                continue
            top = min(r['ratedPrice'] for r in rated)
            for runner in rated:
                if runner['ratedPrice'] != top:
                    continue
                number, _, horse = runner['name'].partition('. ')
                if not number.isdigit():
                    continue
                rows.append(dict(date=day, meeting=meeting['name'].title(), race=int(race['number']),
                                 number=int(number), horse=horse, source='betfair-hub', published_at=captured_at,
                                 captured_at=captured_at, rated_price=top))
    return rows


def parse_capture(files, captured_at):
    """files: {name: gz bytes} from one feeds/<date>/<stamp>/ capture."""
    rows = []
    for name, blob in files.items():
        try:   # one malformed source never loses the others
            raw = gzip.decompress(blob)
            if name.startswith('justhorseracing'):
                rows += jhr(raw, captured_at)
            elif name.startswith('betfair-hub-'):
                rows += betfair(raw, name[len('betfair-hub-'):].split('.')[0], captured_at)
        except (ValueError, ET.ParseError, OSError, KeyError, TypeError):
            continue
    return rows


def dedupe(rows):
    """Same source, race and horse once: keep the earliest publication (both JHR feeds carry the same posts)."""
    best = {}
    for row in sorted(rows, key=lambda r: r['published_at']):
        best.setdefault((row['source'], row['date'], row['meeting'].lower(), row['race'], row['number']), row)
    return list(best.values())


def counts(rows, starts=None):
    """{(date, meeting, race): {number: tip count}}; starts {(date, meeting.lower(), race): iso start} drops late tips."""
    out = defaultdict(lambda: defaultdict(int))
    for row in dedupe(rows):
        start = (starts or {}).get((row['date'], row['meeting'].lower(), row['race']))
        if start and datetime.fromisoformat(row['published_at']) >= datetime.fromisoformat(start):
            continue
        out[(row['date'], row['meeting'], row['race'])][row['number']] += 1
    return out


def blend_rows(rows, starts):
    """Rows for monty_v7_shadow_blend.py: meeting,race,number,expert_score,source,captured_at,race_off_at.
    Only races with a known start; tips published after it are dropped."""
    out = []
    for row in dedupe(rows):
        start = starts.get((row['date'], row['meeting'].lower(), row['race']))
        if not start or datetime.fromisoformat(row['published_at']) >= datetime.fromisoformat(start):
            continue
        out.append(dict(meeting=row['meeting'], race=str(row['race']), number=str(row['number']), expert_score=1.0,
                        source=row['source'], captured_at=row['published_at'], race_off_at=start))
    return out
