"""Provider-free contracts for the 13 December publication policy."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
import unittest

from monty_operations import command, projection
from operations import day_board, private_delivery
from operations.day_board_rebuild import rebuild
from operations.scorecard import score
from operations.scorecard_simple import build, render
from test_day_board import ro
from test_day_board_rebuild import FakeSink
import test_private_delivery


def sample():
    fixture = test_private_delivery.PrivateDeliveryTests()
    fixture.setUp()
    fixture.now = datetime(2026, 12, 13, 0, 10, tzinfo=timezone.utc)
    fixture.f.update(date='2026-12-13', captured_at=fixture.now.isoformat(),
                     valid_until=(fixture.now + timedelta(minutes=5)).isoformat())
    fixture.f['races'][0].update(captured_at=fixture.now.isoformat(),
                                 scheduled_start=(fixture.now + timedelta(hours=1)).isoformat())
    return fixture


class WinStrategy(unittest.TestCase):
    def test_scheduled_default_is_rma_from_cutover_day(self):
        from unittest.mock import patch
        from zoneinfo import ZoneInfo
        from operations.worker import work_items

        brisbane = ZoneInfo('Australia/Brisbane')
        with patch.dict('os.environ', {'OPERATIONS_COMMAND': '', 'OPERATIONS_DATE': ''}):
            for day, expected in ((12, 'RM6'), (13, 'RMA')):
                clock = datetime(2026, 12, day, 8, 10, tzinfo=brisbane)
                [(issue, request)] = list(work_items('daily', None, clock, 'test'))
                self.assertIsNone(issue)
                self.assertEqual(request['command'], expected)

    def test_roughie_minimum_not_a_cap(self):
        for count in (0, 1, 2, 3, 5, 10, 20):
            with self.subTest(standard=count):
                standard = [ro('East', i + 1, .50 - i / 100, q='STANDARD') for i in range(count)]
                relaxed = [ro('West', i + 1, .90 - i / 100) for i in range(5)]
                picks = day_board.strategy_roughies(standard + relaxed, [])
                self.assertEqual(sum(r['qualification'] == 'STANDARD' for r in picks), count)
                self.assertEqual(len(picks), max(3, count))
                self.assertEqual(picks, sorted(picks, key=lambda r: -r['ruffy_score']))

    def test_roughies_exclude_sweet_spot_and_retain_cutoff_ties(self):
        rows = [ro('East', 1, .6, q='STANDARD'), ro('East', 2, .5, q='STANDARD'),
                ro('East', 2, .9, number='6'), ro('East', 3, .7, odds=9.99),
                ro('West', 1, .3), ro('West', 2, .2), ro('West', 3, .20001)]
        picks = day_board.strategy_roughies(rows, [dict(meeting='East', race='1')])
        self.assertEqual([(r['meeting'], r['race'], r['number']) for r in picks],
                         [('East', '2', '5'), ('West', '1', '5'), ('West', '3', '5'), ('West', '2', '5')])

    def test_sweet_spot_uses_only_frozen_top_runner_and_ties(self):
        fixture = sample()
        races = [fixture.complete_best_bet_race(i, 'Track', [.5,.3,.2], odds)
                 for i, odds in enumerate(([3,6,9], [4,5,10], [6,7,12], [7,9,12], [10,11,12]), 1)]
        races[0]['models']['V6']['best_bets'] = [races[0]['models']['V6']['ranked_runners'][1]]
        f = dict(fixture.f, races=races)
        pool = day_board.pool_document(f, fixture.now)
        runs = [dict(run_id=f['run_id'], captured_at=f['captured_at'], pool=pool)]
        board = day_board.board(runs, fixture.now)
        self.assertEqual([r['race'] for r in board['sweet_spot']], ['2','3','4','5'])
        self.assertTrue(all(r['primary_number'] == '1' for r in board['sweet_spot']))

    def test_confidence_arrows_in_copy_and_rendered_png_glyphs(self):
        from unittest.mock import patch
        from PIL import Image, ImageDraw
        from operations.ticket_png import render_png, render_text
        from operations.win_strategy import CONFIDENCE_LEGEND

        standard = ro('East', 1, .6, q='STANDARD')
        positive = dict(ro('West', 2, .3), numerical_expected_value=.1)
        negative = dict(ro('South', 3, .2), numerical_expected_value=-.1)
        zero = ro('Central', 4, .1)
        sweet = [dict(row, selections=[row]) for row in (standard, positive)]
        view = dict(date='2026-12-13', races=[], daily_ruffies=[standard, positive, negative, zero],
                    sweet_spot=sweet, win_strategy=True)
        now = sample().now
        copy = render_text(view, now, historical=True)
        expected = ('R1  WIN  East ↑', 'R2  WIN  West →', 'R3  WIN  South ↓', 'R4  WIN  Central')
        for label in (*expected, CONFIDENCE_LEGEND):
            self.assertIn(label + '\n', copy)
        self.assertEqual(copy.count(expected[0]), 2)
        self.assertEqual(copy.count(expected[1]), 2)
        self.assertNotIn('LOWER CONFIDENCE', copy)
        self.assertNotIn('· relaxed', copy)
        draw_text = ImageDraw.ImageDraw.text
        labels = {}

        def record(canvas, xy, text, *args, **kwargs):
            labels[text] = kwargs.get('font')
            return draw_text(canvas, xy, text, *args, **kwargs)

        with patch.object(ImageDraw.ImageDraw, 'text', record):
            png = render_png(view, now, historical=True)
        # Owner 13 Dec 09:40: table slip; each arrow is drawn on its own and the legend sits in the footer.
        for label in ('East R1', 'West R2', 'South R3', 'Central R4', '↑', '→', '↓'):
            self.assertIn(label, labels)
        legend = next(text for text in labels if text.startswith(CONFIDENCE_LEGEND))
        for label, arrows in (('↑', '↑'), ('→', '→'), ('↓', '↓'), (legend, '↑→↓')):
            font = labels[label]
            missing = bytes(font.getmask('\U0010ffff'))
            for arrow in arrows:
                mask = font.getmask(arrow)
                self.assertIsNotNone(mask.getbbox())
                self.assertNotEqual(bytes(mask), missing)
        with Image.open(BytesIO(png)) as image:
            self.assertEqual(image.format, 'PNG')
            self.assertEqual(image.width, 960)
            self.assertEqual(image.info['Monty-master-sha256'],
                             '869edf57280ab071c42b7abee44c8fc9267ab71f793b9722787ead1a60076125')

    def test_rma_reply_uses_published_v6_count_not_inventory_status(self):
        from unittest.mock import patch
        from operations.issue_delivery import result_body
        request = command('RMA', '2026-12-13')
        private = dict(repository='test/archive', ref='test', receipt_path='receipt.json',
                       receipt_sha256='hash', commit='commit', day_board={'v6': {'races': 42}},
                       board_sha256={'day-board.txt': 'hash'},
                       tickets={'day-board.png': 'board.png', 'day-board.txt': 'board.txt'})
        forecast = dict(date=request['date'], status='COMPLETE', run_id='x', private_delivery=private,
                        coverage_register={'assessed': 0, 'identified': 60})
        index = dict(request_status='COMPLETED', workflow_url='test', receipt_sha256='hash')
        with patch('operations.issue_delivery.projection', return_value={'races': []}):
            reply = result_body(request, forecast, {'forecast_sha256': 'hash'}, index)
        self.assertIn('42 races assessed by V6 for this slip', reply)
        self.assertNotIn('0 of 60', reply)

    def test_rebuild_and_readback_files_use_same_win_only_board(self):
        from PIL import Image
        fixture = sample()
        f = dict(fixture.f, races=[fixture.complete_best_bet_race(i, 'North', [.5,.3,.2], [5,8,12])
                                   for i in range(1, 5)])
        day = f['date']
        prefix = f'runs/{day}/{f["run_id"]}/'
        sink = FakeSink({})
        files, index = private_delivery.bundle(f, fixture.now)
        private_delivery.day_board(f, files, index, sink, fixture.now)
        raw = files[prefix + 'day-board.txt']
        self.assertIn(b'SWEET SPOT & ROUGHIES', raw)
        # Owner 13 Dec 09:13: no preamble on the slip; legend and capture time only (coverage stays in the reply).
        self.assertIn('↑ stronger · → standard · ↓ weaker · prices '.encode(), raw)
        self.assertNotIn(b'Market-led', raw)
        self.assertNotIn(b'races assessed by V6', raw)
        self.assertEqual(raw.count('↑ stronger'.encode()), 1)
        self.assertEqual(raw.count(b'#1 Synthetic 1'), 4)
        self.assertNotIn(b'BEST BET', raw)
        self.assertNotIn(b'QUINELLA', raw)
        self.assertEqual(sha256(raw).hexdigest(), index['board_sha256']['day-board.txt'])
        with Image.open(BytesIO(files[index['tickets']['day-board.png']])) as image:
            self.assertEqual(image.width, 960)
            self.assertEqual(image.info['Monty-master-sha256'],
                             '869edf57280ab071c42b7abee44c8fc9267ab71f793b9722787ead1a60076125')
        sink.commit({**files, f'daily/{day}/latest.json': json.dumps(index).encode()})
        summary = rebuild(day, sink=sink, now=fixture.now)
        self.assertIn(b'SWEET SPOT & ROUGHIES', sink.files[summary['path'] + 'day-board.txt'])
        self.assertIn(b'BEST BETS',
                      sink.files[summary['path'] + 'traditional-best-bets.txt'])

        pointer = f'daily/{day}/latest.json'
        original = sink.files[pointer]
        commits = list(sink.commits)
        sink.files[index['forecast_path']] += b' '
        self.assertIsNone(rebuild(day, sink=sink, now=fixture.now))
        self.assertEqual(sink.files[pointer], original)
        self.assertEqual(sink.commits, commits)

    def test_deferred_rma_retrieval_checks_pinned_copy_hash(self):
        from operations.client import retrieve, retrieve_combined_private
        raw = b'MONTY RACING - SWEET SPOT & ROUGHIES'
        request = command('RMA', '2026-12-13')
        index = dict(request_status='COMPLETED', status='RECOVERY_DEFERRED', request=request,
                     private_rebuilt_board=dict(path='runs/2026-12-13/rebuild-20261212T221000Z/',
                                                commit='a' * 40, ticket_sha256={'day-board.txt': sha256(raw).hexdigest()}))
        result = retrieve(index, req=request)
        returned = retrieve_combined_private(result, reader=lambda path, commit: raw)
        self.assertEqual(returned['combined_ticket'], raw.decode())
        self.assertEqual(retrieve_combined_private(result, reader=lambda path, commit: b'changed')['delivery_status'],
                         'PRIVATE_COMBINED_READ_FAILED')

    def test_scoped_output_defaults_to_win_and_explicit_keeps_original_legs(self):
        fixture = sample()
        race = fixture.complete_best_bet_race(2, 'North', [.5,.3,.15,.05], [2,3,3.5,7])
        race['single_race_assessment'] = True
        f = dict(fixture.f, races=[race])
        for text, bet, legs in [('North 2', 'WIN', 1), ('EXOTICS North 2', 'FIRST FOUR BOXED', 4),
                                ('EXOTICS RM7 North 2', 'FIRST FOUR BOXED', 4)]:
            req = command(text, f['date'])
            view = projection(f, req, fixture.now)
            self.assertEqual(view['races'][0]['result']['progression_bet_type'], bet)
            self.assertEqual(len(view['races'][0]['result']['ordered_selections']), legs)

    def test_reused_forecast_gets_explicit_slip_without_new_capture_or_daily_pointer(self):
        import base64
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from operations.race_publications import individual_picks

        class ReuseSink(FakeSink):
            def api(self, path, optional=False):
                if path.startswith('contents/') and '?ref=' in path:
                    key = path.removeprefix('contents/').split('?', 1)[0]
                    return {'content': base64.b64encode(self.files[key]).decode()}
                return super().api(path, optional)

        fixture = sample()
        race = fixture.complete_best_bet_race(2, 'North', [.5,.3,.15,.05], [2,3,3.5,7])
        race['single_race_assessment'] = True
        f = dict(fixture.f, races=[race], request_scope={'command': 'RM6 NORTH 2', 'meeting': 'North', 'race': '2'})
        files, pointer = private_delivery.bundle(f, fixture.now)
        pointer['commit'] = 'a' * 40
        sink = ReuseSink(files)
        requested = command('EXOTICS North 2', f['date'])
        published = private_delivery.publish_reused_race(pointer, requested, 123, fixture.now, sink=sink)
        self.assertEqual(published['run_id'], f['run_id'] + '-reuse-123')
        self.assertNotIn(f"daily/{f['date']}/latest.json", sink.files)
        copy = sink.files[published['tickets']['combined-assessments.txt']]
        self.assertIn(b'REQUESTED EXOTICS', copy)
        self.assertIn(b'R2  FF', copy)
        with TemporaryDirectory() as folder:
            path = Path(folder)
            (path / 'combined-assessments.txt').write_bytes(copy)
            receipt = json.loads(sink.files[published['receipt_path']])
            forecast = json.loads(sink.files[published['forecast_path']])
            picks = list(individual_picks(path, forecast, receipt['files'], publication_at=receipt['publication_at']))
        self.assertEqual(len(picks), 1)
        self.assertEqual(picks[0][2]['_scorecard_source'], 'explicit_exotic')
        self.assertEqual(picks[0][2]['assessment_type'], 'FIRST FOUR BOXED')

    def test_scorecard_preserves_history_and_separates_first_publications(self):
        first = dict(meeting='North', race='1', primary_number='1', _scorecard_source='individual_win',
                     _published_at='2026-12-13T00:11:00+00:00')
        revision = dict(first, primary_number='2', _published_at='2026-12-13T00:12:00+00:00')
        exotic = dict(first, _scorecard_source='explicit_exotic', assessment_type='QUINELLA BOXED',
                      selections=[{'number': 1}, {'number': 2}])
        rows, _ = score([], [], individual=[('b','V6','best',revision),('a','V6','best',first),
                                            ('c','V6','best',exotic)],
                        sweet=[('d', first)], roughies=[('d',dict(meeting='West',race='1',number='5'))])
        self.assertEqual([row['source'] for row in rows],
                         ['individual_win','explicit_exotic','sweet_spot','daily_roughie_win'])
        self.assertEqual(rows[0]['numbers'], [1])
        cards = build({'2026-12-13': {'rows': rows}})
        for span in ('daily/2026-12-13','weekly/2026-W50','monthly/2026-12','yearly/2026','lifetime'):
            self.assertTrue(cards['periods'][span]['explicit_exotic']['V6'])

    def test_confidence_scorecard_split_starts_at_cutover_and_preserves_settlement(self):
        standard = dict(model='V6', source='daily_roughie_win', kind='roughie', bet='WIN',
                        outcome='WIN', qualification='STANDARD', stake=1, hypothetical_return=12)
        positive = dict(standard, outcome='LOSE', qualification='RELAXED', hypothetical_return=0,
                        numerical_expected_value=.1)
        negative = dict(positive, numerical_expected_value=-.1)
        unknown = dict(positive, numerical_expected_value=None)
        sweet_standard = dict(standard, source='sweet_spot', kind='best')
        sweet_other = dict(sweet_standard, qualification='RELAXED')
        legacy = dict(positive, source='overlay')
        dates = {'2026-12-12': {'rows': [legacy, positive, sweet_other]},
                 '2026-12-13': {'rows': [standard, positive, negative, unknown, sweet_standard, sweet_other]}}
        original = json.dumps(dates, sort_keys=True)
        simple = build(dates)
        before = simple['periods']['daily/2026-12-12']
        self.assertFalse(before['daily_roughie_win_standard'])
        self.assertFalse(before['sweet_spot_standard'])
        self.assertEqual(before['daily']['V6']['rows']['roughies']['settled'], 1)
        for period in ('daily/2026-12-13', 'weekly/2026-W50', 'monthly/2026-12', 'yearly/2026', 'lifetime'):
            with self.subTest(period=period):
                cards = simple['periods'][period]
                for key, winners, roi in (('stronger', 1, 11), ('standard', 0, -1), ('weaker', 0, -1)):
                    card = cards[f'daily_roughie_win_{key}']['V6']
                    roughies = card['rows']['roughies']
                    self.assertEqual((roughies['selections'], roughies['settled'], roughies['winners']),
                                     (1, 1, winners))
                    self.assertEqual(card['win']['roi'], roi)
                for key in ('stronger', 'standard'):
                    self.assertEqual(cards[f'sweet_spot_{key}']['V6']['rows']['best_bets']['selections'], 1)
        self.assertEqual(simple['periods']['daily/2026-12-13']['daily_roughie_win']['V6']['rows']['roughies']['selections'], 1)
        self.assertIn('Daily roughies · ↑ stronger', render(simple))
        self.assertIn('Daily roughies · ↓ weaker', render(simple))
        self.assertEqual(json.dumps(dates, sort_keys=True), original)

    def test_existing_cutover_card_uses_only_hash_matched_first_publication_ev(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from operations.scorecard import confidence_rollup_cards

        day = '2026-12-13'
        pick = dict(meeting='North', race='1', number='5', qualification='RELAXED', numerical_expected_value=.1)
        row = dict(run='run1', meeting='North', race='1', numbers=[5], source='daily_roughie_win',
                   qualification='RELAXED', model='V6', outcome='LOSE')
        ledger = json.dumps(dict(schema='monty.daily-roughies-ledger.v1', date=day, run_id='run1',
                                 picks=[pick])).encode()
        cards = {day: dict(rows=[row], receipt_hashes={'daily-roughies-ledger': sha256(ledger).hexdigest()})}
        with TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'daily-roughies' / f'{day}.json'
            path.parent.mkdir()
            path.write_bytes(ledger)
            enriched = confidence_rollup_cards(cards, root)[day]['rows'][0]
            self.assertEqual(enriched['confidence_arrow'], '→')
            self.assertEqual(enriched['outcome'], 'LOSE')
            self.assertNotIn('confidence_arrow', row)
            path.write_bytes(ledger + b' ')
            self.assertEqual(confidence_rollup_cards(cards, root), cards)

    def test_minimum_three_uses_traced_odds_floor_and_frozen_probability(self):
        from operations.daily_best_bets import pick_daily_sweet_spot
        rows = [dict(country='AU', meeting='Test', race=str(i), odds=odds, probability=probability)
                for i, (odds, probability) in enumerate(
                    [(4, .18), (3.90, .21), (3.70, .25), (3.70, .22), (3.60, .70), (10.01, .99)], 1)]
        picks = pick_daily_sweet_spot(rows)
        self.assertEqual([r['race'] for r in picks], ['3', '4', '2', '1'])
        self.assertEqual({r['sweet_spot_floor'] for r in picks}, {3.70})
        self.assertEqual([r['sweet_spot_odds_tier'] for r in picks], ['RELAXED'] * 3 + ['STANDARD'])
        standards = [dict(row, odds=10 if i else 4) for i, row in enumerate(rows[:5])]
        self.assertEqual(len(pick_daily_sweet_spot(standards)), 5)
        self.assertTrue(all(r['sweet_spot_odds_tier'] == 'STANDARD' for r in pick_daily_sweet_spot(standards)))
        self.assertEqual(len(pick_daily_sweet_spot(rows[:1])), 1)

    def test_new_sections_and_relaxed_floor_match_copy_and_png(self):
        from operations.ticket_png import render_png, render_text, win_rows
        from PIL import Image
        fixture = sample()
        row = dict(ro('East', 1, .3), sweet_spot_odds_tier='RELAXED', sweet_spot_floor=3.4,
                   selections=[dict(number=7, horse='Fixture', odds=3.4)], note='(8:27 price)')
        view = dict(date='2026-12-14', races=[], sweet_spot=[row], daily_ruffies=[], win_strategy=True,
                    sweet_spot_minimum_three=True)
        copy = render_text(view, fixture.now, historical=True)
        self.assertIn('Lower expectation ($3.40 floor)', copy)
        self.assertIn('8:27 price', copy)
        self.assertIn('may be expired', copy)
        self.assertIn('ROUGHIES', copy)
        self.assertIn('No eligible selections', copy)
        sections = win_rows(view, fixture.now, historical=True)
        self.assertEqual(len(sections), 2)
        self.assertIn('Lower expectation ($3.40 floor)', sections[0][1][0]['note'])
        with Image.open(BytesIO(render_png(view, fixture.now, historical=True))) as image:
            image.verify()

    def test_standard_and_relaxed_sweet_spot_settle_separately(self):
        from unittest.mock import patch
        pick = dict(meeting='East', race='1', primary_number='7', odds=4.5, sweet_spot_odds_tier='STANDARD')
        with patch('operations.scorecard.settle_bet', side_effect=[('WIN', 1, 4.5), ('LOSE', 1, 0)]):
            rows, _ = score([], [], sweet=[('run', pick), ('run', dict(pick, race='2', odds=3.4,
                                                                      sweet_spot_odds_tier='RELAXED'))],
                            day='2026-12-14')
        self.assertEqual([r['sweet_spot_odds_tier'] for r in rows], ['STANDARD', 'RELAXED'])
        cards = build({'2026-12-14': {'rows': rows}})['periods']['lifetime']
        self.assertEqual(cards['sweet_spot_odds_standard']['V6']['win']['roi'], 3.5)
        self.assertEqual(cards['sweet_spot_odds_relaxed']['V6']['win']['roi'], -1)
