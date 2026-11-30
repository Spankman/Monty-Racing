"""Research-only comparison of two full-field fixed-win observations."""
from math import fsum, isfinite, log


def market_movement(earlier, current, *, decision_at, expected_runners):
    """Return per-runner log changes in margin-normalised implied probability.

    Each snapshot supplies race_key, bookmaker, observed_at and prices.
    Use timezone-aware datetimes and stable runner identifiers, not names
    alone. Observation time must be the bookmaker poll, not import time.
    The earlier observation is an opening price only if its source says so.
    """
    times = (earlier["observed_at"], current["observed_at"], decision_at)
    if any(time.utcoffset() is None for time in times):
        raise ValueError("Timestamps must be timezone-aware")
    if not times[0] < times[1] <= times[2]:
        raise ValueError("Observations must advance and precede the decision")

    for field in ("race_key", "bookmaker"):
        if not earlier[field] or earlier[field] != current[field]:
            raise ValueError(f"Observations disagree on {field}")

    expected = set(expected_runners)
    old = earlier["prices"]
    new = current["prices"]
    if len(expected) < 2 or set(old) != expected or set(new) != expected:
        raise ValueError("Both observations must cover the same complete active field")
    if any(not isfinite(price) or price <= 1 for prices in (old, new) for price in prices.values()):
        raise ValueError("All decimal prices must be finite and greater than one")

    old_total = fsum(1 / price for price in old.values())
    new_total = fsum(1 / price for price in new.values())
    return {
        runner: log(old[runner]) - log(new[runner]) + log(old_total) - log(new_total)
        for runner in old
    }
