"""Development-only Astra factors. No provider access or production callers."""
from datetime import datetime, timezone
from math import fsum, isfinite, log


SEALED_FROM = datetime(2023, 12, 31, 13, tzinfo=timezone.utc)

def aware(value):
    return isinstance(value, datetime) and value.utcoffset() is not None


def require_development(decision, cutoff):
    if not (aware(decision) and aware(cutoff) and decision < cutoff <= SEALED_FROM):
        raise ValueError('Decision must precede the exclusive development cutoff')


def form_momentum(starts, *, horse_id, decision, cutoff):
    """Recent three minus previous three field-adjusted finishes."""
    require_development(decision, cutoff)
    if not horse_id:
        return None
    prior = {}
    for start in starts:
        if start.get('horse_id') != horse_id:
            continue
        jump, observed = start.get('started_at'), start.get('observed_at')
        if not aware(jump):
            return None
        if jump >= decision:
            continue
        if start.get('identity_verified') is not True:
            return None
        if not (aware(observed) and jump <= observed <= decision):
            return None
        race = start.get('race_id')
        if not race or race in prior:
            return None
        if start.get('ran') is not False:
            prior[race] = start
    recent = sorted(prior.values(), key=lambda row: row['started_at'], reverse=True)[:6]
    if len(recent) < 6 or len({row['started_at'] for row in recent}) != 6:
        return None
    ranks = []
    for start in recent:
        pos, size = start.get('finish'), start.get('starters')
        if (start.get('result_verified') is not True or type(pos) is not int
                or type(size) is not int or size < 2 or not 1 <= pos <= size):
            return None
        ranks.append((size - pos) / (size - 1))
    return (fsum(ranks[:3]) - fsum(ranks[3:])) / 3


def race_predictability(quotes, *, starters, snapshot_id, decision, cutoff):
    """Market-only normalized concentration and first-to-second probability margin."""
    require_development(decision, cutoff)
    runners = tuple(starters)
    roster = set(runners)
    if not snapshot_id or len(roster) < 2 or len(roster) != len(runners) or None in roster:
        return None
    inverse = {}
    for quote in quotes:
        runner, price = quote.get('runner_id'), quote.get('odds')
        stamp = quote.get('observed_at')
        if (runner not in roster or runner in inverse or quote.get('snapshot_id') != snapshot_id
                or quote.get('identity_verified') is not True or not aware(stamp) or stamp != decision
                or type(price) not in (int, float) or not isfinite(price) or price <= 1):
            return None
        inverse[runner] = 1 / price
    if inverse.keys() != roster:
        return None
    total = fsum(inverse.values())
    probabilities = sorted((p / total for p in inverse.values()), reverse=True)
    entropy = -fsum(p * log(p) for p in probabilities)
    return {'field_size': len(roster), 'market_concentration': max(0.0, 1 - entropy / log(len(roster))),
            'top_two_margin': probabilities[0] - probabilities[1]}
