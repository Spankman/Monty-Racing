"""RMA — Run Monty All (owner directive 7 Dec 2026): one daily command over the existing machinery."""
import json
import unittest
from datetime import timedelta
from unittest import mock

import monty_operations as ops
from operations import transport, worker
import test_recovery_policy as rp


class Parser(unittest.TestCase):
    def test_aliases(self):
        for text in ('RMA', 'rma', 'ALL RM', 'all rm', 'Run Monty All'):
            req = ops.command(text, '2026-12-07')
            self.assertEqual((req['command'], req['recovery'], req['consolidated'], req['meeting']), ('RMA', True, True, None))

    def test_individual_commands_unchanged(self):
        self.assertEqual(ops.command('RM6', '2026-12-07')['command'], 'RM6')
        self.assertEqual(ops.command('RM7PS', '2026-12-07')['command'], 'RM7PS')
        self.assertEqual(ops.command('RMR', '2026-12-07')['command'], 'RMR')
        self.assertEqual(ops.command('Rockhampton 5', '2026-12-07')['command'], 'RM6 ROCKHAMPTON 5')
        self.assertNotIn('consolidated', ops.command('RMR', '2026-12-07'))

    def test_title_routing(self):
        for title in ('RMA', 'All RM', 'RM6', 'RMR'):
            self.assertTrue(transport.addressed_to_monty(dict(title=title, user=dict(login='Spankman'))), title)
        self.assertFalse(transport.addressed_to_monty(dict(title='RMA', user=dict(login='someone'))))


class Orchestration(unittest.TestCase):
    """RMA follows the recovery policy: captures when worthwhile, never reuses an ordinary capture, spends nothing
    otherwise; concurrent RMAs share one recovery capture."""

    def run_worker(self, source, decision):
        req = dict(ops.command('RMA', '2026-12-06'), requested_at='2026-12-06T00:11:37Z')
        calls = dict(operate=0, deferred=0, archived=0)
        with mock.patch.object(worker, 'work_items', return_value=[(600, req)]), \
                mock.patch.object(worker.issue_delivery, 'enabled', return_value=True), \
                mock.patch.object(worker.transport, 'recent_scope_index', return_value=source), \
                mock.patch.object(worker, 'recovery_decision', return_value=decision), \
                mock.patch.object(worker, 'deliver_recovery_deferral', side_effect=lambda *a: calls.__setitem__('deferred', 1)), \
                mock.patch.object(worker.issue_delivery, 'archived_result', side_effect=lambda *a: calls.__setitem__('archived', 1) or ''), \
                mock.patch.object(worker, 'operate', side_effect=lambda *a: calls.__setitem__('operate', 1) or {}):
            env = dict(OPERATIONS_MODE='queue', OPERATIONS_ISSUE='600', GITHUB_RUN_ID='1')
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

    def rm6(self):
        return dict(request_id=598, request_status='COMPLETED', status='COMPLETED', source_mode='LIVE', provider='PuntersEdge',
                    forecast_path='x', captured_at=rp.CAPTURE.isoformat(),
                    valid_until=(rp.CAPTURE + timedelta(minutes=5)).isoformat(),
                    request=dict(command='RM6'), models=dict(V6=dict(scored_races=2)))

    def test_rma_defers_without_spending_when_nothing_new(self):
        with mock.patch('operations.worker.utcnow', return_value=rp.RMR + timedelta(minutes=30)):   # RM6 capture expired
            calls = self.run_worker(self.rm6(), dict(worthwhile=False))
        self.assertEqual(calls, dict(operate=0, deferred=1, archived=0))

    def test_rma_captures_when_worthwhile(self):
        with mock.patch('operations.worker.utcnow', return_value=rp.RMR + timedelta(minutes=30)):
            calls = self.run_worker(self.rm6(), dict(worthwhile=True))
        self.assertEqual(calls['operate'], 1)

    def test_first_rma_of_day_captures(self):
        with mock.patch('operations.worker.utcnow', return_value=rp.RMR):
            calls = self.run_worker(None, None)          # no register yet -> capture as normal
        self.assertEqual(calls['operate'], 1)

class SharedCapture(unittest.TestCase):
    run_worker = Orchestration.run_worker
    rm6 = Orchestration.rm6

    def test_rma_shares_a_fresh_rm6_capture(self):
        fresh = dict(self.rm6(), captured_at=rp.RMR.isoformat(), valid_until=(rp.RMR + timedelta(minutes=5)).isoformat())
        cached = dict(source_mode='LIVE', provider='PuntersEdge', view={})
        with mock.patch('operations.worker.utcnow', return_value=rp.RMR + timedelta(seconds=60)), \
                mock.patch('operations.client.retrieve', return_value=cached):
            calls = self.run_worker(fresh, dict(worthwhile=True))
        self.assertEqual(calls['operate'], 0)       # no second purchase
        self.assertEqual(calls['archived'], 1)


class DayBoardReply(unittest.TestCase):
    class Sink:
        def __init__(self, files): self.files = files
        def read(self, path): return self.files.get(path)

    def test_deferral_points_to_latest_day_board(self):
        reg = dict(attempts=[dict(run='r1'), dict(run='r2')])
        sink = self.Sink({'coverage/2026-12-07.json': json.dumps(reg).encode(),
                          'runs/2026-12-07/r2/day-board.png': b'png'})
        text = worker.current_day_board('2026-12-07', sink)
        self.assertIn('runs/2026-12-07/r2/day-board.png', text)
        self.assertIn('No credits spent', text)

    def test_no_board_yet(self):
        self.assertEqual(worker.current_day_board('2026-12-07', self.Sink({})), 'No day board is available yet today.')


if __name__ == '__main__':
    unittest.main()
