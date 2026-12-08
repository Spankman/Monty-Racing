import unittest
from operations.scorecard import settle_bet
from operations.scorecard_rollup import rollup


class PermanentScorecardTests(unittest.TestCase):
    def test_unknown_results_are_not_losses(self):
        race = dict(placings=[dict(number=1, position=1), dict(number=2, position=2)])
        self.assertEqual(settle_bet(race, 'WIN', [3])[0], 'UNSETTLED')
        self.assertEqual(settle_bet(race, 'WIN', [1])[0], 'UNSETTLED')
        self.assertEqual(settle_bet(race, 'QUINELLA BOXED', [1, 2])[0], 'HIT_NO_DIVIDEND')
        self.assertEqual(settle_bet(dict(placings=[dict(number=1, position=1),
                                                  dict(number=2, position=1)]),
                                    'WIN', [1])[0], 'UNSETTLED')

    def test_lifetime_separates_groups_and_excludes_unsettled_stake(self):
        win = dict(model='V6', source='overlay', kind='best', bet='WIN', odds=3,
                   qualification='STANDARD', outcome='WIN', stake=1, hypothetical_return=3)
        cards = {'2026-12-07': dict(date='2026-12-07', rows=[win]),
                 '2026-12-08': dict(date='2026-12-08', rows=[
                     dict(win, outcome='UNSETTLED', hypothetical_return=0),
                     dict(win, model='V7', bet='QUINELLA BOXED', outcome='HIT_NO_DIVIDEND')])}
        groups = rollup(cards)['groups']
        v6 = groups['lifetime | V6 | overlay | best | WIN | STANDARD']
        self.assertEqual((v6['selections'], v6['settled'], v6['unresolved'], v6['roi']), (2, 1, 1, 2))
        self.assertIn('weekly/2026-W50 | V7 | overlay | best | QUINELLA BOXED | STANDARD', groups)

    def test_archived_report_uses_no_api(self):
        import contextlib
        import io
        import json
        from pathlib import Path
        import tempfile
        from unittest.mock import patch

        from operations.scorecard import main

        with tempfile.TemporaryDirectory() as root, contextlib.redirect_stdout(io.StringIO()) as output:
            folder = Path(root) / 'scorecards'
            folder.mkdir()
            (folder / '2026-12-07.json').write_text(json.dumps(dict(date='2026-12-07', rows=[])))
            with patch('operations.scorecard.fetch_results', side_effect=AssertionError('provider called')):
                self.assertEqual(main([root, '--archived-report', 'json']), 0)
            self.assertEqual(json.loads(output.getvalue())['dates'], {'2026-12-07': 0})

    def test_late_cached_results_reconcile_without_provider(self):
        from hashlib import sha256
        import json
        from pathlib import Path
        import sys
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from operations.scorecard import main

        day = '2026-12-07'
        run = 'fixture'
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            run_path = root / 'runs' / day / run
            run_path.mkdir(parents=True)
            (root / 'scorecards').mkdir()
            cache = root / 'cached'
            cache.mkdir()
            forecast = b'{"races":[]}'
            (run_path / 'forecast.json').write_bytes(forecast)
            pick = dict(meeting='Test', race=1, primary_number=1, odds=3)
            receipt = dict(date=day, run_id=run, forecast_sha256=sha256(forecast).hexdigest(),
                           daily_best_bet_tracking={'V6': [pick]})
            (run_path / 'receipt.json').write_text(json.dumps(receipt))

            def snapshot(results):
                (cache / f'{day}.json').write_text(json.dumps(
                    dict(date=day, country='AU', source_reference='fixture', results=results)))

            sink = Mock()
            with patch.dict(sys.modules, {'operations.private_delivery': SimpleNamespace(Sink=lambda: sink)}), \
                 patch('operations.scorecard.fetch_results', side_effect=AssertionError('provider called')):
                snapshot([])
                self.assertEqual(main([str(root), '--cached-results', str(cache), '--rescore', day]), 0)
                first = sink.commit.call_args.args[0][f'scorecards/{day}.json']
                self.assertEqual(json.loads(first)['rows'][0]['outcome'], 'UNSETTLED')
                (root / 'scorecards' / f'{day}.json').write_bytes(first)
                snapshot([dict(country='AU', status='final', venue='Test', race_number=1,
                               placings=[dict(number=1, position=1, sp=3)])])
                self.assertEqual(main([str(root), '--cached-results', str(cache), '--rescore', day]), 0)
                second = sink.commit.call_args.args[0][f'scorecards/{day}.json']
                self.assertEqual(json.loads(second)['rows'][0]['hypothetical_return'], 3)
                (root / 'scorecards' / f'{day}.json').write_bytes(second)
                main([str(root), '--cached-results', str(cache), '--rescore', day])
                self.assertEqual(sink.commit.call_count, 2)

    def test_legacy_missing_engine_has_separate_totals(self):
        row = dict(source='overlay', kind='best', bet='WIN', odds=3,
                   qualification='STANDARD', outcome='WIN', stake=1, hypothetical_return=3)
        groups = rollup({'2026-12-07': dict(date='2026-12-07', rows=[row])})['groups']
        self.assertIn('lifetime | ENGINE_UNVERIFIED | overlay | best | WIN | STANDARD', groups)

    def test_legacy_receipt_match_is_unique_and_exact(self):
        import json
        from pathlib import Path
        import tempfile

        from operations.scorecard import attribute_legacy

        day = '2026-12-07'
        selection = dict(meeting='Test', race=1, number=7, odds=12)
        row = dict(run='one', source='overlay', kind='roughie', meeting='Test',
                   race='1', bet='WIN', numbers=[7], odds=12)
        receipt = dict(schema='monty.private-delivery-receipt.v1', date=day, run_id='one',
                       daily_roughie_tracking={'V6': [selection]})
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            path = root / 'runs' / day / 'one' / 'receipt.json'
            path.parent.mkdir(parents=True)
            for label, tracking in [('V6', {'V6': [selection]}),
                                    (None, {'V6': [selection], 'V7': [selection]}),
                                    (None, {'V6': [dict(selection, odds=19)]})]:
                path.write_text(json.dumps(dict(receipt, daily_roughie_tracking=tracking)))
                card = dict(date=day, rows=[dict(row)])
                attribute_legacy(card, root)
                self.assertEqual(card['rows'][0].get('model'), label)
