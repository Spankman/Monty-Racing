from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from operations.daily_best_bets import race_key
from operations.sweet_fallback import fill, protection_key, relaxed_rows

RECEIPT = '0b4e0cb7606a6b2198ab82c6bbd01fa42b2d1c18e8643995f8ab7b5f4511a114'


def checked(name, expected):
    raw = Path(name).read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError('Archive hash mismatch')
    return json.loads(raw)


def compare(standards, alternatives, protected, bonus):
    originals = {protection_key(row): row for row in standards + alternatives}
    rated = lambda rows: [dict(row, probability=row['probability'] *
                               (1 + bonus if 6 <= row['odds'] < 8 else 1))
                         for row in rows if protection_key(row) not in protected]
    ranked = fill(rated(standards), rated(alternatives), protected)
    # Frozen probabilities are restored from the input before returning or writing any picks.
    return [dict(row, probability=originals[protection_key(row)]['probability']) for row in ranked]


def main():
    receipt = checked('receipt.json', RECEIPT)
    forecast = checked('forecast.json', receipt['files']['forecast.json'])
    pool = checked('candidate-pool.json', receipt['files']['candidate-pool.json'])
    board = checked('day-board.json', 'd4628c8799191e950d718e011ee0704944718dcbe0877be0b926f472a5a42363')['combined']
    clock = datetime.fromisoformat(forecast['captured_at'])
    if forecast['run_id'] != receipt['run_id'] or pool['run_id'] != forecast['run_id']:
        raise ValueError('Source run mismatch')
    leaders = {race_key(row): row for row in pool['engines']['V6']['sweet_candidates']
               if datetime.fromisoformat(row['scheduled_start']) > clock}
    alternatives = relaxed_rows(forecast, leaders, clock)
    standards = [row for row in leaders.values() if 4 <= row['odds'] <= 10]
    protected = {protection_key(row) for row in board['best_bets'] + board['roughies']}
    zero = compare(standards, alternatives, protected, 0)
    metric = dict(assessed=len(leaders), standards=len(standards),
                  viable_alternatives=sum(protection_key(row) not in protected for row in alternatives),
                  protected=len(protected), published_best_bet_races=len(board['best_bets']), arms={})
    key = lambda row: (protection_key(row), str(row['primary_number']))
    zero_keys = {key(row) for row in zero}
    for bonus in (0, .025, .05, .10):
        selected = compare(standards, alternatives, protected, bonus)
        keys = {key(row) for row in selected}
        assert len(keys) == len(selected)
        assert all(4 <= row['odds'] <= 10 and protection_key(row) not in protected for row in selected)
        metric['arms'][str(bonus)] = dict(count=len(selected), band=sum(6 <= row['odds'] < 8 for row in selected),
                                         added=len(keys - zero_keys), removed=len(zero_keys - keys),
                                         order_changed=[key(row) for row in selected] != [key(row) for row in zero])
    print(json.dumps(metric, sort_keys=True))
    return metric, zero, compare(standards, alternatives, protected, .05)


if __name__ == '__main__':
    main()
