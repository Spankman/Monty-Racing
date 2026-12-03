import json
import unittest
from unittest.mock import patch

from operations import acquire_betfair_monthly as bf


class BetfairMonthly(unittest.TestCase):
    def test_stores_found_months_records_missing_and_skips_stored(self):
        commits = []
        def get(url):
            return (200, b'a,b\n1,2\n') if '2026_10' in url or '2026_09' in url else (404, b'')
        with patch.object(bf, 'read_state', return_value=dict(stored=['2026-08'])), \
             patch.object(bf, 'commit_branch', side_effect=lambda f, m, t: commits.append(f)), \
             patch.object(bf.time, 'sleep'), patch.dict('os.environ', MONTY_PRIVATE_RESULTS_TOKEN='t'):
            bf.main(['--earliest', '2026-07-01'], get=get)
        names = [k for c in commits for k in c]
        self.assertIn('betfair/ANZ_Thoroughbreds_2026_10.csv.gz', names)
        self.assertFalse(any('2026_08' in n for n in names))
        state = json.loads(commits[-1]['betfair/state.json'])
        self.assertIn('2026-07', state['missing'])
        self.assertIn('2026-08', state['stored'])


if __name__ == '__main__':
    unittest.main()
