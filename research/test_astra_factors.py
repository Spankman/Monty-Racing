from datetime import datetime, timedelta, timezone
import unittest

from research.astra_factors import form_momentum, race_predictability

DECISION = datetime(2023, 12, 30, 3, tzinfo=timezone.utc)
CUTOFF = datetime(2023, 12, 31, 13, tzinfo=timezone.utc)


class AstraFactorsTests(unittest.TestCase):
    def test_momentum_uses_verified_history_without_future_or_missing_results(self):
        starts = [dict(horse_id='A', identity_verified=True, result_verified=True,
                       race_id=str(i), started_at=DECISION - timedelta(days=i),
                       observed_at=DECISION, starters=10, finish=1 if i <= 3 else 10)
                  for i in range(1, 7)]
        starts.append(dict(starts[0], started_at=DECISION, finish=10))

        def score():
            return form_momentum(starts, horse_id='A', decision=DECISION, cutoff=CUTOFF)

        self.assertEqual(score(), 1)
        starts[0]['finish'] = None
        self.assertIsNone(score())
        starts[0].update(finish=1, observed_at=DECISION + timedelta(seconds=1))
        self.assertIsNone(score())

    def test_holdout_clock_is_rejected_before_rows_are_read(self):
        def forbidden():
            raise AssertionError('holdout rows accessed')
            yield
        with self.assertRaises(ValueError):
            form_momentum(forbidden(), horse_id='A', decision=CUTOFF, cutoff=CUTOFF)
        with self.assertRaises(ValueError):
            form_momentum(forbidden(), horse_id='A', decision=DECISION, cutoff=CUTOFF + timedelta(days=1))
        with self.assertRaises(ValueError):
            race_predictability(forbidden(), starters=['1', '2'], snapshot_id='x',
                                decision=CUTOFF, cutoff=CUTOFF)

    def test_market_control_requires_one_clock_and_complete_unique_roster(self):
        quotes = [dict(runner_id=n, odds=4.0, observed_at=DECISION, snapshot_id='capture',
                       identity_verified=True) for n in ('1', '2', '3')]

        def score():
            return race_predictability(quotes, starters=['1', '2', '3'], snapshot_id='capture',
                                       decision=DECISION, cutoff=CUTOFF)

        self.assertAlmostEqual(score()['market_concentration'], 0)
        quotes[0]['odds'] = 2
        self.assertGreater(score()['market_concentration'], 0)
        self.assertAlmostEqual(score()['top_two_margin'], .25)
        quotes[0]['observed_at'] -= timedelta(seconds=1)
        self.assertIsNone(score())
        quotes[0]['observed_at'] = DECISION
        quotes[1] = quotes[0]
        self.assertIsNone(score())
        quotes.pop()
        self.assertIsNone(score())
