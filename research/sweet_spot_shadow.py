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


def compare_fallback(standard, alternatives, protected):
    """Paired research only for the #760 standard/relaxed policy."""
    from operations.daily_best_bets import MINIMUM, tied_groups
    from operations.sweet_fallback import protection_key

    if protected is None:
        raise ValueError('Published exclusions must be verified for the shadow')
    protected = {tuple(key) for key in protected}
    for row in standard + alternatives:
        if not 4 <= row['odds'] <= 10 or not 0 < row['probability'] <= 1:
            raise ValueError('Invalid price or probability in verified Sweet Spot pool')
    standard_keys = {protection_key(row) for row in standard}
    if len(standard_keys) != len(standard):
        raise ValueError('Duplicate standard race')
    missing = max(0, MINIMUM - len(standard))
    baseline = None
    counts = {}
    for bonus in BONUSES:
        def score(row):
            return row['probability'] * (1 + bonus if 6 <= row['odds'] < 8 else 1)

        ranks = sorted(alternatives, key=lambda row: (-score(row), protection_key(row)))
        eligible = {}
        for row in ranks:
            key = protection_key(row)
            if key not in protected and key not in standard_keys:
                eligible.setdefault(key, row)
        relaxed = tied_groups(list(eligible.values()), score, minimum=missing)
        picks = sorted(standard + relaxed, key=lambda row: (-score(row), protection_key(row)))
        keys = [(*protection_key(row), str(row['primary_number'])) for row in picks]
        if baseline is None:
            baseline = keys
        counts[str(bonus)] = dict(picks=len(keys), standard=len(standard), relaxed=len(relaxed),
                                 weighted_band=sum(6 <= r['odds'] < 8 for r in picks),
                                 added=len(set(keys) - set(baseline)), dropped=len(set(baseline) - set(keys)),
                                 order_changed=keys != baseline)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('retained_candidate_rows')
    args = parser.parse_args()
    with open(args.retained_candidate_rows, encoding='utf-8') as hook:
        rows = json.load(hook)
    result = compare_fallback(**rows) if isinstance(rows, dict) else compare(rows)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
