from datetime import datetime
import unittest

from operations.indicative_timing import admit_aged_quote


class IndicativeTiming(unittest.TestCase):
    race = dict(captured_at='2026-12-10T23:50:28+00:00', price_observed_at='2026-12-10T23:46:06+00:00',
                scheduled_start='2026-12-11T03:20:00+00:00')

    def test_rma_quote_expires_while_capture_stays_eligible(self):
        race = dict(self.race)
        self.assertFalse(admit_aged_quote(race, datetime.fromisoformat('2026-12-10T23:50:28+00:00'), 300))
        self.assertTrue(admit_aged_quote(race, datetime.fromisoformat('2026-12-10T23:52:56+00:00'), 300))
        self.assertEqual(race, self.race)

    def test_expired_capture_jump_and_unverified_clock_are_blocked(self):
        at = datetime.fromisoformat('2026-12-10T23:52:56+00:00')
        self.assertFalse(admit_aged_quote(self.race, datetime.fromisoformat('2026-12-10T23:55:28+00:00'), 300))
        self.assertFalse(admit_aged_quote(dict(self.race, scheduled_start=at.isoformat()), at, 300))
        self.assertFalse(admit_aged_quote(dict(self.race, price_observed_at=None), at, 300))
        self.assertFalse(admit_aged_quote(dict(self.race, price_observed_at=at.isoformat()), at, 300))
