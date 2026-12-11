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
        self.assertEqual(len(pick_best_bets([bb(i, .5, 'STANDARD') for i in range(4)] + [bb(9, .5)])), 4)

    def test_roughie_ties_one_per_race(self):
        picked = pick_roughies([rr(1, 1, .9), rr(1, 2, .8), rr(2, 1, .7), rr(3, 1, .6), rr(4, 1, .6), rr(5, 1, .5)])
        self.assertEqual([(r['race'], r['number']) for r in picked], [(1, 1), (2, 1), (3, 1), (4, 1)])


if __name__ == '__main__':
    unittest.main()


class MinimumNotMaximum(unittest.TestCase):
    def test_all_standard_best_bets_and_roughies_survive(self):
        from operations.early_board import pick
        for count in (0, 1, 2, 3, 5, 10, 20):
            def candidate(meeting, i, standard):
                return dict(country='AU', meeting=meeting, race=str(i+1), number=str(i+1),
                            odds=10.0, probability=.55-i*.01, ruffy_score=.03-i*.001,
                            expected_value=.02, numerical_expected_value=.02,
                            qualification='STANDARD' if standard else 'RELAXED')
            rows = [candidate('Best', i, i<count) for i in range(max(count, 5))]
            rough = [candidate('Rough', i, i<count) for i in range(max(count, 5))]
            for output in (pick_best_bets(rows), pick_roughies(rough), *pick(rows, rough)[:2]):
                self.assertEqual(len(output), max(3, count), count)
                self.assertEqual(sum(r['qualification']=='STANDARD' for r in output), count)
                self.assertEqual(len({(r['meeting'], r['race']) for r in output}), len(output))

    def test_twenty_nonconflicting_v7_standards_reach_txt_and_png(self):
        from datetime import datetime, timezone
        from io import BytesIO
        from PIL import Image
        from operations.day_board import combined, view
        from operations.ticket_png import render_png, render_text, slip
        rough = [dict(country='AU', meeting='V7 Test', race=str(i+1), number=i+1,
                      horse=f'Research horse {i+1}', odds=10.0, qualification='STANDARD',
                      note='  (older price 9:00am)  · standard') for i in range(20)]
        board = combined({'V6': {'best_bets': [], 'roughies': []},
                          'V7': {'best_bets': [], 'roughies': rough}})
        self.assertEqual(len(board['roughies']), 20)
        now = datetime(2026, 12, 12, 0, tzinfo=timezone.utc)
        document = view('2026-12-12', board)
        self.assertEqual(len(slip(document, now, historical=True)[2][0][1]), 20)
        text = render_text(document, now, historical=True)
        self.assertEqual(text.count('Research horse'), 20)
        image = Image.open(BytesIO(render_png(document, now, historical=True)))
        self.assertEqual(image.format, 'PNG')
        self.assertGreater(image.height, Image.open(BytesIO(render_png(
            view('2026-12-12', dict(board, roughies=board['roughies'][:3])), now, historical=True))).height)

    def test_older_quote_can_qualify_only_for_daily_pre_jump_review(self):
        from datetime import datetime, timezone
        from operations.ruffies import audit
        t = '2026-12-12T01:00:00+00:00'
        now = datetime(2026, 12, 12, 1, 20, tzinfo=timezone.utc)
        race = dict(meeting='Test', race='2', captured_at=t, scheduled_start='2026-12-12T02:00:00Z',
                    data_completeness={'active_runners': 2})
        sample = [(1, 1.08, .88), (2, 10.0, .12)]
        rows = [dict(number=n, horse=f'Test {n}', odds=o, probability=p, bookmaker='TAB',
                     quote_timestamps=[t], quote_time_basis='PUNTERSEDGE_PROVIDER_OBSERVATION_NOT_BOOKMAKER_UPDATE')
                for n,o,p in sample]
        model = dict(status='SCORED', ranked_runners=rows, market_integrity={'warnings':['stale_price']})
        self.assertEqual(audit(race, model, 'V6', now)['rows'][0]['status'], 'DATA BLOCKED')
        retained = audit(race, model, 'V6', now, allow_older=True)['rows'][0]
        self.assertTrue(retained['research_candidate'])
        self.assertEqual(retained['price_observed_at'], t)
        self.assertFalse(retained['betting_authorised'])
        closed = dict(race, scheduled_start=now.isoformat())
        self.assertEqual(audit(closed, model, 'V6', now, allow_older=True)['rows'][0]['status'], 'DATA BLOCKED')
        rows[1]['quote_timestamps'] = []
        self.assertEqual(audit(race, model, 'V6', now, allow_older=True)['rows'][0]['status'], 'DATA BLOCKED')

    def test_twenty_distinct_qualifier_races_remain_indexed(self):
        from operations.race_index import entries, merge
        races = [dict(meeting='Test', race=str(i+1),
                      models={'V7': {'status': 'SCORED', 'roughies': [
                          {'number': str(i+1), 'horse': f'Test {i+1}', 'odds': 10.0}]}})
                 for i in range(20)]
        index = merge(None, entries({'date': '2026-12-12','races': races}, 'verified'), '2026-12-12')
        self.assertEqual(len(index['races']), 20)
        self.assertTrue(all(slot['assessments'][0]['roughies'] for slot in index['races'].values()))

    def test_combined_keeps_a_fourth_relaxed_research_tie(self):
        from operations.day_board import combined
        roughies = [dict(country='AU', meeting='Test', race=str(i+1), qualification='RELAXED',
                        ruffy_score=.01, note='') for i in range(4)]
        result = combined({'V6': {'best_bets': [], 'roughies': []},
                           'V7': {'best_bets': [], 'roughies': roughies}})
        self.assertEqual(len(result['roughies']), 4)
