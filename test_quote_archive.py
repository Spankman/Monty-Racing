"""Quote archive keeps every book's quotes privately and never breaks delivery."""
import gzip
import json
import unittest

from operations import quote_archive
from test_coverage import Sink


BOARD = dict(read_at='2026-12-06T02:00:00Z', board=[dict(
    race_id='r1', venue='Doomben', race_number=5, start_time='2026-12-06T04:00:00Z', refresh_tier='live',
    runners=[dict(number=1, name='Alpha', bookmakers=[
        dict(key='pointsbetau', win_price=3.0, age_seconds=12, stale=False, source_url='https://x'),
        dict(key='tab', win_price=3.2, age_seconds=40, stale=False)])])])


class QuoteArchive(unittest.TestCase):
    def test_stores_all_books_privately(self):
        sink = Sink()
        out = quote_archive.store('2026-12-06', 'run1', snapshot=BOARD, sink=sink)
        self.assertEqual(out['status'], 'STORED')
        data = json.loads(gzip.decompress(sink.files['quotes/2026-12-06/run1.json.gz']))
        books = data['races'][0]['runners'][0]['books']
        self.assertEqual(set(books), {'pointsbetau', 'tab'})
        self.assertNotIn('source_url', books['pointsbetau'])

    def test_never_raises(self):
        class Broken(Sink):
            def commit(self, files, message=''):
                raise OSError('down')
        self.assertEqual(quote_archive.store('d', 'r', snapshot=BOARD, sink=Broken())['status'], 'QUOTE_ARCHIVE_UNAVAILABLE')
        self.assertEqual(quote_archive.store('d', 'r', snapshot=dict(board=[]), sink=Sink())['status'], 'NO_BOARD')


if __name__ == '__main__':
    unittest.main()
