"""Verify a prospective FORM-02 pre-outcome freeze from trusted private evidence."""
from datetime import datetime, timedelta
from hashlib import sha256
import json

IDENTITIES = ('model', 'feature_contract', 'comparator', 'evaluator', 'cohort_policy')
FEATURE_KINDS = {'FORM', 'MARKET'}


def clock(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError('Timezone required')
    return stamp


def verify(lock_bytes, expected_digest, artifacts, races):
    """The expected digest and event times must come from independent publication."""
    if sha256(lock_bytes).hexdigest() != expected_digest:
        raise ValueError('Freeze hash mismatch')
    lock = json.loads(lock_bytes)
    locked = clock(lock['locked_at'])
    start = clock(lock['starts_at'])
    if locked >= start:
        raise ValueError('Freeze must precede cohort start')
    for name in IDENTITIES:
        if sha256(artifacts[name]).hexdigest() != lock['artifacts'][name]:
            raise ValueError(f'Frozen artifact mismatch: {name}')

    admitted, seen = 0, set()
    for race in races:
        identity = race['race_id']
        if not identity or identity in seen:
            raise ValueError('Missing or repeated race identity')
        seen.add(identity)
        jump = clock(race['scheduled_jump'])
        cutoff = jump - timedelta(minutes=1)
        complete = race['field_verified'] is True and race['scratchings_verified'] is True
        if not complete or not start <= cutoff:
            raise ValueError('Race field or prospective cutoff unverified')
        published = clock(race['prediction_published_at'])
        observed = clock(race['oldest_market_observed_at'])
        if not (start <= published <= cutoff and
                timedelta(0) <= published - observed < timedelta(seconds=300)):
            raise ValueError('Prediction or market observation outside time gate')
        if any(race['artifact_hashes'].get(k) != lock['artifacts'][k] for k in IDENTITIES):
            raise ValueError('Race uses a different frozen artifact')
        rows = race['features']
        if any(f['kind'] not in FEATURE_KINDS or clock(f['available_at']) > published
               for f in rows):
            raise ValueError('Unknown or post-publication feature evidence')
        if any(f['kind'] == 'MARKET' and f['in_blind_component'] is not False for f in rows):
            raise ValueError('Market-dependent input in market-blind component')
        admitted += 1
    return {'admitted': admitted, 'freeze_sha256': expected_digest}
