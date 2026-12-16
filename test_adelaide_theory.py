import unittest
from datetime import datetime, timezone

from operations import adelaide_theory as at
from operations.scorecard import score


def runner(n, odds, horse=None):
    return dict(number=str(n), odds=odds, horse=horse or f'H{n}', probability=0.05)


def race(meeting, number, runners):
    return dict(meeting=meeting, race=number, scheduled_start='2026-12-16T06:00:00Z',
                models=dict(V6=dict(ranked_runners=runners)))


def form(*positions, barrier=5):
    return dict(barrier=barrier, runs=[dict(status='ran', date=f'2026-11-{20 - i:02d}', position=p)
                                       for i, p in enumerate(positions)])


class AdelaideTheory(unittest.TestCase):
    def setUp(self):
        self.forecast = dict(date='2026-12-16', captured_at='2026-12-16T00:00:00Z', races=[
            race('Morphettville', 6, [runner(1, 2.5), runner(4, 22.0), runner(5, 25.0), runner(6, 19.0),
                                      runner(8, 24.0), runner(7, 40.0)]),
            race('Morphettville', 4, [runner(1, 3.0), runner(2, 20.0)]),            # race 4: too early
            race('Murray Bridge', 7, [runner(1, 1.8), runner(3, 21.0)]),             # odds-on favourite
            race('Flemington', 8, [runner(1, 3.0), runner(2, 20.0)])])               # not SA
        self.forms = {('morphettville', 6): {'4': form(6, 3, 8, 9, barrier=9), '8': form(2, 9, 9, 9, barrier=2),
                                             '5': form(9, 7, 11, 8)},
                      ('morphettville', 4): {'2': form(1)}, ('murray bridge', 7): {'3': form(1)},
                      ('flemington', 8): {'2': form(1)}}

    def test_one_per_race_form_then_barrier(self):
        picks, no_form = at.candidates(self.forecast, self.forms)
        # #4 and #8 both have one top-4 in their last 4; #8 has the better barrier. #5 no-hoper, #6 no form held.
        self.assertEqual([(p['race'], p['number'], p['barrier']) for p in picks], [('6', '8', 2)])
        self.assertEqual(no_form, 1)
        self.assertTrue(at.is_sa('Ladbrokes Murray Bridge') and not at.is_sa('Flemington'))

    def test_slip_rows_ledger_and_scorecard_line(self):
        now = datetime(2026, 12, 16, 1, tzinfo=timezone.utc)
        picks, _ = at.candidates(self.forecast, self.forms)
        ledger, added = at.merge(None, picks, 1, now)
        ledger, again = at.merge(ledger, picks, 2, now)
        self.assertEqual((added, again, len(ledger['picks'])), (1, 0, 1))
        self.assertEqual(at.slip_rows(ledger), [])            # nothing on the main slip until one is marked best
        ledger['picks'][0]['main'] = True
        row = at.slip_rows(ledger)[0]
        self.assertEqual((row['note'], row['adelaide_theory']), ('  (AT)', True))
        result = dict(country='AU', venue='Morphettville', race_number=6, status='final',
                      placings=[dict(number=8, position=1, win_price=24.0)])
        ledger['picks'][0]['main'] = True
        rows, _ = score([], [result], adelaide=[('adelaide-theory-1R', ledger['picks'][0])], day='2026-12-16')
        self.assertEqual([(r['source'], r['outcome'], r['hypothetical_return']) for r in rows],
                         [('adelaide_theory', 'WIN', 24.0), ('adelaide_theory_slip', 'WIN', 24.0)])
        self.assertIn('ADELAIDE THEORY TIPPING SLIP', at.text('2026-12-16', ledger))
        self.assertTrue(at.png('2026-12-16', ledger).startswith(b'\x89PNG'))

    def test_main_slip_shows_at_without_explanation(self):
        from operations import slip_runs
        from operations.ticket_png import render_text
        now = datetime(2026, 12, 16, 1, tzinfo=timezone.utc)
        board = dict(path='runs/2026-12-16/x/', sweet=[], roughies=[dict(meeting='Ascot', race='3', number='5',
                     horse='Hot Deal', odds=11.0, qualification='STANDARD', ruffy_score=0.09)])
        ledger = slip_runs.add_run(None, board, 1, now)
        picks, _ = at.candidates(self.forecast, self.forms)
        at_ledger = at.merge(None, picks, 1, now)[0]
        at.best(at_ledger['picks'])['main'] = True
        ledger['adelaide_theory'] = at_ledger['picks']
        text = render_text(slip_runs.view('2026-12-16', ledger), now, historical=True)
        self.assertIn('(AT)', text)
        self.assertIn('Hot Deal', text)
        self.assertNotIn('Adelaide', text)


    def test_best_is_form_then_value_then_barrier(self):
        a = dict(last=[3, 10, 1, 2], probability=0.031, market_probability=0.034, barrier=8)
        b = dict(last=[5, 1, 6, 2], probability=0.043, market_probability=0.041, barrier=6)
        c = dict(last=[3, 2], probability=0.041, market_probability=0.037, barrier=8)
        self.assertIs(at.best([b, c, a]), a)          # three top-4s beats two, whatever the value
        self.assertIs(at.best([b, c]), c)              # equal form: better rating against price


def test_confidence_arrow():
    from operations.adelaide_theory import arrow
    assert arrow(dict(last=[1, 3, 2, 7], probability=0.05, market_probability=0.045)) == '↑'
    assert arrow(dict(last=[1, 3, 2, 7], probability=0.04, market_probability=0.045)) == '→'
    assert arrow(dict(last=[6, 3, 8, 7], probability=0.04, market_probability=0.045)) == '↓'
    assert arrow(dict(last=[6, 3, 8, 7])) == '↓'
    assert arrow(dict(last=[4, 3, 8, 7], probability=0.05, market_probability=0.045)) == '→'


if __name__ == '__main__':
    unittest.main()
