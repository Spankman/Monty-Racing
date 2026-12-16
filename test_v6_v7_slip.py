"""Owner 15 Dec 08:35: combine V6 and V7 on the slip under the Sweet Spot and roughie rules."""
import unittest

from operations import day_board


def row(meeting, race, number, odds, engine='V6'):
    return dict(country='AU', meeting=meeting, race=str(race), primary_number=str(number), number=number, odds=odds,
                probability=0.3, note='', engine=engine, horse='H', scheduled_start='2026-12-15T05:00:00Z', model_version=engine, selections=[dict(number=number)])


class V6V7Slip(unittest.TestCase):
    def boards(self):
        v6 = dict(sweet_spot=[row('Scone', 1, 6, 5.0)], default_roughies=[row('Scone', 2, 9, 12.0)])
        v7 = dict(sweet_spot=[row('Scone', 1, 4, 6.0, 'V7'), row('Kempsey', 3, 2, 7.0, 'V7')],
                  default_roughies=[row('Scone', 2, 1, 15.0, 'V7'), row('Kempsey', 3, 8, 11.0, 'V7'),
                                    row('Terang', 4, 5, 14.0, 'V7')])
        return dict(V6=v6, V7=v7)

    def test_v7_only_in_races_v6_does_not_use_and_labelled(self):
        sweet, rough = day_board.v7_extras(self.boards())
        self.assertEqual([(r['meeting'], r['race']) for r in sweet], [('Kempsey', '3')])
        self.assertEqual([(r['meeting'], r['race']) for r in rough], [('Terang', '4')])   # Kempsey R3 now taken
        self.assertTrue(all(r['model_version'] == 'V7' and r['note'].endswith('· V7') for r in sweet + rough))

    def test_no_v7_board_means_v6_only(self):
        self.assertEqual(day_board.v7_extras(dict(V6=self.boards()['V6'])), ([], []))

    def test_scorecard_keeps_v7_roughies_as_v7(self):
        import inspect
        from operations import scorecard, slip_runs
        self.assertIn("pick.get('model_version') or 'V6'", inspect.getsource(scorecard))
        self.assertIn("r.get('model_version') or 'V6'", inspect.getsource(slip_runs.scored_ledgers))


if __name__ == '__main__':
    unittest.main()


class SlipRunLabel(unittest.TestCase):
    def test_slip_run_carries_tips_label(self):
        from datetime import datetime, timezone
        from operations import slip_runs
        from operations.ticket_png import render_text
        board = dict(path='runs/2026-12-15/x/', sweet=[], roughies=[row('Scone', 2, 9, 12.0)], tips_label='V6 + tips 10%')
        ledger = slip_runs.add_run(None, board, 765, datetime(2026, 12, 14, 22, 32, tzinfo=timezone.utc))
        text = render_text(slip_runs.view('2026-12-15', ledger), datetime(2026, 12, 14, 22, 32, tzinfo=timezone.utc),
                           historical=True)
        self.assertNotIn('tips 10%', text)       # owner 16 Dec 10:28: label off the slip; ledger keeps it
        self.assertEqual(ledger['runs'][0]['tips_label'], 'V6 + tips 10%')


class NationalRoughies(unittest.TestCase):
    def rough(self, meeting, race, score, qual='STANDARD'):
        return dict(row(meeting, race, 1, 12.0), ruffy_score=score, numerical_expected_value=0.0, qualification=qual)

    def test_three_unless_tied_one_per_race_and_label_only(self):
        rows = [self.rough('A', 1, 0.097), self.rough('B', 1, 0.0969), self.rough('C', 1, 0.094),
                self.rough('D', 1, 0.0523), self.rough('E', 1, 0.0497)]
        self.assertEqual([r['meeting'] for r in day_board.strategy_roughies(rows, [], national_rule=True)], ['A', 'B', 'C'])
        tie = rows[:2] + [self.rough('C', 1, 0.094), self.rough('D', 1, 0.094, 'RELAXED'), self.rough('E', 1, 0.01)]
        self.assertEqual([r['meeting'] for r in day_board.strategy_roughies(tie, [], national_rule=True)], ['A', 'B', 'C', 'D'])
        self.assertEqual(len(day_board.strategy_roughies(rows, [], national_rule=False)), 5)   # earlier days unchanged

    def test_sweet_spot_races_excluded(self):
        rows = [self.rough('A', 1, 0.1), self.rough('B', 1, 0.09), self.rough('C', 1, 0.08), self.rough('D', 1, 0.07)]
        out = day_board.strategy_roughies(rows, [row('A', 1, 5, 5.0)], national_rule=True)
        self.assertEqual([r['meeting'] for r in out], ['B', 'C', 'D'])


class CumulativeCap(unittest.TestCase):
    def test_slip_keeps_top_three_roughies_per_engine_across_runs(self):
        from operations import slip_runs
        r = lambda m, s, e='V6', run=1: dict(row(m, 1, 1, 12.0, e), ruffy_score=s, run_no=run)
        ledger = dict(runs=[dict(sweet=[], roughies=[r('A', .097), r('B', .0969), r('C', .094), r('D', .0523), r('E', .0497)]),
                            dict(sweet=[], roughies=[r('F', .05, 'V7', 2), r('G', .04, 'V7', 2)])])
        _, rough = slip_runs.picks(ledger, '2026-12-15')
        self.assertEqual([x['meeting'] for x in rough], ['A', 'B', 'C', 'F', 'G'])
        _, old = slip_runs.picks(ledger, '2026-12-14')
        self.assertEqual(len(old), 7)


class MeetingOrder(unittest.TestCase):
    def test_grouped_by_meeting_in_race_order_meetings_by_first_start(self):
        from operations.ticket_png import meeting_order
        rows = [dict(meeting='Terang', race='8', scheduled_start='2026-12-15T07:00Z'),
                dict(meeting='Kempsey', race='5', scheduled_start='2026-12-15T04:00Z'),
                dict(meeting='Terang', race='4', scheduled_start='2026-12-15T04:30Z'),
                dict(meeting='Kempsey', race='1', scheduled_start='2026-12-15T02:00Z'),
                dict(meeting='Townsville', race='1', scheduled_start='2026-12-15T03:00Z')]
        self.assertEqual([(r['meeting'], r['race']) for r in meeting_order(rows)],
                         [('Kempsey', '1'), ('Kempsey', '5'), ('Townsville', '1'), ('Terang', '4'), ('Terang', '8')])


def test_roughie_cap_25_from_16_dec():
    from operations.ruffies import roughie_price_ok
    assert roughie_price_ok(30.0, '2026-12-15') and not roughie_price_ok(30.0, '2026-12-16')
    assert roughie_price_ok(25.0, '2026-12-16') and not roughie_price_ok(9.5, '2026-12-16')
