import unittest
from io import BytesIO

from PIL import Image
from datetime import datetime, timezone

from monty_operations import command, win_only_result
from operations.day_board import daily_view, strategy_picks, sweet_ledger
from operations.ticket_png import render_png, render_text


DAY = '2026-12-13'
NOW = datetime(2026, 12, 12, 23, tzinfo=timezone.utc)


def rough(race, score, qualification='STANDARD', odds=10, number=2):
    return dict(country='AU', meeting='Test', race=str(race), number=number, horse='Runner',
                odds=odds, ruffy_score=score, numerical_expected_value=0, qualification=qualification,
                assessed_at=NOW.isoformat())


def best(race, odds, probability):
    return dict(country='AU', meeting='Test', race=str(race), odds=7, probability=0.9,
                provisional_intelligence={'pi_probability': 0.9}, note='', assessed_at=NOW.isoformat(),
                scheduled_start='2026-12-13T03:00:00Z',
                frozen_top=dict(odds=odds, probability=probability, primary_number=1,
                                qualification='STANDARD', selections=[dict(number=1, horse='Top', odds=odds)]))


class StrategyTest(unittest.TestCase):
    def test_frozen_top_odds_and_cutoff_ties(self):
        sweet, _ = strategy_picks([best(1, 4, .4), best(2, 10, .3), best(3, 6, .2),
                                   best(4, 7, .2), best(5, 3.99, .8), best(6, 10.01, .8)], [])
        self.assertEqual([r['race'] for r in sweet], ['1', '2', '3', '4'])
        self.assertEqual([r['odds'] for r in sweet], [4, 10, 6, 7])

    def test_roughie_separation_and_keep_all_standard(self):
        _, picks = strategy_picks([best(1, 10, .4)], [rough(1, .9), rough(2, .8, odds=9.99),
            rough(3, .85, 'RELAXED'), rough(4, .7), rough(4, .65, number=5),
            rough(5, .6), rough(6, .5), rough(7, .4)])
        self.assertEqual([r['race'] for r in picks], ['4', '5', '6', '7'])

    def test_relax_only_to_fill_and_keep_cutoff_ties(self):
        _, picks = strategy_picks([], [rough(1, .4), rough(2, .3, 'RELAXED'),
            rough(3, .2, 'RELAXED'), rough(4, .2, 'RELAXED'), rough(5, .1, 'RELAXED')])
        self.assertEqual([r['race'] for r in picks], ['1', '2', '3', '4'])
        self.assertEqual(strategy_picks([], [rough(1, .4)])[1][0]['race'], '1')

    def test_text_and_first_ledger(self):
        sweet, ruffies = strategy_picks([best(1, 4, .4)], [rough(2, .4, 'RELAXED')])
        boards = {'V6': dict(sweet_spot=sweet, strategy_roughies=ruffies)}
        rendered = render_text(daily_view(DAY, {}, boards), NOW, historical=True)
        self.assertIn('SWEET SPOT & ROUGHIES', rendered)
        self.assertIn('capture 09:00:00 AEST', rendered)
        self.assertIn('relaxed', rendered)
        self.assertNotIn('BEST BET', rendered)
        ledger = sweet_ledger(DAY, boards, 'run', NOW, None)
        self.assertEqual(ledger['roughies'][0]['ruffy_score'], .4)
        self.assertIsNone(sweet_ledger(DAY, boards, 'later', NOW, ledger))

    def test_png_uses_approved_master(self):
        sweet, ruffies = strategy_picks([best(1, 4, .4)], [rough(2, .4)])
        view = daily_view(DAY, {}, {'V6': dict(sweet_spot=sweet, strategy_roughies=ruffies)})
        with Image.open(BytesIO(render_png(view, NOW, historical=True))) as image:
            self.assertEqual(image.format, 'PNG')
            self.assertEqual(image.width, 960)

    def test_explicit_exotics_and_win_projection(self):
        self.assertTrue(command('exotics Randwick 2', DAY)['exotics_requested'])
        self.assertFalse(command('Randwick 2', DAY)['exotics_requested'])
        self.assertEqual(command('ss', DAY)['ticket'], 'sweet-spot')
        self.assertTrue(command('rma', DAY)['consolidated'])
        source = dict(progression_bet_type='TRIFECTA BOXED', ordered_selections=[1, 2, 3],
                      recommended_bet_type='NO BET')
        self.assertEqual(win_only_result(source)['ordered_selections'], [1])
        self.assertEqual(win_only_result(source)['recommended_bet_type'], 'NO BET')
        self.assertEqual(source['progression_bet_type'], 'TRIFECTA BOXED')


if __name__ == '__main__':
    unittest.main()
