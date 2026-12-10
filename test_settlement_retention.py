import hashlib
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock

from operations.private_delivery import PublicationConflict, Sink, seal_publication
from operations.scorecard import cached_dates


class SettlementRetention(unittest.TestCase):
    def test_receipt_hashes_final_published_board(self):
        prefix = 'runs/2026-12-09/example/'
        receipt = prefix + 'receipt.json'
        files = {receipt: b'{"daily_selection_rule":"v1"}',
                 prefix + 'day-board.txt': b'version presented to owner',
                 'daily/2026-12-09/latest.json': b'mutable pointer'}
        index = {'receipt_path': receipt}
        seal_publication(files, index)
        record = json.loads(files[receipt])
        self.assertEqual(record['publication_scope'], 'daily_bundle')
        self.assertEqual(record['files'], {'day-board.txt': hashlib.sha256(
            files[prefix + 'day-board.txt']).hexdigest()})
        self.assertEqual(index['receipt_sha256'], hashlib.sha256(files[receipt]).hexdigest())

    def test_existing_receipt_at_pinned_head_cannot_be_overwritten(self):
        sink = Sink(token='synthetic', branch='private')
        sink.api = Mock(side_effect=[
            {'private': True}, {'sha': 'blob'},
            {'object': {'sha': 'head'}}, {'sha': 'existing-receipt'},
        ])
        receipt = 'runs/2026-12-09/example/receipt.json'
        with self.assertRaises(PublicationConflict):
            sink.commit({receipt: b'changed'}, original_receipt=receipt)
        sink.api.assert_called_with(f'contents/{receipt}?ref=head', optional=True)
        self.assertEqual(sink.api.call_count, 4)

    def test_cached_recovery_discovers_old_unscored_dates_and_skips_future(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            for name in ('2026-11-09.json', '2026-12-10.json', '2026-02-30.json', 'latest.json'):
                (folder / name).touch()
            self.assertEqual(list(cached_dates(folder, date(2026, 12, 9))), [date(2026, 11, 9)])


class FirstPublication(unittest.TestCase):
    def test_first_pick_immutable_and_later_revision_excluded(self):
        from datetime import datetime, timezone
        from operations.selection_register import register
        early = ('original', 'V7', 'overlay', 'best', {'meeting': 'Cairns', 'race': '1'},
                 'QUINELLA BOXED', [6, 1])
        late = ('revision', 'V7', 'overlay', 'best', early[4], 'TRIFECTA BOXED', [1, 6, 7])
        clock = lambda run: (datetime(2026, 12, 8, 1 if run == 'original' else 2,
                                     tzinfo=timezone.utc), 'test')
        race_key = lambda meeting, race: (meeting.lower(), race)
        ledger = register('2026-12-08', [late, early], clock, race_key)
        event = next(iter(ledger['entries'].values()))
        self.assertEqual(event['original']['run'], 'original')
        self.assertEqual(event['revisions'][0]['run'], 'revision')
        self.assertEqual(register('2026-12-08', [early, late], clock, race_key, ledger), ledger)

    def test_planner_scope_does_not_count_as_owner_scope(self):
        from operations.scorecard import score
        pick = {'meeting': 'Cairns', 'race': '1', 'primary_number': 2}
        rows, _ = score([('run', {'publication_origin': 'automatic_near_jump',
                                   'rendered_at': '2026-12-08T01:00:00+00:00'})],
                        [], individual=[('run', 'V6', 'best', pick)], ledger={'date': '2026-12-08'})
        self.assertEqual([row['source'] for row in rows], ['automatic_near_jump'])

    def test_dividend_fetch_budget_and_plan_gate(self):
        from datetime import datetime, timezone
        from operations.settlement_dividends import fetch_pending
        client = Mock()
        client.get.side_effect = [{'plan': 'plus', 'credits_remaining': 12002}, {'race_id': 'r1'}]
        rows = [{'date': '2026-12-08', 'meeting': 'AU', 'race': '1',
                 'outcome': 'HIT_NO_DIVIDEND', 'bet': 'QUINELLA BOXED'}] * 2
        now = datetime(2026, 12, 10, tzinfo=timezone.utc)
        ids = {('2026-12-08', 'AU', '1'): 'r1'}
        self.assertFalse(fetch_pending(client, rows, ids, now))
        self.assertEqual(client.get.call_count, 0)
        self.assertEqual(len(fetch_pending(client, rows, ids, now, credit_cap=2)), 1)
        self.assertEqual(client.get.call_count, 2)

    def test_cleanup_requires_duplicate_and_is_never_destructive(self):
        from operations.settlement_cleanup import manifest
        with tempfile.TemporaryDirectory() as root:
            archive = Path(root)
            (archive / 'settlement-working').mkdir()
            working = archive / 'settlement-working' / 'copy.tmp'
            working.write_bytes(b'verified')
            (archive / 'permanent').write_bytes(b'verified')
            hashes = {hashlib.sha256(b'verified').hexdigest(): 'permanent'}
            self.assertEqual(len(manifest(archive, date(2026, 12, 10), date(2026, 12, 16), hashes)), 1)
            self.assertFalse(manifest(archive, date(2026, 12, 10), date(2026, 12, 17), hashes))
            self.assertTrue(working.exists())
