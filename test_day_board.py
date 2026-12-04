"""Day board: merge today's runs, rerank, keep roughie rules, never pass off earlier prices as current."""
import unittest
from datetime import datetime, timezone

from operations import day_board

NOW = datetime(2026, 12, 5, 1, 0, tzinfo=timezone.utc)


def bb(meeting, race, p, q='RELAXED', start='2026-12-05T04:00:00Z'):
    return dict(country='AU', meeting=meeting, race=str(race), probability=p, qualification=q, assessment_type='WIN',
                scheduled_start=start, capture_valid_until='2026-12-05T01:04:00+00:00',
                selections=[dict(number='1', horse='H', odds=2.0)])


def ro(meeting, race, score, odds=12.0, q='RELAXED', number='5', start='2026-12-05T04:00:00Z'):
    return dict(country='AU', meeting=meeting, race=str(race), number=number, horse='R', odds=odds, ruffy_score=score,
                qualification=q, scheduled_start=start, price_valid_until='2026-12-05T01:04:00+00:00')


def run(rid, at, best=(), rough=()):
    return dict(run_id=rid, captured_at=at, starts={}, receipt=dict(
        captured_at=at, daily_best_bet_tracking=dict(V6=list(best)), daily_roughie_tracking=dict(V6=list(rough))))


class DayBoard(unittest.TestCase):
    def test_merge_rerank_and_rules(self):
        early = run('a', '2026-12-04T23:00:00+00:00',
                    best=[bb('Ballarat', 1, 0.6), bb('Albury', 2, 0.5), bb('Gone', 1, 0.9, start='2026-12-05T00:30:00Z')],
                    rough=[ro('Rosehill', 3, 0.05), ro('Ballarat', 1, 0.09), ro('Doomben', 2, 0.02, odds=8.0)])
        late = run('b', '2026-12-05T00:59:00+00:00', best=[bb('Newcastle', 5, 0.55), bb('Albury', 2, 0.3)],
                   rough=[ro('Toowoomba', 6, 0.04), ro('Rosehill', 3, 0.01, number='7'), ro('Albury', 7, 0.03)])
        board = day_board.merge([late, early], NOW, current_run='b')
        self.assertEqual([(r['meeting'], r['race']) for r in board['best_bets']],
                         [('Ballarat', '1'), ('Newcastle', '5'), ('Albury', '2')])    # Gone has jumped
        self.assertEqual(board['best_bets'][2]['probability'], 0.3)                  # latest assessment wins
        rough = [(r['meeting'], r['race'], r['number']) for r in board['roughies']]
        self.assertNotIn(('Ballarat', '1', '5'), rough)                               # best-bet race excluded
        self.assertNotIn(('Doomben', '2', '5'), rough)                                # under $10
        self.assertIn(('Rosehill', '3', '7'), rough)                                  # latest capture of that race
        self.assertEqual(len({(m, r) for m, r, _ in rough}), len(rough))              # one per race
        self.assertTrue(board['best_bets'][0]['note'].startswith('  ('))              # earlier price labelled
        self.assertEqual(board['best_bets'][1]['note'], '')                           # current and fresh
        late_now = datetime(2026, 12, 5, 1, 10, tzinfo=timezone.utc)
        self.assertTrue(day_board.merge([late], late_now, current_run='b')['best_bets'][0]['note'])

    def test_renders(self):
        from operations.ticket_png import render_text
        board = day_board.merge([run('b', '2026-12-05T00:59:00+00:00', best=[bb('Albury', 2, 0.5)],
                                     rough=[ro('Toowoomba', 6, 0.04)])], NOW, current_run='b')
        text = render_text(day_board.view('2026-12-05', board), NOW, historical=True)
        self.assertIn('Day board', text)
        self.assertIn('R2  BB', text)
        self.assertIn('RUFFIES', text)


if __name__ == '__main__':
    unittest.main()
