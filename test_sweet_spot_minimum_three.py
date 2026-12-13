from datetime import datetime, timezone
from io import BytesIO
import unittest

from PIL import Image

from operations.daily_best_bets import pick_sweet_spot_minimum_three as pick
from operations.day_board import sweet_ledger
from operations.scorecard import score
from operations.scorecard_simple import build
from operations.ticket_png import render_png, render_text, win_rows


def row(n, price, p, meeting='Track', number='1'):
    return dict(country='AU', meeting=meeting, race=str(n), odds=price, probability=p,
                primary_number=number, qualification='RELAXED',
                selections=[dict(number=number, horse='Runner ' + str(n), odds=price)])


class MinimumThree(unittest.TestCase):
    def test_keeps_all_standard_and_never_exceeds_ten(self):
        rows = [row(i, odds, .3) for i, odds in enumerate((4, 5, 6, 10, 10.01, 3.99), 1)]
        self.assertEqual([r['race'] for r in pick(rows)], ['1', '2', '3', '4'])

    def test_uses_highest_price_floor_then_probability_and_ties(self):
        rows = [row(1, 4, .1), row(2, 3.99, .24), row(3, 3.50, .18),
                row(4, 3.50, .18001), row(5, 3.49, .9)]
        result = pick(rows)
        self.assertEqual([r['race'] for r in result], ['2', '4', '3', '1'])
        self.assertTrue(all(r['sweet_spot_minimum_odds'] == 3.5 for r in result))

    def test_today_national_order_and_unfilled_minimum(self):
        rows = [row(7, 3.9, .21741038925786046, 'Orange', '7'),
                row(3, 3.7, .25121938540662164, 'Orange', '8'),
                row(6, 3.4, .24129820712659036, 'Armidale', '2')]
        self.assertEqual([r['primary_number'] for r in pick(rows)], ['8', '2', '7'])
        self.assertEqual(len(pick(rows[:2])), 2)
        self.assertFalse(pick([row(1, 10.5, .8)]))

    def test_ticket_and_settlement_keep_policy_tier_separate(self):
        now = datetime(2026, 12, 14, tzinfo=timezone.utc)
        day = now.date().isoformat()
        picks = pick([row(1, 4.5, .2), row(2, 3.4, .3)])
        view = dict(date=day, version='V6', races=[], sweet_spot=picks, daily_ruffies=[], win_strategy=True)
        txt = render_text(view, now, historical=True)
        self.assertIn('Lower expectations · floor $3.40', txt)
        self.assertIn('ROUGHIES · $10+ · WIN\nNo eligible selections', txt)
        self.assertEqual(len(win_rows(view, now, historical=True)), 2)
        with Image.open(BytesIO(render_png(view, now, historical=True))) as png:
            self.assertEqual(png.width, 960)
        ledger = sweet_ledger(day, {'V6': {'sweet_spot': picks}}, 'test', now, None)
        rows, _ = score([], [], sweet=[('test', r) for r in ledger['picks']], day=day)
        lifetime = build({day: {'rows': rows}})['periods']['lifetime']
        self.assertTrue(lifetime['sweet_spot_relaxed_odds']['V6'])
        self.assertTrue(lifetime['sweet_spot_standard_odds']['V6'])
