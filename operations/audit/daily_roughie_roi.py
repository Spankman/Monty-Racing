"""Aggregate independently verified standalone WIN settlements from one private receipt."""
import argparse
from decimal import Decimal
import json
from pathlib import Path


def report(receipt, settlements):
    def identity(version, row):
        return (version, row['country'], row['meeting'], str(row['race']),
                str(row['number']), row['horse'], row['bookmaker'])

    tracking = receipt['daily_roughie_tracking']
    if receipt.get('daily_selection_rule') == 'best_bet_race_precedence.v1':
        from operations.daily_best_bets import race_key
        from operations.ruffies import MIN_ROUGHIE_ODDS
        for version, rows in tracking.items():
            excluded = {race_key(row) for row in receipt['daily_best_bet_tracking'][version]}
            seen = set()
            for row in rows:
                key = race_key(row)
                if key in excluded or key in seen or row['odds'] < MIN_ROUGHIE_ODDS:
                    raise ValueError('Invalid daily roughie race exclusion, duplicate race or odds floor')
                seen.add(key)
    candidates = {identity(version, row): row['qualification']
                  for version, rows in tracking.items() for row in rows}
    totals = {version: {tier: {'settled': 0, 'stake': Decimal(0), 'gross': Decimal(0)}
                        for tier in ('STANDARD', 'RELAXED')}
              for version in tracking}
    processed = set()
    for row in settlements:
        version = row['model_version']
        key = identity(version, row)
        if (row['run_id'] != receipt['run_id'] or key not in candidates
                or key in processed or row.get('bet_type') != 'WIN'
                or row.get('verified') is not True or not row.get('evidence_reference')):
            raise ValueError('Unmatched, duplicate or unverified roughie settlement')
        stake, gross = (Decimal(str(row[name])) for name in ('stake', 'gross_return'))
        if not stake.is_finite() or not gross.is_finite() or stake <= 0 or gross < 0:
            raise ValueError('Invalid stake or gross return')
        processed.add(key)
        group = totals[version][candidates[key]]
        group['settled'] += 1
        group['stake'] += stake
        group['gross'] += gross
    for version in totals.values():
        for group in version.values():
            stake, gross = group['stake'], group['gross']
            group.update(stake=str(stake), gross=str(gross), net=str(gross - stake),
                         roi=str((gross - stake) / stake) if stake else None)
    return totals


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('private_receipt', type=Path)
    parser.add_argument('verified_settlements', type=Path)
    args = parser.parse_args()
    print(json.dumps(report(json.loads(args.private_receipt.read_text()),
                            json.loads(args.verified_settlements.read_text())), indent=2))
