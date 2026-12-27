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
                out[(key, int(runner['number']))] = dict(runner, today_going=race.get('track_condition'))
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


WET_TODAY = 6        # owner 27 Dec: wet-form flag shows on Soft 6 or worse
WET_PAST = 5         # past runs on Soft 5+ count as wet form


def rating(condition):
    """Track rating number from 'Soft5', 'GOOD (4)', 'HEAVY (8)'; words alone map to a typical rating."""
    import re
    text = str(condition or '').lower()
    if not text or 'synth' in text or 'poly' in text:
        return None
    digits = re.findall(r'\d+', text)
    if digits:
        return int(digits[0])
    return {'heavy': 9, 'soft': 6, 'good': 4, 'firm': 2}.get(next((w for w in ('heavy', 'soft', 'good', 'firm') if w in text), ''), None)


def wet_note(runner):
    """'wet: 2 placed from 5' (or a warning) for a horse on a Soft 6+ track today; '' otherwise."""
    if not runner or (rating(runner.get('today_going')) or 0) < WET_TODAY:
        return ''
    wet = [r for r in runner.get('runs') or [] if r.get('status') == 'ran' and (rating(r.get('track_condition')) or 0) >= WET_PAST]
    if not wet:
        return 'unproven wet (no Soft/Heavy runs)'
    placed = sum(isinstance(r.get('position'), int) and r['position'] <= 3 for r in wet)
    wins = sum(r.get('position') == 1 for r in wet)
    if placed == 0 and len(wet) >= 3:
        return f'⚠ never placed wet (0 from {len(wet)})'
    return f'wet: {wins} won, {placed} placed from {len(wet)}'


def annotate(row, forms):
    """Attach the wet note to a board row (Sweet Spot rows carry their runner in 'selections')."""
    from operations.scorecard import race_key
    runner = row['selections'][0] if row.get('selections') else row
    try:
        found = forms.get((race_key(row['meeting'], row['race']), int(runner.get('number'))))
    except (TypeError, ValueError, KeyError):
        return row
    note = wet_note(found)
    if note:
        runner['wet'] = note
    return row
