"""Live price movement for the experimental drifter signal (no provider calls).

Research (research/form_combinations_study.py, 4 Dec 2026): runners whose price
drifted more than 20% from the opening price won 0.90x SP-expected (n=2,566,
CI 0.76-1.04, both halves below 1). Monty sees each race several times a day,
so the first price it records for a runner today is the reference; a later
request compares the current price with it.

Reference file (private archive): price-reference/<day>.json
  {"<meeting>|<race>|<number>|<HORSE>": [odds, "first seen ISO time"]}
First-seen entries are never overwritten. A runner is compared only when its
reference is at least MIN_GAP_MINUTES old; otherwise the input stays unset
(neutral). Sets row['pi_drifter'] = 1.0 (price now >= 1.2 x reference) or 0.0.
Opt-in: MONTY_PRICE_MOVEMENT=on. Never raises.
"""
import json
import math
import os
from datetime import datetime, timezone

import rq_form

DRIFT_RATIO = 1.2
MIN_GAP_MINUTES = 30


def runner_key(row):
    return '|'.join((str(row.get('meeting', '')), str(row.get('race', '')), str(row.get('number', '')),
                     rq_form.fold(row.get('horse', ''))))


def compare(snapshot, reference, now):
    """Update reference with new runners; set pi_drifter where a reference is old enough. Returns audit counts."""
    added = compared = flagged = 0
    for row in snapshot.get('runners', []):
        odds = row.get('odds')
        if not (isinstance(odds, (int, float)) and math.isfinite(odds) and odds > 1):
            continue
        key = runner_key(row)
        if key not in reference:
            reference[key] = [float(odds), now.isoformat()]
            added += 1
            continue
        first_odds, first_seen = reference[key]
        age = (now - datetime.fromisoformat(first_seen)).total_seconds() / 60
        if age < MIN_GAP_MINUTES:
            continue
        drift = odds / first_odds
        row['pi_drifter'] = float(drift >= DRIFT_RATIO)
        row['_price_drift_ratio'] = round(drift, 3)
        compared += 1
        flagged += drift >= DRIFT_RATIO
    return dict(references_added=added, runners_compared=compared, runners_drifting=flagged)


def enrich(snapshot, day, *, sink=None, now=None):
    audit = dict(status='DISABLED')
    if os.environ.get('MONTY_PRICE_MOVEMENT', '').lower() != 'on' and sink is None:
        return audit
    try:
        if sink is None:
            from operations.private_delivery import Sink
            sink = Sink()
        now = now or datetime.now(timezone.utc)
        path = f'price-reference/{day}.json'
        raw = sink.read(path)
        reference = json.loads(raw) if raw else {}
        audit = dict(status='COMPARED', **compare(snapshot, reference, now))
        if audit['references_added']:
            sink.commit({path: json.dumps(reference, separators=(',', ':')).encode()},
                        message='Monty first-seen prices [skip ci]')
    except Exception as error:  # Never block selections.
        audit = dict(status='PRICE_MOVEMENT_UNAVAILABLE', reason=type(error).__name__)
    return audit
