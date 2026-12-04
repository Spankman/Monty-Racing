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
    def test_price_tape_respects_budget_and_commits_privately(self):
        clock = [datetime(2026, 12, 5, 2, 0, tzinfo=timezone.utc)]
        commits = []
        with mock.patch('puntersedge_adapter.Client', FakeClient), \
                mock.patch.object(price_tape, 'commit', lambda files, msg, token: commits.append(files)), \
                mock.patch.dict(os.environ, {'MONTY_PRIVATE_RESULTS_TOKEN': 't'}):
            price_tape.main(['--hours', '6', '--every', '15', '--budget', '10'],
                            sleep=lambda s: clock.__setitem__(0, clock[0] + timedelta(seconds=s)), now=lambda: clock[0])
        reads = [r for files in commits for raw in files.values() for r in json.loads(gzip.decompress(raw))]
        self.assertEqual(len(reads), 5)                                  # 10 credits / 2 per read
        self.assertTrue(all(k.startswith('price-tape/2026-12-05/') for f in commits for k in f))

    def test_results_stop_at_budget(self):
        commits = []
        with mock.patch('puntersedge_adapter.Client', FakeClient), \
                mock.patch.object(acquire_pe_results, 'commit', lambda files, msg, token: commits.append(files)), \
                mock.patch.object(acquire_pe_results, 'stored_days', lambda token: {'2026-12-03'}), \
                mock.patch.dict(os.environ, {'MONTY_PRIVATE_RESULTS_TOKEN': 't'}):
            acquire_pe_results.main(['--start', '2026-11-01', '--end', '2026-12-03', '--budget', '6'])
        days = [k for f in commits for k in f if k.endswith('.json.gz')]
        self.assertEqual(sorted(days), ['pe-results/2026-11-30.json.gz', 'pe-results/2026-12-01.json.gz',
                                        'pe-results/2026-12-02.json.gz'])   # stored day skipped, 3 x 2 credits


if __name__ == '__main__':
    unittest.main()
