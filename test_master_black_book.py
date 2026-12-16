import unittest
from datetime import datetime, timedelta, timezone

from operations.black_book import (SCHEMA, apply_results, check_field, edit_horse, parse_command,
                                   render_master, from_nominations)


class MasterBlackBookTests(unittest.TestCase):
    def setUp(self):
        self.doc = dict(schema=SCHEMA, horses=[])
        edit_horse(self.doc, 'ADD', 'Bred ’em All', 'first', source='owner', added_on='2026-12-10',
                   canonical_id='verified-horse')
        self.horse = self.doc['horses'][0]

    def run_result(self, d, *, excused=False, unsuitable=False, clear=False, verified=True):
        result = dict(canonical_horse_id='verified-horse', race_identity=['AU', 'Test', str(d)],
                      actual_start=f'2026-12-{d}T01:00:00+00:00', source_reference='official',
                      result_verified=True, decision_field_verified=True, black_book_subsequent_verified=True,
                      position=5, placed=False, settled_win_odds=4.5, settlement_price_verified=True,
                      assessment=dict(verified=verified, against_original_reason=True, suitable_conditions=not unsuitable,
                                      unlucky_or_interference=excused, early_removal_verified=clear,
                                      disappointing=True, reason='Matched official evidence'))
        return apply_results(self.doc, [result])

    def test_two_review_three_remove_and_history_kept(self):
        self.run_result(11)
        self.run_result(12, excused=True)
        self.run_result(13)
        self.assertEqual(self.horse['tracking_status'], 'UNDER_REVIEW')
        self.run_result(14, unsuitable=True)
        self.assertTrue(self.horse['active'])
        self.run_result(15)
        self.assertEqual(self.horse['tracking_status'], 'REMOVED')
        self.assertEqual(len(self.horse['subsequent_results']), 5)
        self.assertNotIn('Bred ’em All', render_master(self.doc, 'TODAY', '2026-12-15'))
        self.assertIn('Matched official evidence', render_master(self.doc, 'RESULTS'))
        self.assertIn('-100.0%', render_master(self.doc, 'RESULTS'))
        edit_horse(self.doc, 'ADD', "bred 'em all", 'reinstate', source='owner', added_on='2026-12-15')
        self.assertTrue(self.horse['active'])
        self.assertEqual(len(self.doc['horses']), 1)
        self.assertEqual(len(self.horse['history']), 3)

    def test_clear_early_removal_and_unknown_not_penalised(self):
        self.run_result(11, verified=False)
        self.assertTrue(self.horse['active'])
        self.run_result(12, clear=True)
        self.assertFalse(self.horse['active'])
        from_nominations(self.doc, [dict(horse="Bred 'em All", nomination_id='new',
                                        canonical_horse_id='verified-horse', recorded_at='2026-12-14')])
        self.assertFalse(self.horse['active'])

    def test_read_commands_and_idempotent_private_edits(self):
        self.assertEqual(parse_command('bBk ToDay'), ('TODAY', None))
        self.assertEqual(parse_command("bbk REMOVE Bred 'em All"), ('REMOVE', "Bred 'em All"))
        self.assertIsNone(parse_command('BBK ADD'))
        self.assertFalse(edit_horse(self.doc, 'ADD', 'Bred em All', 'first', source='duplicate'))
        self.assertEqual(len(self.doc['horses']), 1)

    def test_next_start_matches_exact_identity_without_bet_recommendation(self):
        runner = dict(horse='Bred em All', canonical_horse_id='verified-horse', horse_identity_verified=False, odds=12)
        f = dict(date='2026-12-15', run_id='capture', races=[dict(meeting='Test', race='4', country='NZ',
                 scheduled_start='2026-12-15T03:00:00Z', models={'V6': {'ranked_runners': [runner]}})])
        now = datetime(2026,12,15,1,tzinfo=timezone.utc)
        self.assertEqual(check_field(self.doc, f, now), 0)
        runner['horse_identity_verified'] = True
        self.assertEqual(check_field(self.doc, f, now), 1)
        self.assertEqual(check_field(self.doc, f, now), 0)
        self.assertIn('Test R4', render_master(self.doc, 'TODAY', '2026-12-15', now=now))
        f['captured_at'] = (now + timedelta(minutes=1)).isoformat()
        runner['scratched'] = True
        self.assertEqual(check_field(self.doc, f, now + timedelta(minutes=1)), 1)
        self.assertIsNone(self.horse['next_start'])
        runner['scratched'] = False
        f['captured_at'] = now.isoformat()
        self.assertEqual(check_field(self.doc, f, now + timedelta(minutes=2)), 0)
        self.assertNotIn('Test R4', render_master(self.doc, 'TODAY', '2026-12-15', now=now))

    def test_only_runs_inside_active_intervals_count(self):
        self.assertEqual(self.run_result('09'), 0)
        self.run_result(11)
        self.run_result(12)
        self.assertEqual(self.horse['tracking_status'], 'UNDER_REVIEW')
        edit_horse(self.doc, 'REMOVE', 'Bred em All', 'pause', source='owner',
                   added_on='2026-12-13', recorded_at='2026-12-12T16:00:00Z')
        self.assertEqual(self.run_result(13), 0)
        edit_horse(self.doc, 'ADD', 'Bred em All', 'resume', source='owner',
                   added_on='2026-12-14', recorded_at='2026-12-14T00:30:00Z')
        self.assertIsNone(self.horse['next_start'])
        self.assertEqual(self.run_result(14), 1)
        self.assertEqual(self.horse['disappointing_streak'], 1)
        self.assertEqual(len(self.horse['subsequent_results']), 3)
        self.assertEqual(self.run_result(12), 0)


    def test_morning_notification_uses_retained_hash_and_private_view(self):
        import hashlib
        import json
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch
        from operations import black_book_commands

        class Archive:
            branch = 'test'
            head = 'a' * 40

            def __init__(self, document):
                self.files = {'black-book/master.json': json.dumps(document).encode()}

            def api(self, endpoint):
                return {'object': {'sha': self.head}}

            def read(self, path, *, ref=None):
                return self.files.get(path)

            def commit(self, files, *, expected_head=None, **kwargs):
                if expected_head is not None:
                    assert expected_head == self.head
                self.files.update(files)
                return self.head

        sink = Archive(self.doc)
        race = dict(meeting='Test', race='4', country='AU', scheduled_start='2026-12-15T23:00:00Z',
                    models={'V6': {'ranked_runners': [dict(canonical_horse_id='verified-horse',
                        horse_identity_verified=True, odds=12)]}})
        forecast = json.dumps(dict(date='2026-12-15', run_id='capture', races=[race])).encode()
        sink.files['runs/2026-12-15/capture/forecast.json'] = forecast
        sink.files['daily/2026-12-15/latest.json'] = json.dumps(dict(run_id='capture',
            forecast_sha256=hashlib.sha256(forecast).hexdigest())).encode()
        call = []
        now = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)
        with patch.dict(sys.modules, {'operations.issue_delivery': SimpleNamespace()}):
            self.assertEqual(black_book_commands.morning(sink, '2026-12-15', 123,
                                                        lambda *args: call.append(args), now=now), 1)
        self.assertEqual(call[0][0:2], (123, 'black-book-morning-2026-12-15'))
        with patch.dict(sys.modules, {'operations.issue_delivery': SimpleNamespace()}):
            black_book_commands.morning(sink, '2026-12-15', report=lambda *args: call.append(args), now=now)
        self.assertEqual(call[1][0], 260)
        self.assertNotIn('Bred', call[0][2])
        self.assertIn('Test R4', sink.files['black-book/views/morning-2026-12-15.md'].decode())
        sink.files['runs/2026-12-15/capture/forecast.json'] += b' '
        with self.assertRaisesRegex(ValueError, 'forecast hash mismatch'):
            black_book_commands.morning(sink, '2026-12-15', 123)

    def test_nightly_verified_results_and_repeat_replay(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock
        from operations.black_book import MASTER, nightly

        archive = Mock(branch='test')
        files = {MASTER: json.dumps(self.doc).encode()}
        archive.api.return_value = {'object': {'sha': 'a' * 40}}
        archive.read.side_effect = lambda path, **kwargs: files.get(path)
        archive.commit.side_effect = lambda changes, **kwargs: files.update(changes)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            evidence = root / 'black-book'
            evidence.mkdir()
            rows = [dict(canonical_horse_id='verified-horse', race_identity=['AU', 'Test', str(i)],
                         actual_start=f'2026-12-12T0{i}:00:00Z', source_reference='official',
                         result_verified=True, decision_field_verified=True,
                         black_book_subsequent_verified=True, position=position, placed=position == 1,
                         settled_win_odds=4.5, settlement_price_verified=True)
                    for i, position in enumerate((1, 5), start=1)]
            (evidence / '2026-12-12-verified-starts.json').write_text(json.dumps(
                dict(date='2026-12-12', starts=rows)))
            doc = nightly(archive, root)
            self.assertEqual(len(doc['horses'][0]['subsequent_results']), 2)
            summary = render_master(doc, 'RESULTS')
            self.assertIn('125.0%', summary)
            self.assertEqual(summary.count('50.0%'), 2)
            self.assertEqual(nightly(archive, root), doc)
            archive.commit.assert_called_once()
