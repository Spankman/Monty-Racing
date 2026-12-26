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
            elif name.split('.')[0] in PARSERS:
                rows += PARSERS[name.split('.')[0]](raw, captured_at)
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


# --- Owner 14 Dec 23:27: three more tipsters found in the 40-feed capture -------------------------------------------
TWO_WORD = {'gold': 'Gold Coast', 'sunshine': 'Sunshine Coast', 'eagle': 'Eagle Farm', 'moonee': 'Moonee Valley',
            'kembla': 'Kembla Grange', 'murray': 'Murray Bridge', 'warwick': 'Warwick Farm', 'port': 'Port Macquarie',
            'wagga': 'Wagga Wagga', 'swan': 'Swan Hill', 'mount': 'Mount Gambier', 'alice': 'Alice Springs',
            'sapphire': 'Sapphire Coast', 'happy': 'Happy Valley'}
ALIASES = {'gardens': 'Rosehill', 'sandwon': 'Sandown', 'randwick-kensington': 'Randwick'}
WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
MONTHS = {m: i for i, m in enumerate('January February March April May June July August September October November '
                                     'December'.split(), 1)}


def venue(name):
    """'Sunshine' or 'Sunshine Coast' -> 'Sunshine Coast'; 'Pakenham' -> 'Pakenham'."""
    words = name.strip().split()
    if not words:
        return ''
    first = words[0].lower()
    name = TWO_WORD.get(first, words[0])
    return ALIASES.get(name.lower(), name)


def items(raw):
    """(title, pubDate iso, full text) for each feed item; full text from content:encoded, else description."""
    root = ET.fromstring(raw)
    ns = {'content': 'http://purl.org/rss/1.0/modules/content/'}
    for item in root.iter('item'):
        body = item.find('content:encoded', ns)
        raw_body = body.text if body is not None and body.text else item.findtext('description')
        clean = re.sub(r'<(style|script)\b.*?</\1>', ' ', raw_body or '', flags=re.S)
        try:
            published = parsedate_to_datetime(item.findtext('pubDate')).isoformat()
        except (TypeError, ValueError):
            continue
        yield text(item.findtext('title')), published, text(clean)


def day_for_weekday(published, weekday):
    """The first date on or after the publication date that falls on `weekday`."""
    from datetime import timedelta
    start = datetime.fromisoformat(published).date()
    for ahead in range(7):
        day = start + timedelta(days=ahead)
        if WEEKDAYS[day.weekday()] == weekday:
            return day.isoformat()
    return None


GYTO = re.compile(r"\b(?P<number>\d{1,2}) (?P<horse>[A-Z][A-Za-z'’\- ]{1,30}?) Race (?P<race>\d{1,2}) \d{1,2}:\d{2} "
                  r"(?P<meeting>[A-Z][A-Za-z]+(?: [A-Z][a-z]+)?) \d+/\d+")


def getyourtipsout(raw, captured_at):
    rows = []
    for title, published, body in items(raw):
        found = re.match(r"(\w+)[’']s Australian Horse Racing Tips", title)
        if not found or found.group(1) not in WEEKDAYS:
            continue
        day = day_for_weekday(published, found.group(1))
        for pick in GYTO.finditer(body):
            rows.append(dict(date=day, meeting=venue(pick['meeting']), race=int(pick['race']), number=int(pick['number']),
                             horse=pick['horse'].strip(), source='getyourtipsout', published_at=published,
                             captured_at=captured_at))
    return rows


WINFORM = re.compile(r"\b(?P<d>\d{1,2})/(?P<m>\d{1,2})/(?P<y>\d{4}) \d{1,2}:\d{2}:? (?P<meeting>[A-Z][A-Za-z]+(?: [A-Z][a-z]+)?) "
                     r"(?P<race>\d{1,2}) (?P<number>\d{1,2}) (?P<horse>[A-Z][A-Za-z'’\- ]{1,30}?) [A-Z][A-Za-z0-9]{1,4}\b")


def winform(raw, captured_at):
    rows = []
    for _, published, body in items(raw):
        for pick in WINFORM.finditer(body):
            rows.append(dict(date=f"{pick['y']}-{int(pick['m']):02d}-{int(pick['d']):02d}", meeting=venue(pick['meeting']),
                             race=int(pick['race']), number=int(pick['number']), horse=pick['horse'].strip(),
                             source='winform', published_at=published, captured_at=captured_at))
    return rows


