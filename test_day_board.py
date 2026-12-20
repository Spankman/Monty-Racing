"""Day board: full candidate pools, latest-capture supersession, precedence, both engines, labels."""
import unittest
from datetime import datetime, timezone

from operations import day_board

NOW = datetime(2026, 12, 5, 1, 0, tzinfo=timezone.utc)
SOON = '2026-12-05T01:20:00Z'


def bb(meeting, race, p, q='RELAXED', start='2026-12-05T04:00:00Z', number='1'):
    return dict(country='AU', meeting=meeting, race=str(race), probability=p, qualification=q, assessment_type='WIN',
                primary_number=number, scheduled_start=start, capture_valid_until='2026-12-05T01:04:00+00:00',
                selections=[dict(number=number, horse='H' + number, odds=2.0)])


def ro(meeting, race, score, number='5', odds=12.0, q='RELAXED', start='2026-12-05T04:00:00Z'):
    return dict(country='AU', meeting=meeting, race=str(race), number=number, horse='R' + number, odds=odds,
                ruffy_score=score, numerical_expected_value=0.0, qualification=q, scheduled_start=start,
                price_valid_until='2026-12-05T01:04:00+00:00')


def race(meeting, n, start='2026-12-05T04:00:00Z'):
    return dict(country='AU', meeting=meeting, race=str(n), scheduled_start=start)


def run(rid, at, races, best=(), rough=(), v7=None):
    engines = dict(V6=dict(assessed_races=list(races), best_bets=list(best), roughies=list(rough)))
    engines['V7'] = v7 or dict(assessed_races=[], best_bets=[], roughies=[])
    return dict(run_id=rid, captured_at=at, pool=dict(engines=engines))


EARLY, LATE = '2026-12-04T23:00:00+00:00', '2026-12-05T00:59:00+00:00'


class DayBoard(unittest.TestCase):
    def test_unshortlisted_candidate_rises_when_a_race_closes(self):
        r = run('a', EARLY, [race('A', 1, SOON), race('B', 1), race('C', 1), race('D', 1)],
                best=[bb('A', 1, .9, start=SOON), bb('B', 1, .8), bb('C', 1, .7), bb('D', 1, .6)])
        self.assertEqual([x['meeting'] for x in day_board.board([r], NOW)['best_bets']], ['A', 'B', 'C'])
        later = datetime(2026, 12, 5, 1, 25, tzinfo=timezone.utc)
        self.assertEqual([x['meeting'] for x in day_board.board([r], later)['best_bets']], ['B', 'C', 'D'])

    def test_latest_capture_supersedes_and_scratching_drops_runner(self):
        a = run('a', EARLY, [race('A', 1), race('B', 1)], best=[bb('A', 1, .9)], rough=[ro('B', 1, .09, number='7')])
        b = run('b', LATE, [race('A', 1), race('B', 1)], best=[bb('A', 1, .4)], rough=[ro('B', 1, .02, number='4')])
        out = day_board.board([a, b], NOW, current_run='b')
        self.assertEqual(out['best_bets'][0]['probability'], .4)          # older .9 does not resurface
        self.assertEqual([x['number'] for x in out['roughies']], ['4'])   # scratched #7 gone

    def test_precedence_frees_a_roughie_race(self):
        a = run('a', EARLY, [race('A', 1), race('B', 1), race('C', 1), race('D', 1)],
                best=[bb('A', 1, .9), bb('B', 1, .8), bb('C', 1, .7), bb('D', 1, .6)],
                rough=[ro('D', 1, .2), ro('A', 1, .3)])
        out = day_board.board([a], NOW)
        self.assertEqual([x['meeting'] for x in out['roughies']], ['D'])    # A is a best-bet race; D is not
        self.assertTrue(all((x['odds'] >= 10) for x in out['roughies']))

    def test_both_engines_combined_without_duplicates(self):
        v7 = dict(assessed_races=[race('A', 1), race('E', 1)], best_bets=[bb('A', 1, .5, number='3'), bb('E', 1, .5)],
                  roughies=[ro('A', 1, .3)])
        r = run('b', LATE, [race('A', 1)], best=[bb('A', 1, .9)], v7=v7)
        boards = {v: day_board.board([r], NOW, v, current_run='b') for v in day_board.ENGINES}
        merged = day_board.combined(boards)
        keys = [(x['meeting'], x['race']) for x in merged['best_bets'] + merged['roughies']]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertIn('V7 research', [x for x in merged['best_bets'] if x['meeting'] == 'E'][0]['note'])
        audit = day_board.audit(boards)
        self.assertIn('A R1: V6 best bet #1 · V7 best bet #3 · DISAGREE', audit)
        self.assertIn('E R1: V6 — · V7 best bet #1 · V7 ONLY', audit)

    def test_earlier_price_labelled_and_expires(self):
        r = run('b', LATE, [race('A', 1)], best=[bb('A', 1, .9)])
        self.assertEqual(day_board.board([r], NOW, current_run='b')['best_bets'][0]['note'], '')
        later = datetime(2026, 12, 5, 1, 10, tzinfo=timezone.utc)
        self.assertIn('price', day_board.board([r], later, current_run='b')['best_bets'][0]['note'])

    def test_legacy_receipts_fall_back_to_shortlists(self):
        legacy = dict(run_id='old', captured_at=EARLY, pool=None, starts={},
                      receipt=dict(daily_best_bet_tracking=dict(V6=[bb('A', 1, .9)]), daily_roughie_tracking=dict(V6=[])))
        self.assertEqual(len(day_board.board([legacy], NOW)['best_bets']), 1)

    def test_renders(self):
        from operations.ticket_png import render_text
        r = run('b', LATE, [race('A', 2), race('T', 6)], best=[bb('A', 2, .5)], rough=[ro('T', 6, .04)])
        merged = day_board.combined({v: day_board.board([r], NOW, v, current_run='b') for v in day_board.ENGINES})
        text = render_text(day_board.view('2026-12-05', merged), NOW, historical=True)
        self.assertIn('Day board', text)
        self.assertIn('RUFFIES', text)


