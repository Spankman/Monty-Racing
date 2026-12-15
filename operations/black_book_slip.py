"""Presentation-only Black Book matches from retained verified fields."""
from datetime import datetime
import json
import math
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


def verified_fields(races):
    fields = []
    for race in races:
        if race.get('country') not in ('AU', 'NZ') or not race.get('scheduled_start'):
            continue
        model = (race.get('models') or {}).get('V6') or {}
        verified = (race.get('independent_field_verified') is True
                    or race.get('independent_verification') is True)
        runners = []
        if verified and race.get('abandoned') is not True and race.get('cancelled') is not True:
            for row in model.get('ranked_runners', []):
                if (row.get('horse_identity_verified') is True and row.get('canonical_horse_id')
                        and row.get('scratched') is not True and row.get('horse') and row.get('number') is not None):
                    odds = row.get('odds')
                    raw_times = row.get('quote_timestamps') or []
                    times = [t for t in map(clock, raw_times) if t]
                    seen = min(times) if times else clock(race.get('price_observed_at'))
                    runners.append(dict(number=row['number'], horse=row['horse'],
                        canonical_horse_id=str(row['canonical_horse_id']),
                        odds=odds if type(odds) in (float, int) and math.isfinite(odds) and odds > 1 and seen else None,
                        price_observed_at=seen.isoformat() if seen else None))
        fields.append(dict(country=race['country'], meeting=race['meeting'], race=str(race['race']),
                           scheduled_start=race['scheduled_start'], runners=runners))
    return fields


def matches(master, runs, now):
    """Only canonical active matches on each race's latest retained field."""
    if master.get('schema') != 'monty.black-book-master.v1':
        raise ValueError('Unrecognised Black Book register')
    active = {str(row['canonical_horse_id']) for row in master['horses']
              if row.get('active') is True and row.get('identity_status') == 'VERIFIED' and row.get('canonical_horse_id')}
    fields = {}
    for run in sorted(runs, key=lambda r: r.get('captured_at') or ''):
        capture = clock(run.get('captured_at'))
        if capture is None or capture > now:
            continue
        for field in (run.get('pool') or {}).get('black_book_fields', []):
            fields[key(field, {'number': ''})[:3]] = field
    out = {}
    for field in fields.values():
        start = clock(field['scheduled_start'])
        if not start or start <= now:
            continue
        for runner in field['runners']:
            if runner['canonical_horse_id'] in active:
                row = dict(field, **runner)
                del row['runners']
                seen = clock(row.get('price_observed_at'))
                if seen is None or seen > now:
                    row.update(odds=None, price_observed_at=None)
                out[key(row)] = row
    return list(out.values())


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
        active = [row for row in master['horses'] if row.get('active') is True]
        if active and not any(row.get('identity_status') == 'VERIFIED' and row.get('canonical_horse_id') for row in active):
            merged['black_book_status'] = view['black_book_status'] = 'Active horse identities awaiting verification'
    except (PrivateDeliveryError, OSError, SubprocessError, ValueError, TypeError, KeyError):
        merged['black_book_status'] = view['black_book_status'] = 'Register or verification unavailable'
        rows = []
    merged['black_book'] = view['black_book'] = rows


def notification_note(row):
    seen = row.get('price_observed_at')
    return ('Notification only · quote ' + seen + ' · recheck price' if seen and row.get('odds')
            else 'Notification only · no verified quote')
