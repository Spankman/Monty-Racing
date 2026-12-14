"""Labels-free audit of two benchmark rosters. Only aggregate results leave this command."""
import argparse
from collections import Counter
from datetime import date, datetime
import json
from math import fsum, isclose, isfinite

SEALED = date(2026, 11, 1)
CELLS = ('both', 'model_only', 'market_only', 'neither')
BANDS = (('4–10', 4, 10), ('4–5.99', 4, 6), ('6–6.99', 6, 7),
         ('7–7.99', 7, 8), ('6–7.99', 6, 8), ('8–10', 8, 10))


def _time(text):
    value = datetime.fromisoformat(text)
    if value.utcoffset() is None:
        raise ValueError('A decision timestamp must include the offset')
    return value


def _index(races):
    indexed = {}
    for row in races:
        if date.fromisoformat(row['date']) >= SEALED:
            raise ValueError('Race is in the sealed period')
        identity = row['market_id']
        if not identity or identity in indexed:
            raise ValueError('Missing or duplicate market identity')
        indexed[identity] = row
    return indexed


def _roster(race):
    by_id, tabs = {}, set()
    for row in race['runners']:
        runner, tab = row.get('runner_id'), row.get('tab')
        if (not runner or type(tab) is not int or tab < 1 or runner in by_id or tab in tabs
                or type(row.get('scratched')) is not bool):
            return None
        by_id[runner] = row
        tabs.add(tab)
    return by_id


def audit(model_races, market_races):
    """Inputs must attest canonical identities, complete fields and the evidence clock upstream.

    'scheduled_off_proxy' remains diagnostic. 'common_clock_replay' needs explicit matching
    pre-off decision cutoffs and proof of historical availability upstream on both inputs.
    """
    model, market = _index(model_races), _index(market_races)
    counts = Counter(model_inventory=len(model), market_inventory=len(market),
                     market_id_intersection=len(model.keys() & market.keys()),
                     no_market_id_match=len(model.keys() - market.keys()))
    cells = {mode: {band: dict.fromkeys(CELLS, 0) for band, _, _ in BANDS}
             for mode in ('common_clock_replay', 'scheduled_off_proxy')}
    for key in model.keys() & market.keys():
        a, b = model[key], market[key]
        left, right = _roster(a), _roster(b)
        if left is None or right is None:
            counts['invalid_runner_identity_or_scratch_status'] += 1
            continue
        counts['model_runner_ids_absent_from_market'] += len(left.keys() - right.keys())
        counts['market_runner_ids_absent_from_model'] += len(right.keys() - left.keys())
        if a['date'] != b['date'] or set(left) != set(right) or any(
                (left[i]['tab'], left[i]['scratched']) != (right[i]['tab'], right[i]['scratched']) for i in left):
            counts['roster_or_scratch_mismatch'] += 1
            continue
        if not all(row.get('verified_complete_roster') is True for row in (a, b)):
            counts['roster_evidence_missing'] += 1
            continue
        mode = a.get('clock_class')
        if mode not in cells or mode != b.get('clock_class'):
            counts['unmatched_or_unclassified_clock'] += 1
            continue
        if mode == 'common_clock_replay':
            try:
                timings = [(_time(row['decision_at']), _time(row['actual_off_at'])) for row in (a, b)]
                valid = timings[0] == timings[1] and all(
                    row.get('verified_at_decision') is True and _time(row['observed_at']) <= decision < off
                    for row, (decision, off) in zip((a, b), timings))
            except (KeyError, TypeError, ValueError):
                valid = False
            if not valid:
                counts['common_clock_unproven'] += 1
                continue
        active = sorted((i for i in left if not left[i]['scratched']), key=str)
        probabilities = [left[i].get('probability') for i in active]
        odds = [right[i].get('odds') for i in active]
        if (len(active) < 2 or not all(type(p) in (int, float) and isfinite(p) and 0 < p < 1 for p in probabilities)
                or not isclose(fsum(probabilities), 1, abs_tol=1e-6, rel_tol=0)
                or not all(type(o) in (int, float) and isfinite(o) and o > 1 for o in odds)):
            counts['invalid_full_field_vector'] += 1
            continue
        model_pick = max(range(len(active)), key=probabilities.__getitem__)
        market_pick = min(range(len(active)), key=odds.__getitem__)
        for band, low, high in BANDS:
            in_model, in_market = (low <= odds[i] <= high if high == 10 else low <= odds[i] < high
                                   for i in (model_pick, market_pick))
            cell = ('both' if in_model and in_market else 'model_only' if in_model else
                    'market_only' if in_market else 'neither')
            cells[mode][band][cell] += 1
    return {'reconciliation': dict(counts),
            'price_band_overlap': {mode: bands['4–10'] for mode, bands in cells.items()},
            'price_band_overlap_by_band': cells}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    parser.add_argument('market')
    args = parser.parse_args()
    with open(args.model, encoding='utf-8') as left, open(args.market, encoding='utf-8') as right:
        print(json.dumps(audit(json.load(left), json.load(right)), sort_keys=True))


if __name__ == '__main__':
    main()
