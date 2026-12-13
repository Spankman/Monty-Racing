"""Research-only national ranking on retained frozen rank-one candidates."""
import argparse
import json

from operations.daily_best_bets import best_bet_rank, pick_sweet_spot, race_key

BONUSES = (0, .025, .05, .10)


def compare(rows):
    """Displacement only. Keep published probability, eligibility and whole cutoff ties."""
    baseline = None
    counts = {}
    for bonus in BONUSES:
        candidates = []
        for row in rows:
            odds = row['odds']
            rating = -best_bet_rank(row)[0]
            score = rating * (1 + bonus) if 6 <= odds < 8 else rating
            candidates.append(dict(row, provisional_intelligence={'pi_probability': score}))
        picks = pick_sweet_spot(candidates)
        keys = {(*race_key(r), str(r['primary_number'])) for r in picks}
        if baseline is None:
            baseline = keys
        counts[str(bonus)] = dict(picks=len(picks), weighted_band=sum(6 <= r['odds'] < 8 for r in picks),
                                 added=len(keys - baseline), dropped=len(baseline - keys))
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('retained_candidate_rows')
    args = parser.parse_args()
    with open(args.retained_candidate_rows, encoding='utf-8') as hook:
        print(json.dumps(compare(json.load(hook)), sort_keys=True))


if __name__ == '__main__':
    main()
