"""BLACK-BOOK-01: deterministic private research nominations and tracking."""
from datetime import datetime
from hashlib import sha256
import json


def timestamp(value):
    try:
        result = datetime.fromisoformat(value)
        return result if result.utcoffset() is not None else None
    except (TypeError, ValueError):
        return None


def nominate(receipt):
    """Use only pre-race V6 standard daily roughies with verified horse identity."""
    issued = timestamp(receipt.get('rendered_at'))
    if not issued or not receipt.get('daily_selection_rule'):
        return []
    rows = (receipt.get('daily_roughie_tracking') or {}).get('V6', [])
    nominations = {}
    for pick in rows:
        closes = timestamp(pick.get('price_valid_until'))
        jump = timestamp(pick.get('scheduled_start'))
        horse = pick.get('canonical_horse_id')
        odds = pick.get('odds')
        if (pick.get('qualification') != 'STANDARD' or pick.get('country') != 'AU'
                or pick.get('horse_identity_verified') is not True or not horse
                or type(odds) not in (int, float) or not 10 <= odds < float('inf')
                or not closes or not jump or not issued < min(jump, closes)):
            continue
        identity = [receipt['date'], pick['meeting'], str(pick['race']), str(horse), 'V6']
        key = sha256(json.dumps(identity, separators=(',', ':')).encode()).hexdigest()
        nominations[key] = dict(nomination_id=key, canonical_horse_id=str(horse),
                                nominated_race=identity[:3], engine='V6', run=receipt['run_id'],
                                recorded_at=issued.isoformat(), runner_number=str(pick['number']),
                                horse=pick['horse'], odds=odds, rule='BLACK-BOOK-01',
                                status='AWAITING_VERIFIED_NEXT_START')
    return sorted(nominations.values(), key=lambda item: item['nomination_id'])


def track(nominations, starts):
    """Resolve only an independently verified first subsequent start and final result."""
    for nomination in nominations:
        issued = timestamp(nomination['recorded_at'])
        verified = [row for row in starts
                    if row.get('canonical_horse_id') == nomination['canonical_horse_id']
                    and row.get('first_start_after_nomination_verified') is True
                    and row.get('australian_thoroughbred_flat') is True
                    and row.get('nomination_id') == nomination['nomination_id']
                    and row.get('decision_field_verified') is True
                    and row.get('result_verified') is True
                    and timestamp(row.get('actual_start')) is not None
                    and issued is not None and timestamp(row['actual_start']) > issued
                    and type(row.get('position')) is int and row['position'] > 0
                    and row.get('source_reference') and row.get('race_identity')
                    and row['race_identity'] != nomination.get('nominated_race')]
        if len(verified) == 1:
            row = verified[0]
            yield dict(nomination, status='RESEARCH_RESULT_VERIFIED', next_race=row['race_identity'],
                       next_started_at=row['actual_start'], finishing_position=row['position'],
                       result_source=row['source_reference'])
        else:
            yield nomination


def cached_followups(root, skip=()):
    """Update existing nominations when independent next-start evidence arrives."""
    updates = {}
    for path in sorted((root / 'black-book').glob('????-??-??-verified-starts.json')):
        day = path.name.removesuffix('-verified-starts.json')
        if day in skip:
            continue
        ledger = path.with_name(f'{day}.json')
        if not ledger.is_file():
            continue
        original = json.loads(ledger.read_text())
        evidence = json.loads(path.read_text())
        if (original.get('date') != day or original.get('research_only') is not True
                or evidence.get('date') != day or not isinstance(evidence.get('starts'), list)):
            continue
        nominations = original.get('nominations') or []
        updated = list(track(nominations, evidence['starts']))
        if updated != nominations:
            updates[f'black-book/{day}.json'] = json.dumps(dict(original, nominations=updated), indent=1).encode()
    return updates