BETDELUXE = re.compile(r"\b(?P<meeting>[A-Z][a-z]+(?: [A-Z][a-z]+)?) Race (?P<race>\d{1,2}) #(?P<number>\d{1,2}) "
                       r"(?P<horse>[A-Z][A-Za-z'’\-]+(?: [A-Z][A-Za-z'’\-]+){0,3})")


def betdeluxe(raw, captured_at):
    rows = []
    for title, published, body in items(raw):
        found = re.match(r'(\w+) Best Tips & Previews, (\w+) (\d{1,2})', title)
        if not found or found.group(2) not in MONTHS:
            continue
        year = datetime.fromisoformat(published).year
        day = f'{year}-{MONTHS[found.group(2)]:02d}-{int(found.group(3)):02d}'
        for pick in BETDELUXE.finditer(body):
            words = pick['meeting'].split()
            meeting = venue(pick['meeting'] if words[0].lower() in TWO_WORD else words[-1])
            horse = pick['horse'].split()
            if len(horse) % 2 == 0 and horse[:len(horse) // 2] == horse[len(horse) // 2:]:
                horse = horse[:len(horse) // 2]                              # 'Ladies Pro Ladies Pro'
            rows.append(dict(date=day, meeting=meeting, race=int(pick['race']), number=int(pick['number']),
                             horse=' '.join(horse), source='betdeluxe', published_at=published, captured_at=captured_at))
    return rows


def sen_tips(raw, captured_at):
    """Owner 23 Dec: SEN Expert Racing Tips page. The data sits in the Next.js payload as
    {"track": {"trackName", "date", "type", "races": [{"raceRound": "Race 2", "startTime", "runnerName": "3. Horse",
    "tipster", "win"}]}}. Each tipster counts as its own source. The page shows no publish time, so a tip is
    dated when we captured it (known no earlier than that)."""
    page = raw.decode('utf-8', 'replace')
    blob = ''.join(json.loads('"' + c + '"') for c in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', page, re.S))
    decoder, rows = json.JSONDecoder(), []
    for found in re.finditer(r'"track"\s*:\s*(?=\{)', blob):
        try:
            track, _ = decoder.raw_decode(blob, found.end())
        except ValueError:
            continue
        if not isinstance(track, dict) or str(track.get('type', '')).lower() != 'horse':
            continue
        for race in track.get('races') or []:
            number = re.match(r'\s*(\d{1,2})\.\s*(.+)', str(race.get('runnerName') or ''))
            round_ = re.search(r'(\d{1,2})', str(race.get('raceRound') or ''))
            tipster = str(race.get('tipster') or '').strip()
            if not (number and round_ and tipster and track.get('trackName') and track.get('date')):
                continue
            rows.append(dict(date=str(track['date'])[:10], meeting=venue(str(track['trackName'])), race=int(round_.group(1)),
                             number=int(number.group(1)), horse=number.group(2).strip(),
                             source='sen:' + re.sub(r'[^a-z]+', '-', tipster.lower()).strip('-'),
                             published_at=captured_at, captured_at=captured_at,
                             price=race.get('win') if isinstance(race.get('win'), (int, float)) else None))
    return rows


PARSERS = {'getyourtipsout': getyourtipsout, 'winform': winform, 'betdeluxe-tips': betdeluxe, 'sen-tips': sen_tips}


# --- Owner 14 Dec 23:44: Racing NSW (official tipsters) and Before You Bet feeds answered ------------------------------
def brisbane_day_for_weekday(published, weekday):
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    start = datetime.fromisoformat(published).astimezone(ZoneInfo('Australia/Brisbane')).date()
    for ahead in range(7):
        day = start + timedelta(days=ahead)
        if WEEKDAYS[day.weekday()] == weekday:
            return day.isoformat()
    return None


NSW_TITLE = (re.compile(r"^(?P<tipster>[A-Z][A-Za-z'’ ]+?)['’]s? (?:Selections|Tips)(?: & Preview)? For (?P<meeting>.+?)"
                        r"(?: Races| Race Day| Cup Day| Cup)? \((?P<weekday>\w+day)\)"),
             re.compile(r"^(?P<meeting>.+?) Winners - Tips For (?P<weekday>\w+day)"))
NSW_RACE = re.compile(r"Race (?P<race>\d{1,2}) - \d{1,2}:\d{2}\s*[AP]M\b(?P<section>.*?)(?=Race \d{1,2} - \d{1,2}:\d{2}\s*[AP]M\b|BEST BETS|$)")
NSW_PICK = re.compile(r"\b(?P<number>\d{1,2})\. (?P<horse>[A-Z][A-Za-z'’\- ]{1,30}?) \(")


def racingnsw(raw, captured_at):
    rows = []
    for title, published, body in items(raw):
        found = next((m for m in (p.match(title) for p in NSW_TITLE) if m), None)
        if not found or found['weekday'] not in WEEKDAYS:
            continue
        tipster = (found.groupdict().get('tipster') or re.sub(r'^By ', '', (re.search(r'By ([A-Z][a-z]+ [A-Z][a-z]+)', body)
                                                                          or re.search('(x)', 'x')).group(1))).strip()
        source = 'racingnsw:' + re.sub(r'[^a-z]+', '-', tipster.lower()).strip('-')
        day = brisbane_day_for_weekday(published, found['weekday'])
        meeting = venue(re.sub(r'\b(Races?|Cup|Day)\b', '', found['meeting']).strip())
        for race in NSW_RACE.finditer(body):
            pick = NSW_PICK.search(race['section'])
            if pick:
                rows.append(dict(date=day, meeting=meeting, race=int(race['race']), number=int(pick['number']),
                                 horse=pick['horse'].strip().title(), source=source, published_at=published,
                                 captured_at=captured_at))
    return rows


BYB_TITLE = re.compile(r"(?P<month>January|February|March|April|May|June|July|August|September|October|November|December) "
                       r"(?P<d>\d{1,2})(?:st|nd|rd|th)? (?P<y>\d{4})")
BYB_PICK = re.compile(r"\b(?P<meeting>[A-Z][A-Za-z]+(?:[ -][A-Z][a-z]+)?) R(?P<race>\d{1,2}) \((?P<number>\d{1,2})\) "
                      r"(?P<horse>[A-Z][A-Za-z'’\- ]{1,30}?) [–-] (?:Win|Each|E/W|Place)")


def beforeyoubet(raw, captured_at):
    rows = []
    for title, published, body in items(raw):
        found = BYB_TITLE.search(title)
        if not found:
            continue
        day = f"{found['y']}-{MONTHS[found['month']]:02d}-{int(found['d']):02d}"
        for pick in BYB_PICK.finditer(body):
            words = [w for w in pick['meeting'].split('-')[0].split() if w not in ('Odds', 'Bet', 'Race', 'Best')]
            meeting = ' '.join(words)
            if not meeting:
                continue
            rows.append(dict(date=day, meeting=venue(meeting), race=int(pick['race']), number=int(pick['number']),
                             horse=pick['horse'].strip(), source='beforeyoubet', published_at=published,
                             captured_at=captured_at))
    return rows


PARSERS.update({'racingnsw-rss': racingnsw, 'beforeyoubet-term': beforeyoubet, 'beforeyoubet-rss': beforeyoubet})


ARTICLE_FEEDS = {
    '7news': '7news', 'beforeyoubet': 'beforeyoubet', 'beforeyoubet-term': 'beforeyoubet',
    'beforeyoubet-rss': 'beforeyoubet', 'races-com-au': 'races-com-au',
    'justracing': 'justracing', 'justracing-tips': 'justracing',
    'horseracing-com-au': 'horseracing-com-au', 'tabtouch-races': 'tabtouch',
    'tabtouch-blog': 'tabtouch', 'palmerbet-blog': 'palmerbet', 'eliteracing': 'eliteracing',
}
ARTICLE_CARD = re.compile(r"^(?P<meeting>[A-Za-z][A-Za-z .’'-]+?) (?:Horse )?Racing Tips\b", re.I)
ARTICLE_RACE = re.compile(r"(?:^|\n)\s*Race\s+(\d{1,2})\b[^\n]*", re.I)
ARTICLE_PICK = re.compile(r"^(?:Best Bet|Top Pick|Selection|Suggested Bet)\s*[:–-]\s*"
                          r"(?:[#(]?(\d{1,2})[).:]?\s+)?"
                          r"([A-Z][A-Za-z0-9’' .-]{1,50}?)(?:\s+(?:WIN|EACH[ -]?WAY|E/W))?$", re.I)
TIPPING = re.compile(r'\b(?:tips|preview|selections|best bets)\b', re.I)
NON_THOROUGHBRED = re.compile(r'\b(?:harness|greyhounds?|trots|result[s]?)\b', re.I)


def article_candidates(files, captured_at, observed=None):
    """Extract explicitly labelled picks. They need a verified race field before use."""
    rows = []
    for name, blob in files.items():
        source = ARTICLE_FEEDS.get(name.split('.')[0])
        if not source:
            continue
        try:
            rows.extend(parse_article_feed(gzip.decompress(blob), source, (observed or {}).get(name.split('.')[0], captured_at)))
        except (ET.ParseError, OSError, ValueError, TypeError):
            continue
    return rows


def parse_article_feed(raw, source, captured_at):
    rows = []
    for item in ET.fromstring(raw).iter('item'):
        title = text(item.findtext('title'))
        if not TIPPING.search(title) or NON_THOROUGHBRED.search(title):
            continue
        try:
            published = parsedate_to_datetime(item.findtext('pubDate')).isoformat()
            if datetime.fromisoformat(published).utcoffset() is None:
                continue
        except (ValueError, TypeError):
            continue
        full = item.findtext('{http://purl.org/rss/1.0/modules/content/}encoded') or item.findtext('description') or ''
        lines = '\n'.join(text(line) for line in re.split(r'</(?:p|h[1-6]|li|tr)>|<br\s*/?>', full, flags=re.I))
        date_match = re.search(r'\b(\d{1,2})/(\d{1,2})/(\d{4})\b', title)
        month = BYB_TITLE.search(title)
        day = (f'{date_match[3]}-{int(date_match[2]):02d}-{int(date_match[1]):02d}' if date_match else
               f"{month['y']}-{MONTHS[month['month']]:02d}-{int(month['d']):02d}" if month else None)
        card = ARTICLE_CARD.match(title)
        meeting = card['meeting'] if card else None
        if source == 'justracing' and date_match and ('–' in title or ' - ' in title):
            meeting = re.split(r'\s*[–—]\s*| - ', title)[-1]
        if source == 'tabtouch':
            preview = re.search(r'\b(' + '|'.join(WEEKDAYS) + r')\s+([A-Za-z ]+?)\s+Preview\b', title)
            if preview:
                day = brisbane_day_for_weekday(published, preview[1])
                meeting = preview[2]
        if not day:
            continue
        if source == 'beforeyoubet':
            for pick in BYB_PICK.finditer(text(full)):
                rows.append(dict(date=day, meeting=pick['meeting'], race=int(pick['race']),
                                 number=int(pick['number']), horse=pick['horse'].strip(), source=source,
                                 published_at=published, captured_at=captured_at))
        if not meeting:
            continue
        sections = list(ARTICLE_RACE.finditer(lines))
        for idx, section in enumerate(sections):
            end = sections[idx + 1].start() if idx + 1 < len(sections) else len(lines)
            matches = list(filter(None, (ARTICLE_PICK.fullmatch(line.strip())
                                         for line in lines[section.end():end].splitlines())))
            # A single distinct explicit recommendation. Preview mentions and ranked lists are insufficient.
            distinct = {(m[1], m[2].strip()) for m in matches}
            if len(distinct) == 1:
                number, horse = distinct.pop()
                rows.append(dict(date=day, meeting=meeting, race=int(section[1]),
                                 number=int(number) if number else None, horse=horse, source=source,
                                 published_at=published, captured_at=captured_at))
    return rows


def bind_article_rows(candidates, forecast):
    """Verify date, exact meeting/race and one active horse before assigning a saddlecloth."""
    from operations.meeting_names import normal
    import unicodedata

    def horse_key(name):
        return ' '.join(unicodedata.normalize('NFKC', str(name)).replace('’', "'").casefold().split())

    races = defaultdict(list)
    for race in forecast.get('races') or []:
        races[(normal(race.get('meeting') or ''), str(race.get('race')))].append(race)
    accepted = []
    for row in candidates:
        if row.get('date') != forecast.get('date'):
            continue
        matches = races[(normal(row['meeting']), str(row['race']))]
        if len(matches) != 1:
            continue
        race = matches[0]
        try:
            # Publication alone is insufficient if we first captured this article after the decision.
            limit = min(datetime.fromisoformat(race['scheduled_start']),
                        datetime.fromisoformat(forecast['captured_at']))
            if max(datetime.fromisoformat(row['published_at']),
                   datetime.fromisoformat(row['captured_at'])) >= limit:
                continue
        except (KeyError, TypeError, ValueError):
            continue
        models = race.get('models') or {}
        runners = (models.get('V6') or models.get('V7') or {}).get('ranked_runners') or []
        same = [runner for runner in runners if runner.get('scratched') is not True and runner.get('horse')
                and horse_key(runner['horse']) == horse_key(row['horse'])]
        if len(same) != 1:
            continue
        try:
            number = int(same[0]['number'])
        except (KeyError, TypeError, ValueError):
            continue
        if row['number'] not in (None, number) or sum(str(r.get('number')) == str(number) for r in runners) != 1:
            continue
        accepted.append(dict(row, number=number, meeting=race['meeting']))
    return dedupe(accepted)
