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
        self.assertEqual(len(pick_best_bets([bb(i, .5, 'STANDARD') for i in range(4)] + [bb(9, .5)])), 5)   # owner 12 Dec: one tied group

    def test_roughie_ties_one_per_race(self):
        picked = pick_roughies([rr(1, 1, .9), rr(1, 2, .8), rr(2, 1, .7), rr(3, 1, .6), rr(4, 1, .6), rr(5, 1, .5)])
        self.assertEqual([(r['race'], r['number']) for r in picked], [(1, 1), (2, 1), (3, 1), (4, 1)])


if __name__ == '__main__':
    unittest.main()


class NationalTiedGroupRule(unittest.TestCase):
    """Owner 12 Dec: whole equal-rating groups from the top until at least three, then stop."""

    def probs(self, scores):
        return [r['probability'] for r in pick_best_bets([bb(i, p) for i, p in enumerate(scores)])]

    def test_owner_example_95_92_89(self):
        self.assertEqual(self.probs([.95, .95, .92, .92, .92, .89, .89, .89, .89]), [.95, .95, .92, .92, .92])

    def test_three_individually_ranked(self):
        self.assertEqual(self.probs([.5, .4, .3, .2, .1]), [.5, .4, .3])

    def test_seven_equal_first(self):
        self.assertEqual(len(self.probs([.6] * 7 + [.5, .4])), 7)

    def test_ties_at_second_and_third_levels(self):
        self.assertEqual(self.probs([.6, .5, .5, .4, .4]), [.6, .5, .5])
        self.assertEqual(self.probs([.6, .5, .4, .4, .3]), [.6, .5, .4, .4])

    def test_fewer_than_three(self):
        self.assertEqual(self.probs([.6, .5]), [.6, .5])
        self.assertEqual(self.probs([]), [])

    def test_standards_no_longer_force_inclusion(self):
        rows = [bb(i, .5 - i / 100, 'STANDARD') for i in range(5)] + [bb(9, .9)]
        picked = pick_best_bets(rows)
        self.assertEqual([r['probability'] for r in picked], [.9, .5, .49])

    def test_precision_is_four_decimals(self):
        self.assertEqual(len(self.probs([.7, .6, .51231, .51234, .4])), 4)   # equal to 4 dp: one group at third place
        self.assertEqual(len(self.probs([.7, .6, .5123, .5124, .4])), 3)

    def test_large_roughie_pool_one_per_race(self):
        rows = [rr(i, n, .3 - i / 1000 - n / 10000) for i in range(22) for n in (1, 2)]
        picked = pick_roughies(rows)
        self.assertEqual(len(picked), 3)
        self.assertEqual(len({r['race'] for r in picked}), 3)
        self.assertEqual({r['number'] for r in picked}, {1})


class SweetSpot(unittest.TestCase):
    """Owner 12 Dec: Sweet Spot ticket = best bets paying $4-$10, tied-group rule, minimum three."""

    def row(self, race, p, odds):
        return dict(bb(race, p), odds=odds, selections=[dict(number='1')])

    def test_price_band_inclusive_and_tied_groups(self):
        from operations.daily_best_bets import pick_sweet_spot
        rows = [self.row(1, .7, 1.8), self.row(2, .3, 4.0), self.row(3, .28, 10.0), self.row(4, .25, 10.5),
                self.row(5, .25, 6.0), self.row(6, .25, 7.0), self.row(7, .2, 5.0)]
        picked = pick_sweet_spot(rows)
        self.assertEqual([r['race'] for r in picked], [2, 3, 5, 6])      # $4 and $10 included; tie at .25 kept
        self.assertTrue(all(r['sweet_spot'] for r in picked))

    def test_fewer_than_three_in_band(self):
        from operations.daily_best_bets import pick_sweet_spot
        self.assertEqual(len(pick_sweet_spot([self.row(1, .5, 2.0), self.row(2, .3, 5.0)])), 1)


class SweetSpotCommands(unittest.TestCase):
    def test_ss_and_merged_commands(self):
        from monty_operations import command
        for text, ticket in (('SS', 'sweet-spot'), ('sweet spot', 'sweet-spot'), ('RMA SS', 'plus-sweet'),
                             ('rma + ss', 'plus-sweet')):
            req = command(text, date='2026-12-12')
            self.assertEqual((req['command'], req['consolidated'], req['ticket']), ('RMA', True, ticket), text)
        self.assertNotIn('ticket', command('RMA', date='2026-12-12'))

    def test_ss_issue_is_addressed_to_monty(self):
        from operations.transport import addressed_to_monty
        for title in ('SS', 'Sweet Spot', 'Monty command: SS', 'RMA SS'):
            self.assertTrue(addressed_to_monty(dict(title=title, user=dict(login='Spankman'))), title)

    def test_merged_slip_has_sweet_spot_section(self):
        from operations.ticket_png import render_text
        view = dict(date='2026-12-12', version='V6', races=[], daily_ruffies=[],
                    sweet_spot=[dict(meeting='Albury', race='8', note='', selections=[dict(number='14', horse='Angling For Info', odds=4.0)])])
        text = render_text(view, None, historical=True, headline='BEST BETS · ROUGHIES · SWEET SPOT')
        self.assertIn('SWEET SPOT · $4–$10 · WIN', text)
        self.assertIn('Angling For Info', text)


class SweetSpotScorecard(unittest.TestCase):
    """Owner 12 Dec: Sweet Spot picks keep their own scorecard, separate from daily and individual."""

    def test_first_publication_only(self):
        from datetime import datetime, timezone
        from operations.day_board import sweet_ledger
        boards = dict(V6=dict(sweet_spot=[dict(meeting='Albury', race='8', primary_number='14', odds=4.0, probability=.3,
                                                 qualification='RELAXED', selections=[dict(number='14')])]))
        now = datetime(2026, 12, 12, 1, tzinfo=timezone.utc)
        ledger = sweet_ledger('2026-12-12', boards, 'run1', now, None)
        self.assertEqual(ledger['picks'][0]['primary_number'], '14')
        self.assertIsNone(sweet_ledger('2026-12-12', boards, 'run2', now, b'{}'))   # never overwritten

    def test_scored_separately(self):
        from operations.scorecard import score
        from operations.scorecard_simple import summarise, render, build
        pick = dict(model='V6', meeting='Albury', race='8', primary_number='14', odds=4.0, assessment_type='WIN')
        results = [dict(meeting='Albury', race_number=8, runners=[dict(number=14, position=1, win_price=4.2),
                                                                   dict(number=3, position=2)])]
        rows, _ = score([], results, {}, [], [('run1', pick)])
        self.assertEqual([(r['source'], r['bet'], r['numbers']) for r in rows], [('sweet_spot', 'WIN', [14])])
        s = summarise(rows)
        self.assertIn('V6', s['sweet_spot'])
        self.assertNotIn('V6', s['daily'] if s['daily'].get('V6', {}).get('rows', {}).get('best_bets', {}).get('selections') else {})
        text = render(build({'2026-12-12': dict(rows=rows, created_at='2026-12-12T10:00:00')}))
        self.assertIn('Sweet Spot', text)
