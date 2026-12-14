import unittest
from io import BytesIO

from PIL import Image

from operations import results_ticket


def row(source, meeting, race, number, outcome, ret=0.0, arrow='→', odds=5.0):
    return dict(run='r1', model='V6', source=source, kind='best', meeting=meeting, race=str(race), bet='WIN',
                numbers=[number], odds=odds, outcome=outcome, stake=0.0 if outcome == 'VOID' else 1.0,
                hypothetical_return=ret, confidence_arrow=arrow)


def race(venue, number, order, *, win=None, places=None, nfs=()):
    straight = [dict(market='WIN', product='FIXED', number=order[0], amount=win)] if win else []
    straight += [dict(market='PLACE', product='TOTE', number=n, amount=a) for n, a in (places or {}).items()]
    return dict(country='AU', venue=venue, race_number=number, status='final', non_finishers=list(nfs),
                placings=[dict(number=n, position=i) for i, n in enumerate(order, 1)],
                dividends=dict(straight=straight))


class ResultsTicket(unittest.TestCase):
    def setUp(self):
        self.results = [race('Hobart', 8, [6, 2, 3, 4, 5, 7, 8, 9], win=5.2, places={6: 1.9, 2: 2.4, 3: 3.1}),
                        race('Bendigo', 6, [1, 10, 3, 4, 5, 6, 7, 8], win=3.0, places={1: 1.4, 10: 1.8}),
                        race('Moe', 5, [2, 3, 4, 5, 6, 1, 7, 8], win=4.0)]
        self.rows = [row('sweet_spot', 'Hobart', 8, 6, 'WIN', 5.2),
                     row('sweet_spot', 'Bendigo', 6, 10, 'LOSE'),
                     row('sweet_spot', 'Sunshine Coast', 7, 12, 'VOID'),
                     row('daily_roughie_win', 'Moe', 5, 1, 'LOSE', arrow='↓', odds=14.0),
                     row('daily_roughie_win', 'Nowra', 8, 3, 'UNSETTLED', arrow='↓', odds=12.0),
                     dict(row('market_favourite', 'Hobart', 8, 2, 'LOSE'), source='market_favourite')]
        self.horses = {(results_ticket.race_key('Hobart', 8), 6): 'Accusaient'}

    def test_won_placed_lost_scratched_pending(self):
        doc = results_ticket.build('2026-12-13', self.rows, self.results, horses=self.horses)
        sweet = dict(doc['sections'])['SWEET SPOT · $4–$10']
        rough = dict(doc['sections'])['BEST ROUGHIES · $10+']
        # Owner 15 Dec: meetings grouped and in order (by first start; name when no start is known).
        self.assertEqual([(p['result'], p['paid']) for p in sweet], [('2nd', '$1.80'), ('WON', '$5.00'), ('SCR', '—')])
        self.assertEqual(sweet[1]['selection'], '6. Accusaient')
        self.assertEqual([(p['result'], p['paid']) for p in rough], [('LOST (6th)', '—'), ('NO RESULT YET', '—')])
        self.assertFalse(doc['settled'])
        self.assertIn('1 won · 1 placed · from 4', doc['summary'])
        self.assertIn('$3 bet · $5.00 back · +$2.00', doc['summary'])      # 3 settled at $1 (pending and SCR excluded); Hobart won at TAB $5.00

    def test_text_and_png(self):
        doc = results_ticket.build('2026-12-13', self.rows[:2], self.results[:2])
        self.assertTrue(doc['settled'])
        text = results_ticket.text(doc)
        self.assertIn('RESULTS TICKET', text)
        self.assertIn('Hobart R8 → — #6 $5.00 · WON · paid $5.00', text)
        with Image.open(BytesIO(results_ticket.png(doc))) as image:
            self.assertEqual(image.width, 960)
            self.assertEqual(image.info['Monty-master-sha256'],
                             '869edf57280ab071c42b7abee44c8fc9267ab71f793b9722787ead1a60076125')

    def test_small_field_pays_two_places_and_single_races_excluded(self):
        small = race('Moe', 1, [4, 1, 2, 3, 5, 6], win=3.0)
        rows = [row('daily_roughie_win', 'Moe', 1, 2, 'LOSE', arrow='↓'),
                row('daily_roughie_win', 'Moe', 1, 1, 'LOSE', arrow='↓'),
                dict(row('individual_win', 'Moe', 1, 4, 'WIN', 3.0), source='individual_win')]
        doc = results_ticket.build('2026-12-13', rows, [small])
        self.assertEqual([p['result'] for p in doc['sections'][0][1]], ['LOST (3rd)', '2nd'])
        self.assertEqual(len(doc['sections']), 1)     # owner 11:38: no single-race selections on the ticket


