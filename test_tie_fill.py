import unittest

from operations.daily_best_bets import pick_best_bets
from operations.ruffies import pick_roughies


def bb(race, p, q='RELAXED'):
    return dict(country='AU', meeting='A', race=race, probability=p, qualification=q)


def rr(race, number, s, q='RELAXED'):
    return dict(country='AU', meeting='A', race=race, number=number, ruffy_score=s, numerical_expected_value=0, qualification=q)


class TieFill(unittest.TestCase):
    """Owner 10 Dec: minimum three best bets and three roughies; equal scores at the last place also count."""

    def test_best_bet_ties_at_third_place_all_count(self):
        picked = pick_best_bets([bb(1, .40), bb(2, .35), bb(3, .30), bb(4, .30), bb(5, .30000001), bb(6, .2)])
        self.assertEqual(sorted(r['race'] for r in picked), [1, 2, 3, 4, 5])
        self.assertEqual([r['daily_rank'] for r in picked], [1, 2, 3, 4, 5])

    def test_no_tie_keeps_three(self):
        self.assertEqual(len(pick_best_bets([bb(i, .5 - i / 100) for i in range(6)])), 3)

    def test_standards_above_three_add_no_relaxed(self):
        self.assertEqual(len(pick_best_bets([bb(i, .5, 'STANDARD') for i in range(4)] + [bb(9, .5)])), 4)

    def test_roughie_ties_one_per_race(self):
        picked = pick_roughies([rr(1, 1, .9), rr(1, 2, .8), rr(2, 1, .7), rr(3, 1, .6), rr(4, 1, .6), rr(5, 1, .5)])
        self.assertEqual([(r['race'], r['number']) for r in picked], [(1, 1), (2, 1), (3, 1), (4, 1)])


if __name__ == '__main__':
    unittest.main()


class ThreeIsTheMinimumNotTheMaximum(unittest.TestCase):
    """Owner 12 Dec: every standard qualifier is kept; relaxed fill only tops up to three."""

    def test_best_bets_keep_every_standard(self):
        for n in (0, 1, 2, 3, 5, 10, 20):
            rows = [bb(i, .6 - i / 100, 'STANDARD') for i in range(n)] + [bb(100 + i, .3 - i / 100) for i in range(10)]
            picked = pick_best_bets(rows)
            self.assertEqual(sum(r['qualification'] == 'STANDARD' for r in picked), n, n)
            self.assertEqual(len(picked), max(3, n), n)
            self.assertEqual(sum(r['qualification'] == 'RELAXED' for r in picked), max(0, 3 - n), n)

    def test_roughies_keep_every_standard(self):
        for n in (0, 1, 2, 3, 5, 10, 20):
            rows = [rr(i, 1, .9 - i / 100, 'STANDARD') for i in range(n)] + [rr(100 + i, 1, .2 - i / 100) for i in range(10)]
            picked = pick_roughies(rows)
            self.assertEqual(sum(r['qualification'] == 'STANDARD' for r in picked), n, n)
            self.assertEqual(len(picked), max(3, n), n)
