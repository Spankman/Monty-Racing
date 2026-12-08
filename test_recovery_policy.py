"""RMR intelligent recovery: #543-#548 regression and the PuntersEdge refresh-tier policy."""
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock
from zoneinfo import ZoneInfo

from operations.recovery_policy import assess, plain

# 6 Dec: RM6 #543 captured 00:10:05Z (10:10 Brisbane), 2 of 41 races assessed, 25 stale (first stale
# race 13:10 Brisbane = 03:10Z, i.e. beyond the 3-hour live window). RMR #548 at 00:11:37Z.
CAPTURE = datetime(2026, 12, 6, 0, 10, 5, tzinfo=timezone.utc)
RMR = datetime(2026, 12, 6, 0, 11, 37, tzinfo=timezone.utc)


def register():
    races = {f'm|{i}': dict(meeting='M', race=str(i), status='stale_prices',
                            scheduled_start=(datetime(2026, 12, 6, 3, 10, tzinfo=timezone.utc)
                                             + timedelta(minutes=10 * i)).isoformat()) for i in range(25)}
    races.update({'a|1': dict(meeting='A', race='1', status='assessed', scheduled_start='2026-12-06T02:00:00Z'),
                   'c|1': dict(meeting='Cooma', race='1', status='not_covered', scheduled_start='2026-12-06T02:00:00Z'),
                   'x|1': dict(meeting='X', race='1', status='identity_conflict', scheduled_start='2026-12-06T05:00:00Z')})
    return dict(races=races, attempts=[dict(run='47586239890-1-543', at=CAPTURE.isoformat())])


class Policy(unittest.TestCase):
    def test_543_548_regression_defers_with_next_time(self):
        d = assess(register(), RMR)
        self.assertFalse(d['worthwhile'])
        self.assertEqual((d['outstanding'], d['live_tier'], d['newly_live']), (26, 1, []))   # M R0 already live at capture
        self.assertEqual(d['next_useful_at'], '2026-12-06T00:20:05+00:00')                    # 10-min gap after the 00:10:05 capture
        text = plain(d, ZoneInfo('Australia/Brisbane'))
        self.assertIn('No credits spent', text)
        self.assertIn('10:20 AM', text)

    def test_card_reprice_due_after_15_minutes(self):
        self.assertTrue(assess(register(), CAPTURE + timedelta(minutes=16))['worthwhile'])

    def test_race_entering_live_window_triggers_recovery(self):
        now = datetime(2026, 12, 6, 0, 16, tzinfo=timezone.utc)          # 03:10Z race entered live tier at 00:10
        reg = register()
        reg['attempts'] = [dict(run='r', at='2026-12-06T00:05:00+00:00')]
        d = assess(reg, now)
        self.assertTrue(d['worthwhile'])
        self.assertEqual(d['newly_live'], ['M R0'])

    def test_553_557_bundle_rmr_right_after_rm6_defers(self):
        reg = register()
        reg['attempts'] = [dict(run='553', at='2026-12-06T00:34:11+00:00')]
        d = assess(reg, datetime(2026, 12, 6, 0, 35, 30, tzinfo=timezone.utc))
        self.assertFalse(d['worthwhile'])
        self.assertIn('minimum 10 min', d['reason'])

    def test_last_chance_near_jump_triggers_capture(self):
        # 8 Dec P0: a race 15 min from the jump is recovered even if it entered the live tier long ago
        # and the card re-price interval has not passed.
        reg = dict(races={'s|1': dict(meeting='Stony Creek', race='1', status='stale_prices',
                                      scheduled_start='2026-12-08T03:00:00Z')},
                   attempts=[dict(run='r', at='2026-12-08T02:30:00+00:00')])
        d = assess(reg, datetime(2026, 12, 8, 2, 45, tzinfo=timezone.utc), card_retry_minutes=30)
        self.assertTrue(d['worthwhile'])
        self.assertEqual(d['last_chance'], ['Stony Creek R1'])
        # ... but never inside the 10-minute capture gap
        d = assess(reg, datetime(2026, 12, 8, 2, 45, tzinfo=timezone.utc), last=datetime(2026, 12, 8, 2, 40, tzinfo=timezone.utc))
        self.assertFalse(d['worthwhile'])

    def test_next_useful_includes_last_chance_window(self):
        reg = dict(races={'s|1': dict(meeting='S', race='1', status='stale_prices', scheduled_start='2026-12-08T05:00:00Z')},
                   attempts=[dict(run='r', at='2026-12-08T04:00:00+00:00')])
        d = assess(reg, datetime(2026, 12, 8, 4, 12, tzinfo=timezone.utc), card_retry_minutes=60)
        self.assertFalse(d['worthwhile'])
        self.assertEqual(d['next_useful_at'], '2026-12-08T04:40:00+00:00')

    def test_nothing_outstanding(self):
        d = assess(dict(races={'a|1': dict(meeting='A', race='1', status='assessed', scheduled_start='2026-12-06T05:00:00Z')}), RMR)
        self.assertFalse(d['worthwhile'])
        self.assertEqual(d['reason'], 'no outstanding recoverable races')


