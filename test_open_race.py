import unittest

from operations import ruffies


def model(*odds):
    return dict(ranked_runners=[dict(number=str(i), odds=o) for i, o in enumerate(odds, 1)])


class OpenRace(unittest.TestCase):
    def test_factor_by_favourite_price_from_16_dec(self):
        race = dict(scheduled_start='2026-12-16T05:00:00Z')
        self.assertEqual(ruffies.open_race(model(1.8, 12.0), race), (1.8, 0.85))
        self.assertEqual(ruffies.open_race(model(2.5, 12.0), race), (2.5, 0.95))
        self.assertEqual(ruffies.open_race(model(3.5, 12.0), race), (3.5, 1.0))
        self.assertEqual(ruffies.open_race(model(4.2, 12.0), race), (4.2, 1.05))
        self.assertEqual(ruffies.open_race(model(6.0, 12.0), race), (6.0, 1.10))
        self.assertEqual(ruffies.open_race(model(6.0), dict(scheduled_start='2026-12-15T05:00:00Z')), (6.0, 1.0))
        self.assertEqual(ruffies.open_race(dict(ranked_runners=[]), race), (None, 1.0))

    def test_30_dollar_cap_only_when_favourite_5_plus(self):
        ok = ruffies.roughie_price_ok
        self.assertTrue(ok(28.0, '2026-12-16', 5.0))
        self.assertTrue(ok(30.0, '2026-12-16', 6.5))
        self.assertFalse(ok(31.0, '2026-12-16', 6.5))
        self.assertFalse(ok(28.0, '2026-12-16', 4.8))
        self.assertFalse(ok(28.0, '2026-12-16'))
        self.assertTrue(ok(25.0, '2026-12-16', 1.5))


if __name__ == '__main__':
    unittest.main()


def test_open_race_factor_applies_to_v7_research_score_and_negative_scores():
    """Owner 21 Dec: V7 ranks roughies on pi_ruffy_score; the open-race factor must apply there too, and must
    favour open races even when the score is negative."""
    from operations.ruffies import open_weighted, roughie_rank
    assert open_weighted(0.01, 1.1) > 0.01 and open_weighted(-0.01, 1.1) > -0.01
    assert open_weighted(-0.01, 0.85) < -0.01
    base = dict(numerical_expected_value=0.1, country='AU', meeting='M', race='1', number='1', ruffy_score=0.0)
    open_ = dict(base, open_race_factor=1.10, provisional_intelligence=dict(pi_ruffy_score=0.010))
    short = dict(base, race='2', open_race_factor=0.85, provisional_intelligence=dict(pi_ruffy_score=0.0105))
    assert roughie_rank(open_) < roughie_rank(short)          # 0.0110 beats 0.0089: open race ranks first
    neg_open = dict(base, open_race_factor=1.10, provisional_intelligence=dict(pi_ruffy_score=-0.0050))
    neg_short = dict(base, race='2', open_race_factor=0.85, provisional_intelligence=dict(pi_ruffy_score=-0.0048))
    assert roughie_rank(neg_open) < roughie_rank(neg_short)
