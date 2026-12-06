import json
from unittest import TestCase

from operations.publication_scorecard import digest, publication_scorecard


class PublicationTests(TestCase):
    def fixture(self):
        files, anchors = {}, []
        for i, runner, odds, minute in ((1, 1, 4, '03'), (2, 2, 3, '04')):
            run, day, commit = str(i), '2026-12-06', str(i) * 40
            base = f'runs/{day}/{run}/'
            forecast = dict(date=day, run_id=run, valid_until=f'{day}T00:06:00Z',
                            races=[dict(country='AU', meeting='Test', race=1,
                                        captured_at=f'{day}T00:02:00Z',
                                        price_observed_at=f'{day}T00:01:00Z',
                                        scheduled_start=f'{day}T00:10:00Z')])
            forecast_raw = json.dumps(forecast).encode()
            pick = dict(country='AU', meeting='Test', race=1, primary_number=runner,
                        selections=[dict(number=runner, odds=odds, horse='A', bookmaker='TAB')])
            receipt = dict(date=day, run_id=run, forecast_sha256=digest(forecast_raw),
                           daily_best_bet_tracking={'V6': [pick], 'V7': [pick]})
            receipt_raw = json.dumps(receipt).encode()
            files[commit, base + 'forecast.json'] = forecast_raw
            files[commit, base + 'receipt.json'] = receipt_raw
            anchors.append(dict(run=run, date=day, commit=commit, receipt_sha256=digest(receipt_raw),
                                published_at=f'{day}T00:{minute}:00Z'))
        return anchors, files

    def test_first_publication_and_compatible_closing_line(self):
        anchors, files = self.fixture()
        quote = dict(run='1', meeting='Test', race=1, number=1, horse='A', bookmaker='TAB',
                     basis='FINAL_PRE_JUMP_FIXED_WIN', status='VERIFIED_DEDUCTION_ADJUSTED',
                     adjusted_taken=3.6, odds=3.0, observed_at='2026-12-06T00:09:40Z',
                     actual_jump='2026-12-06T00:10:00Z')
        rows, groups = publication_scorecard(reversed(anchors), lambda *k: files[k], [], [quote])
        self.assertEqual([(r['model'], r['run'], r['numbers']) for r in rows],
                         [('V6', '1', [1]), ('V7', '1', [1])])
        self.assertAlmostEqual(groups['V6 | overlay | best | WIN | STANDARD']['closing_line']['mean_clv'], .2)
        rows, _ = publication_scorecard(anchors, lambda *k: files[k], [], [dict(quote, bookmaker='Other')])
        self.assertEqual(rows[0]['closing_line']['status'], 'MISSING_COMPATIBLE_CLOSE')

    def test_replaced_receipt_is_rejected(self):
        anchors, files = self.fixture()
        files['1' * 40, 'runs/2026-12-06/1/receipt.json'] += b' '
        with self.assertRaisesRegex(ValueError, 'receipt hash'):
            publication_scorecard(anchors, lambda *k: files[k], [])

    def test_expired_publication_is_excluded(self):
        anchors, files = self.fixture()
        anchors[0]['published_at'] = '2026-12-06T00:06:00Z'
        rows, _ = publication_scorecard(anchors, lambda *k: files[k], [])
        self.assertEqual({r['run'] for r in rows}, {'2'})
