from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from operations import weekly_live_report as reports


class WeeklyLiveTest(TestCase):
    day = date(2026, 12, 28)

    def test_ticket_cash_uses_tipped_and_place_returns_and_net_combo_stakes(self):
        rows = reports.tickets('''SWEET SPOT · $4–$10
Test R1 ↑ — 1. Sample $5.00 · WON · paid $4.80 tote (tipped $5.00)
BEST ROUGHIES · $10+
Test R2 — 4. Hidden (AT) $12.00 · LOST (10th)
Test R3 — 3. Sample $12.00 · 2nd · paid $2.10
    + 6. Sample · 1st
    QUINELLA! $17.00
BEST EXOTICS
Test R4 — Trifecta (6 × $1) · WON · paid $32.10
    1. Sample
    2. Sample
    3. Sample
BEST PLACE
Test R5 — 2. Sample $4.20 · 1st · paid $3.60 place · $22.50 win
Test R6 — 5. Sample $4.20 · 3rd · paid div due
''', self.day, pair_dividends=True)
        self.assertEqual([(b.section, b.stake, b.back, b.status) for b in rows], [
            ('Sweet Spot', 1., 5., 'win'), ('Roughies', 1., 0., 'loss'),
            ('Pair quinellas', 1., 17., 'win'), ('Best Exotics', 6., 32.1, 'win'),
            ('BEST PLACE', 1., 3.6, 'win'), ('BEST PLACE', 0., 0., 'pending')])

    def test_pending_and_void_do_not_count_as_losses(self):
        rows = [reports.Bet(self.day, 'Roughies', 'Test', n, (1,), state,
                           1. if state in ('loss', 'win') else 0., 5. if state == 'win' else 0.)
                for n, state in enumerate(('loss', 'void', 'loss', 'pending', 'loss', 'win'), 1)]
        result = reports.stats(rows)
        self.assertEqual((result['bets'], result['won'], result['longest'], result['pending'], result['void']),
                         (4, 1, 2, 1, 1))
        self.assertEqual(result['roi'], .25)

    def test_black_book_pre_policy_uses_verified_price_and_missing_result_stays_pending(self):
        def put(path, value):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            day = date(2026, 12, 27)
            put(root / 'slips' / f'{day}.json', {'runs': [{'black_book': [
                dict(meeting='Test', race='1', number=3, odds=6.5),
                dict(meeting='Test', race='2', number=5, odds=11.)]}]})
            field = dict(status='final', country='AU', venue='Test', race_number=1,
                         placings=[dict(number=3, position=1, sp=5.5)])
            results = reports.scorecard.index_results([field])
            rows, had_ticket = reports.day_bets(root, day, results)
            self.assertFalse(had_ticket)
            self.assertEqual([(row.status, row.back) for row in rows], [('win', 6.5), ('pending', 0.)])

    def test_v7_exact_forecast_and_single_paired_result(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            prefix = root / 'runs' / str(self.day) / 'test'
            prefix.mkdir(parents=True)
            race = dict(meeting='Test', race='1', country='AU', scheduled_start='2026-12-28T06:00:00Z',
                        captured_at='2026-12-28T04:00:00Z', price_observed_at='2026-12-28T04:00:00Z',
                        data_completeness={'active_runners': 3}, models={'V7': dict(status='SCORED',
                            ranked_runners=[dict(number=n, horse=f'Sample {n}', odds=float(n + 2)) for n in (1, 2, 3)],
                            v7_form_ledger=dict(status='APPLIED', without={'1': .5, '2': .3, '3': .2},
                                                with_factors={'1': .3, '2': .5, '3': .2}))})
            doc = dict(date=str(self.day), run_id='test', races=[race])
            raw = json.dumps(doc).encode()
            (prefix / 'forecast.json').write_bytes(raw)
            receipt = dict(date=str(self.day), run_id='test', publication_at='2026-12-28T04:10:00Z',
                           personal_owner_only=True, forecast_sha256=sha256(raw).hexdigest())
            receipt_path = prefix / 'receipt.json'
            receipt_path.write_text(json.dumps(receipt))
            official = dict(status='final', venue='Test', race_number=1, country='AU',
                            runners=[dict(number=n, name=f'Sample {n}', status='ran') for n in (1, 2, 3)],
                            placings=[dict(number=n, position=pos) for n, pos in ((1, 2), (2, 1), (3, 3))])
            results = reports.scorecard.index_results([official])
            pairs, pending = reports.v7_day(root, self.day, results)
            self.assertEqual((len(pairs), pending), (1, 0))
            self.assertEqual(pairs[0], [dict(won=False, top3=True, back=0.0), dict(won=True, top3=True, back=4.0)])
            self.assertEqual(reports.v7_day(root, self.day, {}), ([], 1))
            receipt_path.write_text(json.dumps(dict(receipt, publication_at=race['scheduled_start'])))
            self.assertEqual(reports.v7_day(root, self.day, results), ([], 0))

    def test_human_astra_vectors_are_scored_separately(self):
        """Owner 30 Dec: #929 with/without vectors get their own disagreement comparison."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            prefix = root / 'runs' / str(self.day) / 'test'
            prefix.mkdir(parents=True)
            race = dict(meeting='Test', race='1', country='AU', scheduled_start='2026-12-28T06:00:00Z',
                        captured_at='2026-12-28T04:00:00Z', price_observed_at='2026-12-28T04:00:00Z',
                        data_completeness={'active_runners': 3}, models={'V7': dict(status='SCORED',
                            ranked_runners=[dict(number=n, horse=f'Sample {n}', odds=float(n + 2)) for n in (1, 2, 3)],
                            v7_human_astra=dict(status='APPLIED', without={'1': .5, '2': .3, '3': .2},
                                                with_factors={'1': .2, '2': .3, '3': .5}))})
            raw = json.dumps(dict(date=str(self.day), run_id='test', races=[race])).encode()
            (prefix / 'forecast.json').write_bytes(raw)
            (prefix / 'receipt.json').write_text(json.dumps(dict(
                date=str(self.day), run_id='test', publication_at='2026-12-28T04:10:00Z',
                personal_owner_only=True, forecast_sha256=sha256(raw).hexdigest())))
            official = dict(status='final', venue='Test', race_number=1, country='AU',
                            runners=[dict(number=n, name=f'Sample {n}', status='ran') for n in (1, 2, 3)],
                            placings=[dict(number=n, position=pos) for n, pos in ((1, 3), (2, 2), (3, 1))])
            results = reports.scorecard.index_results([official])
            self.assertEqual(reports.v7_day(root, self.day, results), ([], 0))          # no #920 record
            pairs, pending = reports.v7_day(root, self.day, results, 'v7_human_astra')
            self.assertEqual((len(pairs), pending), (1, 0))
            self.assertEqual(pairs[0][1], dict(won=True, top3=True, back=5.0))
