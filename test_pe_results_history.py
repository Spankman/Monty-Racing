"""Dividend history downloader: budget, paging and storage (no network)."""
import gzip
import json
import unittest

from operations.acquire_pe_results_history import run


class Client:
    def __init__(self, per_day):
        self.per_day, self.calls = per_day, []

    def get(self, path, params):
        self.calls.append(params)
        n = self.per_day.get(params['date'], 0)
        start = params['offset']
        return [dict(race_id=f"{params['date']}-{i}") for i in range(start, min(n, start + 50))]


class History(unittest.TestCase):
    def test_pages_full_days_and_stops_at_budget(self):
        saved = {}
        client = Client({'2026-12-03': 60, '2026-12-02': 10, '2026-12-01': 5})
        out = run('2026-12-03', '2026-06-01', 6, client, saved.update, {}, pause=0)
        self.assertEqual(out['credits'], 6)                    # 2 pages for 3 Dec + 1 for 2 Dec
        self.assertEqual(out['days'], 2)
        self.assertEqual(out['next_day'], '2026-12-01')
        self.assertEqual(len(json.loads(gzip.decompress(saved['pe-results/2026-12-03.json.gz']))), 60)
        self.assertTrue(all(c['categories'] == 'horse' and c['country'] == 'AU' for c in client.calls))

    def test_error_keeps_completed_days(self):
        class Flaky(Client):
            def get(self, path, params):
                if params['date'] == '2026-12-02':
                    raise RuntimeError('PuntersEdge HTTP 429')
                return super().get(path, params)
        saved = {}
        out = run('2026-12-03', '2026-06-01', 100, Flaky({'2026-12-03': 5}), saved.update, {}, pause=0)
        self.assertEqual((out['days'], out['next_day']), (1, '2026-12-02'))
        self.assertIn('pe-results/2026-12-03.json.gz', saved)
        self.assertIn('429', json.loads(saved['pe-results/state.json'])['stopped'])


if __name__ == '__main__':
    unittest.main()