class WorkerRecovery(unittest.TestCase):
    """RMR never returns an ordinary capture; a deferred RMR buys nothing."""

    def run_worker(self, source, decision):
        from operations import worker
        req = dict(command='RMR', version='V6', view='provisional', date='2026-12-06', meeting=None, race=None,
                   country=None, recovery=True, requested_at='2026-12-06T00:11:37Z')
        calls = dict(operate=0, deferred=0, archived=0)
        with mock.patch.object(worker, 'work_items', return_value=[(548, req)]), \
                mock.patch.object(worker.issue_delivery, 'enabled', return_value=True), \
                mock.patch.object(worker.transport, 'recent_scope_index', return_value=source), \
                mock.patch.object(worker, 'recovery_decision', return_value=decision), \
                mock.patch.object(worker, 'deliver_recovery_deferral', side_effect=lambda *a: calls.__setitem__('deferred', 1)), \
                mock.patch.object(worker.issue_delivery, 'archived_result', side_effect=lambda *a: calls.__setitem__('archived', 1) or ''), \
                mock.patch.object(worker, 'operate', side_effect=lambda *a: calls.__setitem__('operate', 1) or {}):
            env = dict(OPERATIONS_MODE='queue', OPERATIONS_ISSUE='548', GITHUB_RUN_ID='1')
            with mock.patch.dict('os.environ', env), mock.patch.object(worker, 'lifecycle'), \
                    mock.patch.object(worker, 'record_request'), mock.patch.object(worker, 'read', return_value={}), \
                    mock.patch.object(worker, 'request_state', return_value='QUEUED'), \
                    mock.patch.object(worker.issue_delivery, 'find', return_value=None), \
                    mock.patch.object(worker.issue_delivery, 'report', return_value=True):
                try:
                    worker.main()
                except (SystemExit, RuntimeError):
                    pass
        return calls

    def test_ordinary_capture_not_reused_and_deferred(self):
        rm6 = dict(request_id=543, request_status='COMPLETED', status='COMPLETED', source_mode='LIVE', provider='PuntersEdge',
                   forecast_path='x', captured_at=CAPTURE.isoformat(), valid_until=(CAPTURE + timedelta(minutes=5)).isoformat(),
                   request=dict(command='RM6'), models=dict(V6=dict(scored_races=2)))
        with mock.patch('operations.worker.utcnow', return_value=RMR):
            calls = self.run_worker(rm6, dict(worthwhile=False))
        self.assertEqual(calls, dict(operate=0, deferred=1, archived=0))

    def test_worthwhile_recovery_captures(self):
        rm6 = dict(request_id=543, request_status='COMPLETED', status='COMPLETED', source_mode='LIVE', provider='PuntersEdge',
                   forecast_path='x', captured_at=CAPTURE.isoformat(), valid_until=(CAPTURE + timedelta(minutes=5)).isoformat(),
                   request=dict(command='RM6'), models=dict(V6=dict(scored_races=2)))
        with mock.patch('operations.worker.utcnow', return_value=RMR):
            calls = self.run_worker(rm6, dict(worthwhile=True))
        self.assertEqual(calls['operate'], 1)
        self.assertEqual(calls['archived'], 0)

    def test_duplicate_rmr_shares_recent_recovery_capture(self):
        from operations import worker
        rmr = dict(request_id=547, request_status='COMPLETED', status='COMPLETED', source_mode='LIVE', provider='PuntersEdge',
                   forecast_path='x', captured_at=(RMR - timedelta(seconds=60)).isoformat(),
                   valid_until=(RMR + timedelta(minutes=4)).isoformat(),
                   request=dict(command='RMR', recovery=True), models=dict(V6=dict(scored_races=9)))
        cached = dict(source_mode='LIVE', provider='PuntersEdge', view={})
        with mock.patch('operations.worker.utcnow', return_value=RMR), \
                mock.patch('operations.client.retrieve', return_value=cached):
            calls = self.run_worker(rmr, dict(worthwhile=True))
        self.assertEqual((calls['operate'], calls['archived']), (0, 1))


if __name__ == '__main__':
    unittest.main()
