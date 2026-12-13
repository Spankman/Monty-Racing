"""Input-only prior-start extraction for the existing FORM Plan B protocol."""
from datetime import date, datetime
from math import isfinite, log1p
from statistics import mean
from zoneinfo import ZoneInfo

BRISBANE = ZoneInfo('Australia/Brisbane')


def _clock(value):
    if not isinstance(value, str):
        raise ValueError('Expected timestamp with an explicit offset')
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError('Expected timestamp with an explicit offset')
    return result


def _number(value):
    return value if type(value) in (float, int) and isfinite(value) else None


def _percentile(row):
    pos, field = row.get('position'), row.get('field_size')
    if type(pos) is int and type(field) is int and field >= 2 and 1 <= pos <= field:
        return (field - pos) / (field - 1)
    return None


def extract_history(starts, *, horse_id, race_date, cutoff):
    """Take independently matched starts with event and historical availability timestamps.

    Each start has canonical horse_id and race_id, started_at and start_known_at.
    Official result fields are eligible only with a separate result_known_at witness.
    A witness is the timestamp of the actual source observation, never an inferred date.
    """
    cutoff = _clock(cutoff)
    day = date.fromisoformat(race_date)
    if cutoff.astimezone(BRISBANE).date() != day or not horse_id:
        raise ValueError('Race day and canonical horse identity are required')
    history = {}
    for row in starts:
        if row.get('horse_id') != horse_id or not row.get('race_id'):
            raise ValueError('Unmatched prior start')
        started = _clock(row.get('started_at'))
        known = _clock(row.get('start_known_at'))
        start_day = started.astimezone(BRISBANE).date()
        if start_day >= day or not started <= known < cutoff:
            continue
        witnessed = row.get('result_known_at')
        position = margin = None
        if witnessed and started <= _clock(witnessed) < cutoff:
            position = _percentile(row)
            margin = _number(row.get('margin_l'))
        value = (started, position, margin)
        key = row['race_id']
        if key in history and history[key] != value:
            raise ValueError('Conflicting prior start evidence')
        history[key] = value
    newest = sorted(history.values(), key=lambda row: row[0], reverse=True)
    if any(a[0] == b[0] for a, b in zip(newest, newest[1:])):
        raise ValueError('Ambiguous chronological order for prior starts')
    features = {'log1p_prior_starts': log1p(len(newest)) if newest else None,
                'log1p_days_since_last_run': (
                    log1p((day - newest[0][0].astimezone(BRISBANE).date()).days) if newest else None)}
    for n in (1, 3, 5):
        window = newest[:n]
        positions = [row[1] for row in window if row[1] is not None]
        features[f'position_percentile_last{n}'] = mean(positions) if positions else None
        features[f'position_observed_last{n}'] = len(positions)
        features[f'position_missing_last{n}'] = len(window) - len(positions)
    margins = [row[2] for row in newest[:3] if row[2] is not None]
    features['margin_last3'] = mean(margins) if margins else None
    return features
