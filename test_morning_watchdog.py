import json
import unittest
from test_deferred_board import DeferredBoardTests  # existing day-board CI
from datetime import datetime, timezone

from operations.morning_watchdog import decide, restore_pointer


class MorningWatchdogTests(unittest.TestCase):
    date = '2026-12-11'
    run_id = '42-1-daily'
    at = datetime(2026, 12, 10, 22, 10, tzinfo=timezone.utc)

    def readers(self, *, public=None, private=None):
        docs = {key: json.dumps(value).encode() for key, value in (private or {}).items()}
        return (public or {}).get, docs.get

    def test_utc_rollover_and_late_schedule(self):
        self.assertEqual(decide(self.at, *self.readers()), ('ACQUIRE_ONCE', None))
        late = self.at.replace(day=11, hour=10)
        self.assertEqual(decide(late, *self.readers()), ('OUTSIDE_MORNING_WINDOW', None))

    def test_reserved_attempt_suppresses_new_capture(self):
        read = self.readers(public={f'morning/{self.date}.json': {'status': 'ATTEMPT_RESERVED'}})
        self.assertEqual(decide(self.at, *read), ('EXISTING_ATTEMPT_REQUIRES_RECOVERY', None))

    def bundle(self, *, pointer=True, meeting=None):
        from hashlib import sha256
        prefix = f'runs/{self.date}/{self.run_id}/'
        forecast = dict(schema='monty.operations.v1', date=self.date, run_id=self.run_id,
                        status='COMPLETED', request_scope={'meeting': meeting})
        digest = lambda obj: sha256(json.dumps(obj).encode()).hexdigest()
        receipt = dict(schema='monty.private-delivery-receipt.v1', date=self.date, run_id=self.run_id,
                       status=forecast['status'], forecast_sha256=digest(forecast),
                       files={'forecast.json': digest(forecast)})
        files = {prefix+'forecast.json': forecast, prefix+'receipt.json': receipt}
        if pointer:
            files[f'daily/{self.date}/latest.json'] = dict(date=self.date, run_id=self.run_id,
                       status=forecast['status'], receipt_sha256=digest(receipt), forecast_sha256=digest(forecast),
                       receipt_path=prefix+'receipt.json', forecast_path=prefix+'forecast.json')
        return files

    def test_completed_capture_recovers_index_without_acquisition(self):
        self.assertEqual(decide(self.at, *self.readers(private=self.bundle())),
                         ('REPAIR_EXISTING_PUBLICATION', self.run_id))

    def test_prior_scoped_capture_leaves_the_daily_rma_due(self):
        files = self.bundle(meeting='Wyong')
        self.assertEqual(decide(self.at, *self.readers(private=files)), ('ACQUIRE_ONCE', None))

    def test_published_daily_board_is_reused(self):
        prefix = f'runs/{self.date}/{self.run_id}/'
        files = self.bundle()
        files.update({prefix+'day-board.txt': 'Board', f'index/{self.date}.json': {1: 2},
                      f'early/{self.date}.json': {1: 2}, f'coverage/{self.date}.json': {1: 2}})
        self.assertEqual(decide(self.at, *self.readers(private=files)), ('PRIVATE_BOARD_PRESENT', self.run_id))

    def test_claim_restores_pointer_once(self):
        from unittest.mock import Mock
        files = self.bundle(pointer=False)
        archive = {name: json.dumps(value).encode() for name, value in files.items()}
        for directory in ('index', 'early', 'coverage'):
            archive[f'{directory}/{self.date}.json'] = b'{}'
        claim = {f'morning/{self.date}.json': dict(date=self.date, run_id=self.run_id)}
        self.assertEqual(decide(self.at, claim.get, archive.get), ('RESTORE_PRIVATE_POINTER', self.run_id))
        sink = Mock(read=archive.get)
        sink.commit.side_effect = lambda entries, **kwargs: archive.update(entries)
        self.assertTrue(restore_pointer(self.date, self.run_id, sink))
        self.assertFalse(restore_pointer(self.date, self.run_id, sink))
        self.assertEqual(decide(self.at, claim.get, archive.get), ('PRIVATE_RUN_PRESENT', self.run_id))
        self.assertEqual(sink.commit.call_args.kwargs['create_only'], (f'daily/{self.date}/latest.json',))
        self.assertEqual(sink.commit.call_count, 1)

    def test_existing_pointer_never_admits_corrupt_forecast(self):
        files = self.bundle()
        files[f'runs/{self.date}/{self.run_id}/forecast.json']['status'] = 'tampered'
        self.assertEqual(decide(self.at, *self.readers(private=files)), ('PRIVATE_BUNDLE_UNVERIFIED', self.run_id))

    def test_missing_coverage_has_an_explicit_status(self):
        files = self.bundle()
        files.update({f'index/{self.date}.json': {1: 2}, f'early/{self.date}.json': {1: 2}})
        self.assertEqual(decide(self.at, *self.readers(private=files)), ('PRIVATE_COVERAGE_UNAVAILABLE', self.run_id))

    def test_only_provably_unstarted_claim_is_retryable(self):
        from datetime import timedelta
        claim = dict(date=self.date, run_id=self.run_id, status='ATTEMPT_RESERVED', attempt=1,
                     reserved_at=self.at.isoformat())
        read = self.readers(public={f'morning/{self.date}.json': claim})
        self.assertEqual(decide(self.at + timedelta(minutes=31), *read), ('REACQUIRE_UNSTARTED', None))
        claim['status'] = 'ACQUISITION_MAY_HAVE_STARTED'
        self.assertEqual(decide(self.at + timedelta(minutes=31), *read),
                         ('EXISTING_ATTEMPT_REQUIRES_RECOVERY', None))
        claim.update(status='ATTEMPT_RESERVED', attempt=2)
        self.assertEqual(decide(self.at + timedelta(minutes=31), *read),
                         ('EXISTING_ATTEMPT_REQUIRES_RECOVERY', None))

    def test_joint_form_budget_fails_closed_and_reserves_board_spend(self):
        from operations.pe_form_enrichment import combined_form_allowance
        self.assertEqual(combined_form_allowance(80, {'total_credits': 7}), (250, 80))
        self.assertEqual(combined_form_allowance(80, {'total_credits': 11}), (250, 79))
        self.assertEqual(combined_form_allowance(80, {'total_credits': None}), (250, 0))

    def test_missing_png_is_explicit_and_never_triggers_acquisition(self):
        from hashlib import sha256
        files = self.bundle()
        prefix = f'runs/{self.date}/{self.run_id}/'
        receipt = files[prefix+'receipt.json']
        receipt['png_delivery_status'] = 'AVAILABLE'
        receipt['files']['combined-assessments.png'] = 'expected'
        files[f'daily/{self.date}/latest.json'].update(
            receipt_sha256=sha256(json.dumps(receipt).encode()).hexdigest(),
            tickets={'combined-assessments.png': prefix+'combined-assessments.png'})
        files.update({f'index/{self.date}.json': {1: 2}, f'early/{self.date}.json': {1: 2},
                      f'coverage/{self.date}.json': {1: 2}})
        self.assertEqual(decide(self.at, *self.readers(private=files)), ('PRIVATE_PNG_UNAVAILABLE', self.run_id))
