"""Bounded indicative processing for quotes that aged while waiting for inference."""
from datetime import datetime


def admit_aged_quote(record, now, max_age):
    """Use a retained, timestamped quote on the indicative board before jump only."""
    try:
        capture = datetime.fromisoformat(record['captured_at'])
        observed = datetime.fromisoformat(record['price_observed_at'])
        jump = datetime.fromisoformat(record['scheduled_start'])
        return (observed <= capture <= now < jump
                and (now - capture).total_seconds() < max_age
                and (now - observed).total_seconds() >= max_age)
    except (KeyError, TypeError, ValueError):
        return False