if __name__ == '__main__':
    unittest.main()

class CombinedPublicationLedgerTests(unittest.TestCase):
    def test_first_ledger_uses_only_combined_ticket_rows_and_keeps_a_cutoff_tie(self):
        from operations.slip_runs import top3_combined
        now = datetime(2026, 12, 17, tzinfo=timezone.utc)
        rows = [dict(meeting='Gosford', race=str(i), primary_number=1, odds=5,
                     probability=probability, selections=[{'number': 1}],
                     model_version='V7' if i == 2 else 'V6')
                for i, probability in enumerate((.31, .3, .2, .20003, .19, .18), 1)]
        standalone = {'V6': {'sweet_spot': rows}}
        shown, _ = top3_combined(rows, [])
        ledger = day_board.sweet_ledger('2026-12-17', standalone, 'first', now, None,
                                       combined={'sweet_spot': shown})
        self.assertEqual({row['race'] for row in ledger['picks']}, {'1', '2', '3', '4'})
        self.assertIn('V7', {row['model'] for row in ledger['picks']})
        self.assertIsNone(day_board.sweet_ledger('2026-12-17', standalone, 'later', now, ledger,
                                                combined={'sweet_spot': []}))


class V7WeightedDailySelection(unittest.TestCase):
    def test_roughie_pi_rank_changes_v7_only_and_preserves_price_and_race_exclusion(self):
        rows=[ro('A',1,.4,number='1'),ro('A',1,.1,number='2'),ro('B',1,.3),ro('C',1,.2),ro('D',1,.15),ro('E',1,.9,odds=9)]
        rows[0]['favourite_odds']=4.; rows[1]['favourite_odds']=4.
        for row in rows: row['favourite_odds']=4.
        rows[1]['provisional_intelligence']={'pi_ruffy_score':.5}
        base=day_board.strategy_roughies(rows,[],national_rule=True,today='2026-12-21')
        live=day_board.strategy_roughies(rows,[],national_rule=True,today='2026-12-21',intelligence=True)
        self.assertEqual(base[0]['number'],'1')
        self.assertEqual(live[0]['number'],'2')
        self.assertEqual(live[0]['ruffy_score'],.1)
        self.assertEqual(len({(r['meeting'],r['race']) for r in live}),len(live))
        self.assertNotIn('E',[r['meeting'] for r in live])
        self.assertNotIn('A',[r['meeting'] for r in day_board.strategy_roughies(rows,[bb('A',1,.4)],national_rule=True,today='2026-12-21',intelligence=True)])

    def test_v7_sweet_pool_enables_intelligence_v6_does_not(self):
        from unittest.mock import patch
        forecast={'date':'2026-12-21','races':[]}
        with patch('operations.tips_blend.apply',return_value=(forecast,{'races_blended':0})), patch('operations.daily_best_bets.candidate_pool',return_value={}) as pool, patch('operations.ruffies.roughie_pool',return_value={}):
            with patch.dict('os.environ', {'GITHUB_SHA': 'a'*40}):
                document=day_board.pool_document(forecast,NOW)
        self.assertEqual(document['engines']['V7']['daily_weighting'], {'revision':'V7-DAILY-PI-20261221.1','workflow_commit':'a'*40,'assessed_races':0})
        self.assertNotIn('daily_weighting',document['engines']['V6'])
        calls=[(c.args[1],c.kwargs.get('intelligence')) for c in pool.call_args_list if c.kwargs.get('top_rated')]
        self.assertIn(('V7',True),calls)
        self.assertIn(('V6',False),calls)
