"""Quote summaries: private price-tape store, permission gate, zero provider calls, de-duplication,
mirror families, missing-data flags, background start."""
import gzip
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

from operations import quote_archive
from test_coverage import Sink


def board(price=3.0):
    return dict(read_at='2026-12-06T02:00:00Z', board=[dict(
        race_id='r1', venue='Doomben', race_number=5, start_time='2026-12-06T04:00:00Z', refresh_tier='live', scratchings=[3],
        runners=[dict(number=1, name='Alpha', bookmakers=[
                     dict(key='pointsbetau', win_price=price, age_seconds=12, stale=False, source_url='https://x'),
                     dict(key='ladbrokes_au', win_price=3.1, age_seconds=20, stale=False),
                     dict(key='tab', win_price=3.2, age_seconds=40, stale=False)]),
                 dict(number=2, name='Beta', bookmakers=[
                     dict(key='pointsbetau', win_price=2.0, age_seconds=12, stale=False),
                     dict(key='ladbrokes_au', win_price=2.1, age_seconds=500, stale=True)]),
                 dict(number=3, name='Gamma', bookmakers=[])])])


def test_keypair(folder):
    key, cert = os.path.join(folder, 'k.pem'), os.path.join(folder, 'c.pem')
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', key, '-out', cert,
                    '-days', '1', '-subj', '/CN=monty-test'], capture_output=True, check=True)
    return key, cert


def decrypt(cipher, key, cert):
    out = subprocess.run(['openssl', 'cms', '-decrypt', '-inform', 'DER', '-inkey', key, '-recip', cert],
                         input=cipher, capture_output=True, check=True)
    return json.loads(gzip.decompress(out.stdout))


class QuoteArchive(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.key, self.cert = test_keypair(self.tmp.name)
        patcher = mock.patch.object(quote_archive, 'CERTIFICATE', self.cert)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def stored(self, sink, run):
        return decrypt(sink.files[f'price-tape/2026-12-06/ops-{run}.json.gz.cms'], self.key, self.cert)

    def test_summary_content(self):
        s = quote_archive.summarize(board())
        race = s['races'][0]
        self.assertEqual(race['books_complete_fresh'], ['pointsbetau'])          # tab missing #2, ladbrokes stale on #2
        self.assertEqual(race['families']['ladbrokes_au'], 'entain')
        beta = race['runners'][1]
        self.assertEqual(beta['missing_books'], ['tab'])
        self.assertTrue(race['runners'][2]['scratched'])
        self.assertNotIn('source_url', race['runners'][0]['books']['pointsbetau'])

    def test_stores_on_price_tape_path_with_policy_and_dedupes(self):
        sink = Sink()
        self.assertEqual(quote_archive.store('2026-12-06', 'run1', snapshot=board(), sink=sink)['status'], 'STORED')
        self.assertFalse(any(k.endswith('.json.gz') for k in sink.files))   # no plaintext copy
        data = self.stored(sink, 'run1')
        self.assertEqual(data['retention_policy'], quote_archive.POLICY_REFERENCE)
        self.assertTrue(data['review_expires_at'])
        self.assertEqual(quote_archive.store('2026-12-06', 'run2', snapshot=board(), sink=sink)['status'], 'DUPLICATE_SKIPPED')
        self.assertNotIn('price-tape/2026-12-06/ops-run2.json.gz.cms', sink.files)
        self.assertEqual(quote_archive.store('2026-12-06', 'run3', snapshot=board(3.5), sink=sink)['status'], 'STORED')

    def test_blocked_without_permission(self):
        with mock.patch.object(quote_archive, '_policy', return_value=dict(permitted=False)):
            self.assertEqual(quote_archive.store('d', 'r', snapshot=board(), sink=Sink())['status'], 'BLOCKED')

    def test_ciphertext_is_not_plaintext_and_fail_closed(self):
        sink = Sink()
        quote_archive.store('2026-12-06', 'run1', snapshot=board(), sink=sink)
        cipher = sink.files['price-tape/2026-12-06/ops-run1.json.gz.cms']
        self.assertNotIn(b'Doomben', cipher)
        self.assertNotIn(b'pointsbetau', gzip.decompress(cipher) if cipher[:2] == b'\x1f\x8b' else cipher)
        with mock.patch.object(quote_archive, 'encrypt', side_effect=FileNotFoundError('openssl')):
            out = quote_archive.store('2026-12-06', 'run9', snapshot=board(4.0), sink=sink)
        self.assertEqual(out['status'], 'BLOCKED')
        self.assertFalse(any('run9' in k for k in sink.files))

    def test_missing_permission_fields_block(self):
        with mock.patch.object(quote_archive, '_policy', return_value=dict(permitted=True, reference=None, review_expires_at=None)):
            self.assertEqual(quote_archive.store('d', 'r', snapshot=board(), sink=Sink())['status'], 'BLOCKED')

    def test_permission_review_expiry_enforced(self):
        from datetime import datetime, timezone
        late = datetime(2027, 7, 1, tzinfo=timezone.utc)
        out = quote_archive.store('2027-07-01', 'r', snapshot=board(), sink=Sink(), now=late)
        self.assertEqual(out['status'], 'BLOCKED')
        self.assertIn('review expired', out['reason'])

    def test_retention_review_dry_run_and_owner_gate(self):
        import os
        from datetime import datetime, timezone

        class Listing(Sink):
            deleted = None

            def api(self, path, method='GET', body=None, optional=False):
                if path.startswith('contents/price-tape?'):
                    return [dict(name='2015-01-01'), dict(name='2026-12-06'), dict(name='notes')]
                if '2015-01-01' in path:
                    return [dict(name='ops-a.json.gz'), dict(name='0839.json.gz')]
                return [dict(name='ops-b.json.gz')]

            def commit(self, files, deletions=(), message='', retries=5):
                Listing.deleted = list(deletions)
        now = datetime(2026, 12, 6, 3, 0, tzinfo=timezone.utc)
        out = quote_archive.retention_review(Listing(), now)
        self.assertEqual((out['deleted'], out['applied']), (['price-tape/2015-01-01/ops-a.json.gz'], False))
        out = quote_archive.retention_review(Listing(), now, apply=True)
        self.assertFalse(out['applied'])                         # no owner approval in the environment
        with mock.patch.dict(os.environ, QUOTE_DELETION_OWNER_APPROVED='yes'):
            out = quote_archive.retention_review(Listing(), now, apply=True)
        self.assertTrue(out['applied'])
        self.assertEqual(Listing.deleted, ['price-tape/2015-01-01/ops-a.json.gz'])   # price-tape research reads untouched

    def test_zero_provider_calls(self):
        import puntersedge_adapter
        with mock.patch.object(puntersedge_adapter.Client, 'get', side_effect=AssertionError('provider called')), \
                mock.patch('urllib.request.urlopen', side_effect=AssertionError('network called')):
            self.assertEqual(quote_archive.store('2026-12-06', 'r', snapshot=board(), sink=Sink())['status'], 'STORED')

    def test_background_start_and_never_raises(self):
        class Broken(Sink):
            def commit(self, files, message=''):
                raise OSError('down')
        finish = quote_archive.start('d', 'r', snapshot=board(), sink=Broken())
        self.assertEqual(finish()['status'], 'QUOTE_ARCHIVE_UNAVAILABLE')
        self.assertEqual(quote_archive.store('d', 'r', snapshot=dict(board=[]), sink=Sink())['status'], 'NO_BOARD')


if __name__ == '__main__':
    unittest.main()
