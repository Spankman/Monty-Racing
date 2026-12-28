"""Recent-form filter (owner 26 Dec 2026): no horse with form like 0-7-7-9-7 on the slips.

A Sweet Spot, roughie or BEST PLACE pick needs at least one top-4 finish in its last 5 starts.
Exempt: first-, second- or third-up from a spell (third-up added 27 Dec after Work's prep-stage study) (60+ days between runs), where old form matters less, and horses whose
form we don't hold (never dropped on missing data). Form comes from the day's PuntersEdge form cache in the private
archive (pe-form-cache/<day>/<race_id>.json), already bought for the board, so this costs nothing extra.
"""
import json
from datetime import date

LAST = 5
TOP = 4
SPELL_DAYS = 60


def load(sink, day):
    """{race_key + number: runner form} for the day, from the private form cache. Empty if unavailable."""
    from operations.scorecard import race_key
    out = {}
    try:
        listing = sink.api(f'contents/pe-form-cache/{day}?ref={sink.branch}', optional=True) or []
    except Exception:          # noqa: BLE001 - no form, no filter
        return out
    for item in listing:
        if not str(item.get('name', '')).endswith('.json'):
            continue
        try:
            race = json.loads(sink.read(item['path']) or b'{}')
        except (ValueError, TypeError):
            continue
        key = race_key(str(race.get('venue') or ''), race.get('race_number'))
        for runner in race.get('runners') or []:
            if runner.get('number') is not None:
                out[(key, int(runner['number']))] = runner
    return out


def verdict(runner, day):
    """True keep, False drop (no top-4 in the last 5, not resuming). Missing form keeps the horse."""
    if not runner:
        return True
    ran = sorted((r for r in runner.get('runs') or [] if r.get('status') == 'ran' and r.get('date')),
                 key=lambda r: r['date'], reverse=True)
    if not ran:
        return True
    try:
        today = date.fromisoformat(str(day))
        dates = [date.fromisoformat(str(r['date'])[:10]) for r in ran[:3]]
    except ValueError:
        return True
    if (today - dates[0]).days >= SPELL_DAYS:                               # first-up
        return True
    if len(dates) > 1 and (dates[0] - dates[1]).days >= SPELL_DAYS:         # second-up
        return True
    if len(dates) > 2 and (dates[1] - dates[2]).days >= SPELL_DAYS:         # third-up (owner 27 Dec, Work study)
        return True
    if len(ran) == 1:
        return True
    return any(isinstance(r.get('position'), int) and 1 <= r['position'] <= TOP for r in ran[:LAST])


def keep(row, forms, day):
    """Filter one slip/board row (Sweet Spot rows carry their runner in 'selections')."""
    from operations.scorecard import race_key
    number = row.get('number')
    if number is None and row.get('selections'):
        number = row['selections'][0].get('number')
    try:
        number = int(number)
    except (TypeError, ValueError):
        return True
    return verdict(forms.get((race_key(row['meeting'], row['race']), number)), day)
