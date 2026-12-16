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
