from datetime import date
from hashlib import sha256
import json
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from operations import form_ledger as ledger


class FormLedgerTest(unittest.TestCase):
    day = '2026-12-20'
    start = '2026-12-20T05:00:00Z'
    seen = '2026-12-20T00:00:00Z'

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.runner = dict(number=4, horse='Synthetic Runner', probability=.3, odds=4,
                           quote_timestamps=[self.seen])
        self.race = dict(country='AU', meeting='Synthetic Park', race=2, captured_at=self.seen,
                         scheduled_start=self.start, provider_distance_m=1200, provider_race_class='BM 70',
                         models={'V6': dict(status='SCORED', ranked_runners=[self.runner])})
        self.form_path = f'pe-form-cache/{self.day}/test.json'
        self.witnesses = {self.form_path: ledger.clock(self.seen)}

    def put(self, path, doc):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(doc).encode()
        path.write_bytes(raw)
        return raw

    def forecast(self, published=None, correct=True):
        run = 'synthetic'
        base = f'runs/{self.day}/{run}/'
        raw = self.put(base + 'forecast.json', dict(date=self.day, run_id=run,
                       generated_at=self.seen, races=[self.race]))
        self.put(base + 'receipt.json', dict(date=self.day, run_id=run,
                 forecast_sha256=sha256(raw).hexdigest() if correct else 'incorrect',
                 publication_at=published or self.seen))

    def form(self, last='2026-12-15'):
        self.put(self.form_path, dict(meeting_date=self.day, venue='Synthetic Park',
                 race_number=2, start_time=self.start, form_as_at=self.start, track_condition='Good 4',
                 runners=[dict(number=4, name=self.runner['horse'], barrier=5, horse_ref='test-horse',
                               last_start_date=last,
                               runs=[dict(date=last, status='ran', position=2, margin=1.2,
                                          race_class='BM 65', distance_m=1100,
                                          track_condition='Soft 5', last_600m_s=34.9)])]))

    def results(self, name=None):
        self.put(f'results-history/{self.day}.json', dict(date=self.day,
                 saved_at='2026-12-20T09:00:00Z', results=[dict(status='final', country='AU',
                 venue='Synthetic Park', race_number=2, runners=[dict(number=4, name=name or self.runner['horse'],
                 position=2, status='ran', margin=0.5, sp=5)], dividends=dict(straight=[
                 dict(number=4, name=self.runner['horse'], product='MIDDIV', market='PLC', amount=2.1)]))]))

    def build(self):
        return ledger.build_day(self.root, self.root, self.day, self.witnesses)

    def test_forecast_identity_hash_and_pre_start_required(self):
        self.forecast(correct=False)
        self.assertEqual(self.build()[1]['unverified_forecasts'], 1)
        self.forecast(published=self.start)
        self.assertEqual(self.build()[1]['unverified_pre_race_assessments'], 1)
        self.forecast()
        row, = self.build()[0]
        self.assertEqual((row['v6_rank'], row['market_rank'], row['implied_probability']), (1, 1, .25))
        self.assertNotIn('v7_rank', row)

    def test_form_requires_cache_witness_and_only_earlier_unsealed_starts(self):
        self.forecast()
        self.form()
        row, = self.build()[0]
        self.assertEqual((row['distance_change_m'], row['class_change'], row['wet_places']), (100, 5, 1))
        self.assertEqual(row['last5_margins'], [1.2])
        self.form(last=self.day)
        self.assertNotIn('form_source', self.build()[0][0])
        self.form(last='2026-10-31')
        self.assertNotIn('form_source', self.build()[0][0])
        self.witnesses[self.form_path] = ledger.clock(self.start)
        self.assertNotIn('today_source', self.build()[0][0])

    def test_git_cache_witness_does_not_inherit_old_blob_time(self):
        def git(*args, when='2026-12-19T23:00:00Z'):
            subprocess.run(['git', '-C', str(self.root), *args], check=True, capture_output=True,
                           env=dict(os.environ, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when))

        git('init', '-q')
        git('config', 'user.name', 'Synthetic')
        git('config', 'user.email', 'synthetic@example.invalid')
        git('commit', '--allow-empty', '-qm', 'base')
        self.form()
        git('add', self.form_path)
        git('commit', '-qm', 'first cache')
        day = date.fromisoformat(self.day)
        self.assertEqual(ledger.form_witnesses(self.root, day)[self.form_path],
                         ledger.clock('2026-12-19T23:00:00Z'))
        self.form(last='2026-12-13')
        git('add', self.form_path)
        git('commit', '-qm', 'replaced cache', when=self.start)
        self.assertEqual(ledger.form_witnesses(self.root, day)[self.form_path], ledger.clock(self.start))

    def test_tips_slips_and_outcome_use_separate_clocks(self):
        self.forecast()
        identity = dict(self.runner, date=self.day, meeting='Synthetic Park', race=2)
        early = '2026-12-19T23:45:00Z'
        self.put(f'feeds/{self.day}/sample/tips.json', dict(rows=[
            dict(identity, source='early', published_at=early, captured_at=early),
            dict(identity, source='late', published_at=early, captured_at=self.seen),
            dict(identity, source='unwitnessed', published_at=early)]))
        self.put(f'slips/{self.day}.json', dict(runs=[
            dict(published_at=self.seen, best_exotics=[dict(identity, legs=[self.runner])]),
            dict(published_at=self.start, roughies=[identity])]))
        self.results()
        row, = self.build()[0]
        self.assertEqual(row['tip_sources'], ['early'])
        self.assertTrue(row['exotic_leg'])
        self.assertNotIn('roughie', row)
        self.assertEqual((row['finish_position'], row['tote_plc']), (2, 2.1))
        self.results('A Different Horse')
        self.assertNotIn('outcome_source', self.build()[0][0])

    def test_deterministic_day_replacement_and_pending_revisit(self):
        self.forecast()
        other_day = date(2026, 12, 21)
        day = date.fromisoformat(self.day)
        with patch.object(ledger, 'form_witnesses', return_value=self.witnesses):
            first = ledger.update(self.root, self.root, day, day, write=True)
            repeated = ledger.update(self.root, self.root, day, day)
            self.assertEqual(first, repeated)
            self.results()
            ledger.update(self.root, self.root, other_day, other_day, write=True)
            row, = ledger.read_rows(self.root / 'ledger/2026-12.csv.gz')
            self.assertEqual(row['finish_position'], '2')
            (self.root / f'results-history/{self.day}.json').unlink()
            ledger.update(self.root, self.root, day, day, write=True)
            self.assertEqual(ledger.read_rows(self.root / 'ledger/2026-12.csv.gz')[0], row)
            (self.root / f'runs/{self.day}/synthetic/forecast.json').unlink()
            with self.assertRaisesRegex(ValueError, 'incomplete_replacement'):
                ledger.update(self.root, self.root, day, day, write=True)
        with self.assertRaises(ValueError):
            ledger.update(self.root, self.root, date(2026, 10, 31), day)


if __name__ == '__main__':
    unittest.main()
