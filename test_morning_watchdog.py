import json
import unittest
from test_indicative_timing import IndicativeTiming  # included in recovery CI
from datetime import datetime, timezone

from operations.morning_watchdog import decide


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

    def test_completed_capture_recovers_index_without_acquisition(self):
        read = self.readers(private={f'daily/{self.date}/latest.json': dict(date=self.date, run_id=self.run_id),
                     f'runs/{self.date}/{self.run_id}/forecast.json': dict(request_scope={})})
        self.assertEqual(decide(self.at, *read), ('REPAIR_EXISTING_PUBLICATION', self.run_id))

    def test_prior_scoped_capture_leaves_the_daily_rma_due(self):
        read = self.readers(private={f'daily/{self.date}/latest.json': dict(date=self.date, run_id=self.run_id),
                     f'runs/{self.date}/{self.run_id}/forecast.json': dict(request_scope={'meeting': 'Wyong'})})
        self.assertEqual(decide(self.at, *read), ('ACQUIRE_ONCE', None))

    def test_published_daily_board_is_reused(self):
        prefix = f'runs/{self.date}/{self.run_id}/'
        read = self.readers(private={f'daily/{self.date}/latest.json': dict(date=self.date, run_id=self.run_id),
                     prefix + 'forecast.json': dict(request_scope={}), prefix + 'day-board.txt': 'Board',
                     f'index/{self.date}.json': {1: 2}, f'early/{self.date}.json': {1: 2}})
        self.assertEqual(decide(self.at, *read), ('PRIVATE_BOARD_PRESENT', self.run_id))

    def test_claim_recovers_an_intact_private_forecast_without_latest_pointer(self):
        from hashlib import sha256
        prefix = f'runs/{self.date}/{self.run_id}/'
        forecast = {'request_scope': {}}
        receipt = dict(date=self.date, run_id=self.run_id,
                       forecast_sha256=sha256(json.dumps(forecast).encode()).hexdigest())
        claim = {f'morning/{self.date}.json': dict(date=self.date, run_id=self.run_id)}
        reader = self.readers(public=claim, private={prefix + 'forecast.json': forecast,
                                                     prefix + 'receipt.json': receipt})
        self.assertEqual(decide(self.at, *reader), ('REPAIR_EXISTING_PUBLICATION', self.run_id))
        receipt['forecast_sha256'] = 'mismatched'
        reader = self.readers(public=claim, private={prefix + 'forecast.json': forecast,
                                                     prefix + 'receipt.json': receipt})
        self.assertEqual(decide(self.at, *reader), ('EXISTING_ATTEMPT_REQUIRES_RECOVERY', None))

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
