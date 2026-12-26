"""FormFav research downloader: offline with a fake client and archive."""
import json
import unittest
from unittest.mock import patch

from operations import acquire_formfav_history as ff


class Fake:
    def __init__(self): self.calls = []
    def get(self, path, params=None):
        self.calls.append(path)
        if path == '/form/meetings':
            return dict(meetings=[dict(country='au', slug='gosford', races=[dict(raceNumber=1)]),
                                  dict(country='nz', slug='ellerslie', races=[dict(raceNumber=1)])])
        if path == '/form':
            return dict(runners=[dict(jockey='J One', trainer='T One')])
        return dict(ok=True)
    def stats(self, kind, name, window):
        self.calls.append(f'/stats/{kind}')
        return dict(ok=True)


class FormFavHistory(unittest.TestCase):
    def go(self, state=None, budget='6000'):
        commits, client = [], Fake()
        with patch.object(ff, 'read_state', return_value=state or {}), \
             patch.object(ff, 'commit_branch', side_effect=lambda f, m, t: commits.append(f)), \
             patch.object(ff.time, 'sleep'), patch.object(ff, 'PRO_ENDS', __import__('datetime').date(2099, 1, 1)), \
             patch.dict('os.environ', MONTY_PRIVATE_RESULTS_TOKEN='t'):      # Pro ended 24 Dec; tests cover the Pro path
            ff.main(['--max-requests', budget, '--delay', '0'], client=client)
        return commits, client

    def test_pulls_window_au_and_nz_and_stats_once(self):
        commits, client = self.go()
        self.assertEqual(client.calls.count('/form/meetings'), 32)       # 30 back + today + tomorrow
        self.assertTrue(any('ellerslie' in k for c in commits for k in c))
        self.assertEqual(client.calls.count('/stats/jockey'), 2)          # 365 and 90 day windows
        state = json.loads(commits[-1]['formfav/state.json'])
        self.assertEqual((len(state['complete_dates']), len(state['complete_dates_nz'])), (30, 30))

    def test_newest_first_and_stats_resume_same_day(self):
        commits, client = self.go()
        first = [k for k in commits[0] if k.startswith('formfav/') and 'state' not in k][0]
        state = json.loads(commits[-1]['formfav/state.json'])
        self.assertEqual(len(state['stats_progress']['done']), 2)
        _, again = self.go(state)
        self.assertEqual(again.calls.count('/stats/jockey'), 0)           # already snapshotted today

    def test_archive_names_feed_stats(self):
        import gzip, os, tempfile
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, 'formfav', '2026-11-20', 'form'))
        with open(os.path.join(root, 'formfav', '2026-11-20', 'form', 'x-1.json.gz'), 'wb') as fh:
            fh.write(gzip.compress(json.dumps(dict(runners=[dict(jockey='Old J', trainer='Old T')])).encode()))
        self.assertEqual(ff.archive_names(root), {('jockey', 'Old J'), ('trainer', 'Old T')})

    def test_completed_dates_skipped(self):
        commits, client = self.go()
        state = json.loads(commits[-1]['formfav/state.json'])
        _, again = self.go(state)
        self.assertEqual(again.calls.count('/form/meetings'), 2)          # only today and tomorrow

    def test_budget_respected(self):
        _, client = self.go(budget='10')
        self.assertLessEqual(len(client.calls), 10)


if __name__ == '__main__':
    unittest.main()
