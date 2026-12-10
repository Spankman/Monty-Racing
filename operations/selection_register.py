"""Dated first-pick ledger derived from retained private run receipts."""
import hashlib
import json
from datetime import datetime
from copy import deepcopy


def timestamp(value):
    try:
        stamp = datetime.fromisoformat(value)
        return stamp if stamp.utcoffset() is not None else None
    except (TypeError, ValueError):
        return None


def register(day, candidates, clock, race_key, previous=None):
    """Candidates are (run, engine, scope, kind, pick, bet, legs)."""
    result = dict(schema='monty.selection-register.v1', date=day, entries=deepcopy(
        (previous or {}).get('entries', {})), unavailable=0)
    entries = result['entries']
    by_slot = {}
    for run, engine, scope, kind, pick, bet, legs in candidates:
        observed, basis = clock(run)
        race = race_key(pick['meeting'], pick['race'])
        legs = tuple(sorted(legs))
        key = json.dumps([engine, scope, kind, *race], separators=(',', ':'))
        digest = hashlib.sha256(json.dumps([engine, kind, [day, *race], run, legs],
                                          separators=(',', ':')).encode()).hexdigest()
        event = dict(selection_id=digest, run=run, engine=engine, scope=scope, kind=kind,
                     race_identity=[day, *race], selection=pick, bet=bet, legs=list(legs),
                     recorded_at=observed.isoformat() if observed else None,
                     clock_basis=basis if observed else 'legacy_receipt_clock_unavailable')
        by_slot.setdefault(key, {})[digest] = event
    for key, events in by_slot.items():
        ordered = sorted(events.values(), key=lambda row: (row['recorded_at'] is None,
                         timestamp(row['recorded_at']) or datetime.min, row['run']))
        if key not in entries:
            clocks = [row['recorded_at'] for row in ordered]
            if len(ordered) > 1 and (None in clocks or len(set(clocks)) != len(clocks)):
                result['unavailable'] += len(ordered)
                continue
            entries[key] = dict(original=ordered[0], revisions=[])
        entry = entries[key]
        known = {r['selection_id'] for r in [entry['original'], *entry['revisions']]}
        entry['revisions'].extend(row for row in ordered if row['selection_id'] not in known)
    return result
