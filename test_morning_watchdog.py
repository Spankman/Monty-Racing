import json
import unittest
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
