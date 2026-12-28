"""Presentation-only Black Book matches from retained verified fields."""
from collections import defaultdict
from datetime import datetime
import json
import math
import re
from subprocess import SubprocessError

from operations.meeting_names import normal

MASTER = 'black-book/master.json'
START = '2026-12-16'


def key(row, runner=None):
    runner = runner if runner is not None else row
    return (row.get('country', 'AU'), normal(row['meeting']), str(row['race']), str(runner['number']))


def clock(value):
    try:
        result = datetime.fromisoformat(value)
        return result if result.utcoffset() is not None else None
    except (TypeError, ValueError):
        return None


def horse_name(name):
    # Strip the known jurisdiction suffix, then fold punctuation and spacing.
    stem = re.sub(r'\s+(?:\((?:AU|NZ)\)|(?:AU|NZ))$', '', name, flags=re.I)
    return ''.join(normal(stem).replace("'", '').replace('’', '').replace('‘', '').split())


def verified_fields(races, *, version='V6'):
    fields = []
    for race in races:
        if race.get('country') not in ('AU', 'NZ') or not race.get('scheduled_start'):
            continue
        model = (race.get('models') or {}).get(version) or {}
        verified = (race.get('independent_field_verified') is True
                    or race.get('independent_verification') is True)
        runners = []
        if race.get('abandoned') is not True and race.get('cancelled') is not True:
            for row in model.get('ranked_runners', []):
                if row.get('scratched') is not True and row.get('horse') and row.get('number') is not None:
                    odds = row.get('odds')
                    raw_times = row.get('quote_timestamps') or []
                    times = [t for t in map(clock, raw_times) if t]
                    seen = min(times) if times else clock(race.get('price_observed_at'))
                    runners.append(dict(number=row['number'], horse=row['horse'],
                        canonical_horse_id=str(row['canonical_horse_id']) if row.get('canonical_horse_id') else None,
                        identity_verified=verified and row.get('horse_identity_verified') is True,
                        odds=odds if type(odds) in (float, int) and math.isfinite(odds) and odds > 1 and seen else None,
                        probability=row.get('probability'),                 # best exotics / roughie pairing
                        price_observed_at=seen.isoformat() if seen else None))
        fields.append(dict(country=race['country'], meeting=race['meeting'], race=str(race['race']),
                           scheduled_start=race['scheduled_start'], runners=runners,
                           **({'model_version': version} if version != 'V6' else {})))
    return fields


def matches(master, runs, now):
    """Match active horses on each race's latest retained field."""
    if master.get('schema') != 'monty.black-book-master.v1':
        raise ValueError('Unrecognised Black Book register')
    active = [row for row in master['horses'] if row.get('active') is True]
    by_id = {str(row['canonical_horse_id']): row for row in active
             if row.get('identity_status') == 'VERIFIED' and row.get('canonical_horse_id')}
    by_name = {}
    for row in active:
        name, country = row.get('horse') or row.get('name'), row.get('country')
        if name and country in ('AU', 'NZ'):
            by_name.setdefault((horse_name(name), country), []).append(row)
    fields = {}
    for run in sorted(runs, key=lambda r: r.get('captured_at') or ''):
        capture = clock(run.get('captured_at'))
        if capture is None or capture > now:
            continue
        for field in (run.get('pool') or {}).get('black_book_fields', []):
            fields[key(field, {'number': ''})[:3]] = field
    out = {}
    named_races = defaultdict(set)
    for field in fields.values():
        start = clock(field['scheduled_start'])
        if not start:
            continue
        for runner in field['runners']:
            identity = runner.get('canonical_horse_id')
            name = horse_name(runner['horse'])
            named = by_name.get((name, field['country']), [])
            if runner.get('identity_verified') and identity in by_id:
                method = 'verified'
            elif len(named) == 1:
                registered = named[0]
                official_id = registered.get('canonical_horse_id') if registered.get('identity_status') == 'VERIFIED' else None
                if official_id and identity and official_id != identity:
                    continue
                method = 'name match'
            else:
                continue
            named_races[name].add(key(field, runner)[:3])
            if start <= now:
                continue
            row = {k: v for k, v in field.items() if k != 'runners'}
            row.update(runner, black_book_match=method)
            seen = clock(row.get('price_observed_at'))
            if seen is None or seen > now:
                row.update(odds=None, price_observed_at=None)
            out[key(row)] = row
    return [dict(row, black_book_check=len(named_races[horse_name(row['horse'])]) > 1) for row in out.values()]


def attach(sink, day, runs, now, merged, view):
    if day < START:
        return
    from operations.private_delivery import PrivateDeliveryError
    try:
        raw = sink.read(MASTER)
        if raw is None:
            raise ValueError('Master register missing')
        master = json.loads(raw)
        rows = matches(master, runs, now)
    except (PrivateDeliveryError, OSError, SubprocessError, ValueError, TypeError, KeyError):
        merged['black_book_status'] = view['black_book_status'] = 'Register or verification unavailable'
        rows = []
    merged['black_book'] = view['black_book'] = rows


def match_label(row):
    return 'BLACK BOOK · ' + row['black_book_match'] + (' · check' if row.get('black_book_check') else '')


def notification_note(row):
    seen = row.get('price_observed_at')
    quote = ('quote ' + seen + ' · recheck price' if seen and row.get('odds') else 'no verified quote')
    return f'{match_label(row)} · {quote}'   # owner 28 Dec: Black Book horses are bets
