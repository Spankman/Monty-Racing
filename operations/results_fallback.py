"""Second results source for races PuntersEdge does not return (owner 13 Dec 2026 21:31).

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
    placings = []
    for runner in runners:
        if not isinstance(runner, dict):
            continue
        position, saddle = _int(_first(runner, POSITION)), _int(_first(runner, NUMBER))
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
                placings=placings, non_finishers=[], dividends={}, source='krok')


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


def fill_missing(results, extra, key):
    """PuntersEdge results plus Krok races PuntersEdge did not return (same race key)."""
    have = {key(r['venue'], r['race_number']) for r in results}
    added = [r for r in extra if key(r['venue'], r['race_number']) not in have]
    return results + added, len(added)
