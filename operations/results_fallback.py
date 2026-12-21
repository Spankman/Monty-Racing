"""Extra results sources for races PuntersEdge does not return (owner 13 Dec 2026 21:31, 21:40).

Order: PuntersEdge, then Krok whole-day results, then FormFav Pro per-race results for anything still missing.

PuntersEdge's results feed covers only part of each day (often 30-70 AU races on a Sunday), so settled races were
showing as pending. Krok's whole-day results (/api/v1/racing/results/<date>, already used by the Krok history job)
fill the gaps. Krok rows are only added for races PuntersEdge did not return; PuntersEdge stays the first source.

Krok's response layout is not documented to us, so the reader accepts the usual shapes (meetings -> races -> runners,
or flat races) and common field names, and logs the response's *shape* (keys only, never values). Nothing is invented:
a race is added only when it has a venue, a race number and at least the winner's saddlecloth.
"""
import json
import os
import sys

RACE_NO = ('race_number', 'raceNumber', 'race_no', 'raceNo', 'number_of_race', 'race')
VENUE = ('venue', 'venue_name', 'track', 'track_name', 'meeting_name', 'meeting', 'course', 'name')
RUNNERS = ('placings', 'results', 'runners', 'finishers', 'positions', 'finishing_order')
POSITION = ('position', 'finish_position', 'finishPosition', 'finish', 'place', 'result_position', 'pos')
NUMBER = ('number', 'tab_number', 'tabNumber', 'tab_no', 'saddlecloth', 'saddle_cloth', 'runner_number',
          'cloth_number', 'horse_number')
PRICE = ('win_price', 'sp', 'starting_price', 'startingPrice', 'win_dividend', 'odds')
COUNTRY = ('country', 'country_code', 'countryCode')


def _first(row, names):
    for name in names:
        value = row.get(name)
        if value not in (None, '', []):
            return value
    return None


def _int(value):
    try:
        return int(str(value).strip().rstrip('stndrh'))
    except (TypeError, ValueError):
        return None


def shape(node, depth=0):
    """Keys-only outline of a JSON payload, for the workflow log (no values, so nothing licensed is printed)."""
    if depth > 4:
        return '…'
    if isinstance(node, dict):
        return {k: shape(v, depth + 1) for k, v in list(node.items())[:25]}
    if isinstance(node, list):
        return [shape(node[0], depth + 1)] if node else []
    return type(node).__name__


def _race(row, venue, country):
    number = _int(_first(row, RACE_NO) if not isinstance(_first(row, RACE_NO), dict) else None)
    runners = next((row[k] for k in RUNNERS if isinstance(row.get(k), list) and row[k]), None)
    if not venue or number is None or not runners:
        return None
    placings, scratched, non_finishers, unresolved = [], [], [], []
    for runner in runners:
        if not isinstance(runner, dict):
            continue
        position, saddle = _int(_first(runner, POSITION)), _int(_first(runner, NUMBER))
        if saddle and not position:
            # Astra audit #10: keep scratchings and non-finishers; anything unclear stays unsettled, never a loss.
            status = str(_first(runner, RUNNER_STATUS) or '').strip().casefold()
            if any(runner.get(k) is True for k in SCRATCH_FLAGS) or status in SCRATCHED:
                scratched.append(saddle)
            elif status in DID_NOT_FINISH:
                non_finishers.append(saddle)
            else:
                unresolved.append(saddle)
        if position and saddle:
            entry = dict(number=saddle, position=position)
            price = _first(runner, PRICE)
            try:
                if price is not None and float(price) > 1:
                    entry['win_price'] = float(price)
            except (TypeError, ValueError):
                pass
            placings.append(entry)
    if not any(p['position'] == 1 for p in placings):
        return None                                   # no winner: not a usable result
    return dict(country=country or 'AU', venue=str(venue), race_number=number, status='final',
                placings=placings, scratched=scratched, non_finishers=non_finishers, unresolved=unresolved,
                dividends={}, source='krok')


SCRATCH_FLAGS = ('scratched', 'isScratched', 'is_scratched', 'scratching', 'lateScratching')
RUNNER_STATUS = ('status', 'runnerStatus', 'runner_status', 'finishStatus', 'finish_status', 'result')
SCRATCHED = {'scratched', 'scr', 's', 'late scratching', 'late scratched', 'ls', 'withdrawn', 'wd'}
DID_NOT_FINISH = {'fell', 'fl', 'dnf', 'did not finish', 'lost rider', 'lr', 'pulled up', 'pu', 'ftf', 'failed to finish',
                  'broke down', 'bd', 'brought down', 'disqualified', 'dq'}


def parse(payload):
    """Races found anywhere in the payload, inheriting venue/country from an enclosing meeting."""
    found = []

    def walk(node, venue=None, country=None):
        if isinstance(node, list):
            for item in node:
                walk(item, venue, country)
            return
        if not isinstance(node, dict):
            return
        here_venue = _first(node, VENUE)
        here_venue = here_venue if isinstance(here_venue, str) else venue
        here_country = _first(node, COUNTRY) or country
        race = _race(node, here_venue, here_country)
        if race:
            found.append(race)
            return
        for value in node.values():
            if isinstance(value, (list, dict)):
                walk(value, here_venue, here_country)

    walk(payload)
    return [r for r in found if str(r['country']).upper() in ('AU', 'AUS', 'AUSTRALIA')]


