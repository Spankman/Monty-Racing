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
    ordered = []
    for run, engine, scope, kind, pick, bet, legs in candidates:
        observed, basis = clock(run)
        if observed is None:
            result['unavailable'] += 1
            continue
        ordered.append((observed, run, engine, scope, kind, pick, bet, tuple(sorted(legs)), basis))
    for at, run, engine, scope, kind, pick, bet, legs, basis in sorted(
            ordered, key=lambda row: row[:5]):
        race = race_key(pick['meeting'], pick['race'])
        key = json.dumps([engine, scope, kind, *race], separators=(',', ':'))
        digest = hashlib.sha256(json.dumps([engine, kind, [day, *race], run, legs],
                                          separators=(',', ':')).encode()).hexdigest()
        event = dict(selection_id=digest, run=run, engine=engine, scope=scope, kind=kind,
                     race_identity=[day, *race], selection=pick, bet=bet, legs=list(legs),
                     recorded_at=at.isoformat(), clock_basis=basis)
        if key not in entries:
            entries[key] = dict(original=event, revisions=[])
        else:
            entry = entries[key]
            if any(r['selection_id'] == digest for r in [entry['original'], *entry['revisions']]):
                continue
            entry['revisions'].append(event)
    return result
