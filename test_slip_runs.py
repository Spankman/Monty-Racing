import json
import unittest
from datetime import datetime, timezone

from operations import slip_runs

NOW = datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc)


def sweet(meeting, race, number):
    return dict(meeting=meeting, race=str(race), primary_number=str(number), odds=5.0, probability=.2,
                qualification='RELAXED', selections=[dict(number=str(number), horse=f'H{number}', odds=5.0)], note='')


def rough(meeting, race, number):
    return dict(meeting=meeting, race=str(race), number=str(number), horse=f'R{number}', odds=12.0,
                qualification='RELAXED', numerical_expected_value=-.1, ruffy_score=.01, note='')


BOARD1 = dict(path='runs/d/a/', sweet=[sweet('Hobart', 8, 6), sweet('Bendigo', 6, 10)],
              roughies=[rough('Geraldton', 8, 1), rough('Nowra', 8, 3)])
BOARD2 = dict(path='runs/d/b/', sweet=[sweet('Hobart', 8, 6), sweet('Bendigo', 6, 10)],
              roughies=[rough('Moe', 5, 1), rough('Geraldton', 8, 1), rough('Hobart', 8, 2)])


class SlipRuns(unittest.TestCase):
    def test_later_run_keeps_everything_and_adds_only_new_picks(self):
        one = slip_runs.add_run(None, BOARD1, 718, NOW)
        two = slip_runs.add_run(one, BOARD2, 721, NOW)
        s, r = slip_runs.picks(two)
        self.assertEqual([(p['meeting'], p['run_no']) for p in s], [('Hobart', 1), ('Bendigo', 1)])
        # Moe is new; Geraldton already there; Hobart R8 already holds a Sweet Spot pick.
        self.assertEqual([(p['meeting'], p['run_no']) for p in r], [('Geraldton', 1), ('Nowra', 1), ('Moe', 2)])
        self.assertEqual(len(two['runs']), 2)

    def test_unchanged_run_adds_nothing_and_same_issue_is_not_counted_twice(self):
        one = slip_runs.add_run(None, BOARD1, 718, NOW)
        two = slip_runs.add_run(one, BOARD1, 721, NOW)
        self.assertEqual((two['runs'][1]['sweet'], two['runs'][1]['roughies']), ([], []))
        self.assertIsNone(slip_runs.add_run(two, BOARD2, 721, NOW))

    def test_slip_and_scored_ledgers_carry_every_run(self):
        from operations.ticket_png import render_text
        two = slip_runs.add_run(slip_runs.add_run(None, BOARD1, 718, NOW), BOARD2, 721, NOW)
        text = render_text(slip_runs.view('2026-12-13', two), NOW, historical=True, headline='SWEET SPOT & ROUGHIES')
        self.assertIn('13 December 2026 · 2R', text)
        self.assertEqual(text.count('1R'), 0)        # owner 16 Dec: no per-pick run label; header keeps 2R
        sweet_doc, rough_doc = slip_runs.scored_ledgers('2026-12-13', two, NOW)
        self.assertEqual(len(sweet_doc['picks']), 2)
        self.assertEqual([p['meeting'] for p in rough_doc['picks']], ['Geraldton', 'Nowra', 'Moe'])
        json.dumps(sweet_doc), json.dumps(rough_doc)


if __name__ == '__main__':
    unittest.main()
