"""Krok research downloader: offline, mocked provider and archive."""
import gzip
import json
import unittest
from datetime import date
from unittest.mock import patch

from operations import acquire_krok_history as krok
from krok_client import ProviderError


class KrokHistory(unittest.TestCase):
    def run_with(self, responder, state=None, max_calls=50):
        commits = []
        with patch.object(krok, 'get', side_effect=responder), \
             patch.object(krok, 'read_state', return_value=state or {}), \
             patch.object(krok, 'commit_branch', side_effect=lambda f, m, t: commits.append(f)), \
             patch.object(krok.time, 'sleep'), \
             patch.object(krok, 'PLAN_ENDS', date(2099, 1, 1)), \
             patch.dict('os.environ', KROK_API_KEY='k', MONTY_PRIVATE_RESULTS_TOKEN='t'):
            krok.main(['--max-calls', str(max_calls), '--delay', '0'])
        return commits

    @staticmethod
    def responder(path, params, key):
        if path.endswith('/meetings'):
            return dict(success=True, data=[dict(venue='Scone', country='AU', type='T', races=[dict(number=1), dict(number=2)]),
                                            dict(venue='Ellerslie', country='NZ', type='T', races=[dict(number=1)])])
        return dict(success=True, data=[])

    def test_backfills_dates_and_skips_nz(self):
        commits = self.run_with(self.responder, dict(next_date='2026-12-02'), max_calls=8)
        first = commits[0]
        self.assertIn('krok/2026-12-02/results.json.gz.cms', first)
        self.assertIn('krok/2026-12-02/form/2026-12-02_scone_T_1.json.gz.cms', first)
        self.assertFalse(any('ellerslie' in name for name in first))
        state = json.loads(first['krok/state.json'])
        self.assertEqual(state['next_date'], '2026-12-01')

    def test_rate_limit_saves_progress_and_resumes_same_date(self):
        calls = []
        def limited(path, params, key):
            calls.append(path)
            if len(calls) == 3:
                raise ProviderError(429, '60')
            return self.responder(path, params, key)
        commits = self.run_with(limited, dict(next_date='2026-12-02'))
        state = json.loads(commits[-1]['krok/state.json'])
        self.assertEqual((state['next_date'], state['partial_date']), ('2026-12-02', '2026-12-02'))
        self.assertEqual(len(commits), 1)

    def test_timeout_and_503_keep_progress_without_skipping_race(self):
        for failure in (TimeoutError('read timed out'), ProviderError(503)):
            calls = []
            def flaky(path, params, key):
                calls.append(path)
                if len(calls) == 4:  # second form call
                    raise failure
                return self.responder(path, params, key)
            commits = self.run_with(flaky, dict(next_date='2026-12-02'))
            state = json.loads(commits[-1]['krok/state.json'])
            self.assertEqual(state['partial_date'], '2026-12-02')
            self.assertEqual(state['partial_races'], ['2026-12-02_scone_T_1'])  # race 2 retried next run
            out = json.loads(commits[-1][[k for k in commits[-1] if 'manifest' in k][0]])
            self.assertEqual(len(commits), 1)

    def test_no_raw_content_printed(self):
        with patch('builtins.print') as printed:
            self.run_with(self.responder, dict(next_date='2026-12-02'), max_calls=4)
        self.assertNotIn('Scone', ' '.join(str(c) for c in printed.call_args_list))


    def test_race_failing_every_run_is_skipped_after_three_strikes(self):
        def poisoned(path, params, key):
            if params.get('race_id') == '2026-12-02_scone_T_1':
                raise ProviderError(503)
            return self.responder(path, params, key)
        state = dict(next_date='2026-12-02')
        for run in range(3):
            commits = self.run_with(poisoned, state)
            state = json.loads(commits[-1]['krok/state.json'])
        self.assertLess(state['next_date'], '2026-12-02')              # moved past the poisoned day
        self.assertNotIn('2026-12-02_scone_T_1', state['strikes'])
        manifest = next(json.loads(v) for k, v in commits[0].items() if 'manifest' in k)
        self.assertIn('repeated_server_error', json.dumps(manifest))

if __name__ == '__main__':
    unittest.main()
