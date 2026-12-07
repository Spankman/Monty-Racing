"""Bounded Kash factor for offline use of the existing PI selection overlay."""
from datetime import datetime, timedelta
from math import fsum, isfinite, log, sqrt

WEIGHTS = (0, .025, .05, .10)


def _clock(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError('Kash timestamps require timezone')
    return stamp


def _name(value):
    return ' '.join(value.casefold().split())


def _center(values):
    mean = fsum(values) / len(values)
    return [v - mean for v in values]


def _dot(a, b):
    return fsum(x * y for x, y in zip(a, b, strict=True))


def contributions(race, rows, scores, config):
    """Consume a trusted verified snapshot. Partial or unverified fields are neutral."""
    weight = config['weight']
    if isinstance(weight, bool) or weight not in WEIGHTS:
        raise ValueError('Kash research weight must be 0, 0.025, 0.05 or 0.10')
    evidence = race.get('pi_kash_evidence')
    if not weight or not isinstance(evidence, dict) or evidence.get('verified') is not True or len(rows) < 4:
        return {}
    try:
        if not all(evidence[k] == race[k] for k in ('country', 'meeting', 'race', 'scheduled_start')):
            return {}
        if race['country'] != 'AU' or evidence['source'] != 'BETFAIR_KASH_PUBLIC':
            return {}
        if len(evidence['source_sha256']) != 64:
            return {}
        int(evidence['source_sha256'], 16)
        published, verified, captured, jump = map(_clock, (evidence['published_at'],
            evidence['observed_at'], race['captured_at'], race['scheduled_start']))
        if not (published <= verified <= captured < jump - timedelta(minutes=1)
                and captured - published <= timedelta(seconds=config['max_age_seconds'])):
            return {}
        supplied = {str(r['number']): r for r in evidence['runners']}
        numbers = [str(r['number']) for r in rows]
        if len(supplied) != len(evidence['runners']) or len(set(numbers)) != len(numbers) or set(supplied) != set(numbers):
            return {}
        prices = [supplied[n]['rated_price'] for n in numbers]
        if any(type(v) not in (int, float) or not isfinite(v) or v <= 1 for v in prices):
            return {}
        if any(not _name(r['horse']) or _name(supplied[n]['horse']) != _name(r['horse'])
               or r['odds'] <= 1 for n, r in zip(numbers, rows, strict=True)):
            return {}
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        return {}

    # Remove linear overlap with the quoted market, frozen engine and existing PI.
    residual = _center([-log(price) for price in prices])
    basis = []
    for values in ([-log(r['odds']) for r in rows],
                   [log(r['probability']) for r in rows], [scores[n] for n in numbers]):
        column = _center(values)
        for direction in basis:
            projection = _dot(column, direction)
            column = [x - projection * y for x, y in zip(column, direction, strict=True)]
        norm = sqrt(_dot(column, column))
        if norm > 1e-9:
            basis.append([x / norm for x in column])
    for direction in basis:
        projection = _dot(residual, direction)
        residual = [x - projection * y for x, y in zip(residual, direction, strict=True)]
    peak = max(abs(x) for x in residual)
    if peak < 1e-9:
        return {}
    return {n: weight * x / max(1, peak) for n, x in zip(numbers, residual, strict=True)}