def krok_results(day, get=None, key=None):
    """Krok whole-day results for AU races, or [] if Krok is unavailable. Never raises into the scorecard."""
    key = key or os.environ.get('KROK_API_KEY')
    if not key and get is None:
        return []
    try:
        if get is None:
            from krok_client import get as krok_get
            get = lambda path, params: krok_get(path, params, key)
        payload = get(f'/api/v1/racing/results/{day}', {})
        print(json.dumps(dict(stage='krok_results_shape', shape=shape(payload)))[:4000], file=sys.stderr)
        races = parse(payload)
        print(json.dumps(dict(stage='krok_results', races=len(races))), file=sys.stderr)
        return races
    except Exception as exc:   # provider down, plan gate, rate limit: keep PuntersEdge-only results
        print(json.dumps(dict(stage='krok_results', error=type(exc).__name__, detail=str(exc)[:80])), file=sys.stderr)
        return []


def slug(venue):
    return '-'.join(''.join(c if c.isalnum() else ' ' for c in str(venue).lower()).split())


def formfav_results(day, have, key, client=None, limit=150, wanted=()):
    """FormFav Pro per-race results (owner 13 Dec 21:40; plan runs to 24 Dec) for AU gallops races not in `have`
    (race keys already settled by another source). About one request per missing race, well inside the Pro quota.
    Only races marked final and not abandoned, with a winner, are used. Never raises into the scorecard."""
    races = []
    try:
        if client is None:
            if not os.environ.get('FORMFAV_API_KEY'):
                return []
            from formfav_client import Client
            client = Client()
        query = dict(date=str(day), race_code='gallops', timezone='Australia/Brisbane')
        meetings = client.get('/form/meetings', query)
        calls = 0
        for meeting in meetings.get('meetings', []):
            if str(meeting.get('country', '')).lower() != 'au':
                continue
            venue = _first(meeting, ('name', 'track', 'venue', 'track_name')) or str(meeting.get('slug', '')).replace('-', ' ').title()
            for race in meeting.get('races', []):
                number = _int(race.get('raceNumber') or race.get('race_number'))
                if number is None or key(venue, number) in have or calls >= limit:
                    continue
                calls += 1
                result = client.get('/results', dict(query, track=meeting['slug'], race=number, country='au'))
                if result.get('resultStatus') != 'final' or result.get('abandoned'):
                    continue
                parsed = _race(dict(result, race_number=number), venue, 'AU')
                if parsed:
                    races.append(dict(parsed, source='formfav'))
        # Owner 13 Dec 21:45: on the night itself FormFav's meeting list has dropped finished races, so ask
        # directly for each published pick's race that no source has settled yet (slug from the venue name).
        for venue, number in wanted:
            number = _int(number)
            if number is None or key(venue, number) in have or calls >= limit:
                continue
            if any(key(r['venue'], r['race_number']) == key(venue, number) for r in races):
                continue
            calls += 1
            try:
                result = client.get('/results', dict(query, track=slug(venue), race=number, country='au'))
            except Exception as exc:
                print(json.dumps(dict(stage='formfav_direct', race=f'{venue} R{number}', error=type(exc).__name__)),
                      file=sys.stderr)
                continue
            if result.get('resultStatus') != 'final' or result.get('abandoned'):
                print(json.dumps(dict(stage='formfav_direct', race=f'{venue} R{number}',
                                      status=result.get('resultStatus'), keys=sorted(result)[:20])), file=sys.stderr)
                continue
            parsed = _race(dict(result, race_number=number), venue, 'AU')
            if parsed:
                races.append(dict(parsed, source='formfav'))
            else:
                print(json.dumps(dict(stage='formfav_direct', race=f'{venue} R{number}', unread=shape(result))),
                      file=sys.stderr)
        print(json.dumps(dict(stage='formfav_results', calls=calls, races=len(races))), file=sys.stderr)
    except Exception as exc:
        print(json.dumps(dict(stage='formfav_results', error=type(exc).__name__, detail=str(exc)[:80])), file=sys.stderr)
    return races


def settled_keys(results, key):
    """Race keys that already have a usable result. A race PuntersEdge returns as interim/unfinished does NOT count
    (13 Dec: Bendigo R6, Nowra R8, Moe R1, Geraldton R8 came back non-final, so every fallback skipped them)."""
    return {key(r.get('venue_canonical') or r['venue'], r['race_number']) for r in results
            if r.get('status') in ('final', 'abandoned')}


def fill_missing(results, extra, key):
    """Existing results plus fallback races for keys with no final result; a non-final row for that race is replaced."""
    have = settled_keys(results, key)
    added = [r for r in extra if key(r['venue'], r['race_number']) not in have]
    replaced = {key(r['venue'], r['race_number']) for r in added}
    kept = [r for r in results if key(r.get('venue_canonical') or r['venue'], r['race_number']) not in replaced]
    return kept + added, len(added)
