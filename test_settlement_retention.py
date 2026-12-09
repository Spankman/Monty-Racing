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