class TicketFixes(unittest.TestCase):
    def test_duplicate_publications_show_once_and_short_placings_still_pay_three(self):
        top3 = dict(country='AU', venue='Hobart', race_number=8, status='final', non_finishers=[],
                    placings=[dict(number=4, position=1), dict(number=2, position=2), dict(number=6, position=3)],
                    dividends={})
        rows = [dict(row('sweet_spot', 'Hobart', 8, 6, 'UNSETTLED'), run='old'),
                dict(row('sweet_spot', 'Hobart', 8, 6, 'LOSE'), run='new')]
        doc = results_ticket.build('2026-12-13', rows, [top3])
        picks = doc['sections'][0][1]
        self.assertEqual(len(picks), 1)
        self.assertEqual(picks[0]['result'], '3rd')


class UnplacedIsLost(unittest.TestCase):
    def test_starter_missing_from_placegetters_is_a_loss_but_scratched_is_void(self):
        from operations.scorecard import settle_bet
        race = dict(status='final', scratched=[9], placings=[dict(number=4, position=1, win_price=3.0),
                                                             dict(number=2, position=2), dict(number=6, position=3)])
        self.assertEqual(settle_bet(race, 'WIN', [7]), ('LOSE', 1.0, 0.0))
        self.assertEqual(settle_bet(race, 'WIN', [9])[0], 'VOID')
        self.assertEqual(settle_bet(dict(race, placings=[]), 'WIN', [7])[0], 'UNSETTLED')   # no winner yet


class ResultsCommand(unittest.TestCase):
    def test_rs_parses_and_is_addressed_to_monty(self):
        from monty_operations import command
        from operations import transport
        for title in ('RS', 'rs', 'Result slip', 'RESULTS SLIP', 'results ticket'):
            req = command(title, '2026-12-13')
            self.assertEqual((req['command'], req['view'], req['date']), ('RS', 'results', '2026-12-13'))
            self.assertTrue(transport.addressed_to_monty(dict(title=title, user=dict(login='Spankman'))))

    def test_worker_dispatches_scorecard_once_without_capture(self):
        from unittest.mock import patch
        from operations import worker
        calls, posts = [], []
        api = lambda endpoint, method='GET', body=None: calls.append((endpoint, method, body))
        report = lambda issue, phase, body: posts.append((issue, phase, body)) or {'id': 1}
        with patch('operations.issue_delivery.find', return_value=None):
            worker.deliver_results_request(dict(command='RS', date='2026-12-13'), 725, api=api, report=report)
        self.assertEqual(calls, [('actions/workflows/monty-scorecard.yml/dispatches', 'POST',
                                  dict(ref='main', inputs=dict(rescore='2026-12-13', results_issue='725')))])
        self.assertEqual(posts[0][:2], (725, 'terminal'))
        calls.clear()
        with patch('operations.issue_delivery.find', return_value={'id': 9}):
            worker.deliver_results_request(dict(command='RS', date='2026-12-13'), 725, api=api, report=report)
        self.assertEqual(calls, [])


if __name__ == '__main__':
    unittest.main()


class AbandonedLabel(unittest.TestCase):
    def test_abandoned_meeting_says_abandoned_not_scr(self):
        # Owner 14 Dec: Armidale was abandoned; the ticket said SCR.
        gone = dict(race('Armidale', 2, []), status='abandoned')
        doc = results_ticket.build('2026-12-14', [row('daily_roughie_win', 'Armidale', 2, 10, 'VOID'),
                                                  row('daily_roughie_win', 'Orange', 4, 1, 'VOID')],
                                   [gone, race('Orange', 4, [2, 3, 4])])
        self.assertEqual([p['result'] for _, picks in doc['sections'] for p in picks], ['ABANDONED', 'SCR'])
        self.assertIn('from 0 · $0 bet', doc['summary'])
