"""Price tape and PuntersEdge results collectors: budget caps and private storage (mocked)."""
import gzip
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from operations import price_tape, acquire_pe_results


class FakeClient:
    def __init__(self, budget=40, **_):
        self.budget, self.reserved, self.calls = budget, 0, []

    def get(self, path, params=None, **_):
        cost = {'/v1/racing/next-to-go': 2, '/v1/racing/results': 2}.get(path, 0)
        if self.reserved + cost > self.budget:
            raise RuntimeError('budget')
        self.reserved += cost
        self.calls.append((path, params))
        if path == '/v1/racing/results':
            return [dict(venue='Doomben', race_number=n) for n in range(1, 9)]
        return [dict(race_id='r1')] if path != '/v1/racing/results/coverage' else dict(earliest='2025-05-28')


class Collectors(unittest.TestCase):
    def test_price_tape_respects_budget_and_commits_encrypted(self):
        import subprocess, tempfile
        from operations import quote_archive
        folder = tempfile.mkdtemp()
        key, cert = folder + '/k.pem', folder + '/c.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', key, '-out', cert,
                        '-days', '1', '-subj', '/CN=t'], capture_output=True, check=True)
        clock = [datetime(2026, 12, 5, 2, 0, tzinfo=timezone.utc)]
        commits = []
        with mock.patch('puntersedge_adapter.Client', FakeClient), \
                mock.patch.object(quote_archive, 'CERTIFICATE', cert), \
                mock.patch.object(price_tape, 'commit', lambda files, msg, token: commits.append(files)), \
                mock.patch('operations.metered.spent_today', return_value=0), \
                mock.patch.dict(os.environ, {'MONTY_PRIVATE_RESULTS_TOKEN': 't'}):
            price_tape.main(['--hours', '6', '--every', '15', '--budget', '10'],
                            sleep=lambda s: clock.__setitem__(0, clock[0] + timedelta(seconds=s)), now=lambda: clock[0])
        names = [k for f in commits for k in f]
        self.assertTrue(names and all(k.startswith('price-tape/2026-12-05/') and k.endswith('.json.gz.cms') for k in names))
        def decrypt(c):
            return subprocess.run(['openssl', 'cms', '-decrypt', '-inform', 'DER', '-inkey', key, '-recip', cert],
                                  input=c, capture_output=True, check=True).stdout
        for f in commits:
            for raw in f.values():
                self.assertNotEqual(raw[:2], b'\x1f\x8b')                     # not plain gzip
        reads = [r for f in commits for raw in f.values() for r in json.loads(gzip.decompress(decrypt(raw)))]
        self.assertEqual(len(reads), 5)                                  # 10 credits / 2 per read

    def test_price_tape_fail_closed_before_any_paid_read(self):
        commits, made = [], []
        class Counting(FakeClient):
            def __init__(self, *a, **k):
                made.append(1); super().__init__(*a, **k)
        for reason in ('encryption', 'expired'):
            with self.subTest(reason=reason), mock.patch('puntersedge_adapter.Client', Counting), \
                    mock.patch.object(price_tape, 'commit', lambda files, msg, token: commits.append(files)), \
                    mock.patch.dict(os.environ, {'MONTY_PRIVATE_RESULTS_TOKEN': 't'}):
                from operations import quote_archive
                patch = (mock.patch.object(quote_archive, 'encrypt', side_effect=FileNotFoundError('openssl'))
                         if reason == 'encryption' else
                         mock.patch.object(quote_archive, '_policy', return_value=dict(
                             permitted=True, reference='x', review_expires_at='2020-01-01T00:00:00Z')))
                with patch:
                    price_tape.main(['--hours', '1'], sleep=lambda s: None)
        self.assertEqual((commits, made), ([], []))                      # no storage, no client, no credits
        self.assertFalse(price_tape.flush([dict(read_at='2026-12-05T02:00:00+00:00', board=[])], 't',
                                          encrypt=mock.Mock(side_effect=OSError)))

    def test_results_stop_at_budget(self):
        commits = []
        with mock.patch('puntersedge_adapter.Client', FakeClient), \
                mock.patch.object(acquire_pe_results, 'commit', lambda files, msg, token: commits.append(files)), \
                mock.patch.object(acquire_pe_results, 'stored_days', lambda token: {'2026-12-03'}), \
                mock.patch.dict(os.environ, {'MONTY_PRIVATE_RESULTS_TOKEN': 't'}):
            acquire_pe_results.main(['--start', '2026-11-01', '--end', '2026-12-03', '--budget', '6'])
        self.assertFalse([k for f in commits for k in f if k.endswith('.json.gz')])   # never plaintext
        days = [k for f in commits for k in f if k.endswith('.json.gz.cms')]
        self.assertEqual(sorted(days), ['pe-results/2026-11-30.json.gz.cms', 'pe-results/2026-12-01.json.gz.cms',
                                        'pe-results/2026-12-02.json.gz.cms'])   # stored day skipped, 3 x 2 credits


if __name__ == '__main__':
    unittest.main()
