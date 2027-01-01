"""Jockey silks beside each pick (owner 1 Jan 2027: "a small graphic, not writing, beside each horse that we select").

Krok sends every runner's registered colours in words. One small private file a day, silks/<day>.json, keeps them
(with Krok's tote win price, for the shootout's equal-favourite rule). Each jacket is drawn here from the words.
Never blocks a slip: no Krok, no match or words we cannot draw = no jacket, and the slip looks as it did before.
"""
import json
import math
import os
import re
import sys
import urllib.request

URL = 'https://krokodds.com.au/api/v1/racing/meetings?date={day}&lite=1'
MAX_BYTES = 120_000_000        # the whole day is about 35 MB; only a few KB of it is kept
CARD = {}                      # (meeting, race) -> {number: [horse, colours]} for the slips drawn in this process


def _name(value):
    return re.sub(r'[^a-z0-9]', '', re.sub(r'\(.*?\)', '', str(value or '')).lower())


def _race_no(race):
    for key in ('race_number', 'raceNumber', 'number', 'race_no'):
        found = re.search(r'\d+', str(race.get(key) or ''))
        if found:
            return str(int(found[0]))
    return None


def compact(payload):
    """{"meeting|race": {number: [horse, colours, tote win]}} for gallops meetings only."""
    from operations.meeting_names import normal
    out = {}
    for meeting in payload.get('data') or []:
        kind = str(meeting.get('type') or meeting.get('race_type') or 'T').upper()
        venue = meeting.get('venue') or meeting.get('name')
        if not kind.startswith('T') or not venue:
            continue
        for race in meeting.get('races') or []:
            number = _race_no(race)
            runners = {str(r['number']): [str(r.get('name') or ''), str(r.get('silk_colours') or ''), r.get('tote_win')]
                       for r in race.get('runners') or [] if r.get('number') is not None and not r.get('is_scratched')}
            if number and runners:
                out[f'{normal(venue)}|{number}'] = runners
    return out


def fetch(day, key=None):
    key = key or os.environ.get('KROK_API_KEY')
    if not key:
        return {}
    request = urllib.request.Request(URL.format(day=day), headers={'X-API-Key': key, 'Accept': 'application/json'})
    with urllib.request.urlopen(request, timeout=60) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('silks response too large')
    return compact(json.loads(raw))


def prepare(day, sink, needed=(), fetcher=fetch):
    """Load the day's colours for this process. Krok is asked only when a needed race is missing. Never raises."""
    try:
        path = f'silks/{day}.json'
        races = json.loads(sink.read(path) or b'{}').get('races') or {}
        if not races or any(_find(races, m, r) is None for m, r in needed):
            fresh = fetcher(day)
            if fresh:
                races = {**races, **fresh}
                from datetime import datetime, timezone
                doc = dict(schema='monty.silks.v1', date=day, source='Krok', captured_at=datetime.now(timezone.utc).isoformat(), races=races)
                sink.commit({path: (json.dumps(doc, sort_keys=True, separators=(',', ':')) + '\n').encode()},
                            message=f'Jockey colours {day} [skip ci]')
        CARD.clear()
        CARD.update(races)
    except Exception as exc:
        print(json.dumps(dict(stage='silks', error=type(exc).__name__)), file=sys.stderr)
    return len(CARD)


def _find(races, meeting, race):
    from operations.meeting_names import matching, normal
    race = str(race).lstrip('Rr')
    here = [k.rsplit('|', 1)[0] for k in races if k.rsplit('|', 1)[1] == race]
    hits = matching(normal(meeting), here)
    return races[f'{hits[0]}|{race}'] if len(hits) == 1 else None
