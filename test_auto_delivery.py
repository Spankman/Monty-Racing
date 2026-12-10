"""P0 8 Dec: automatic recovery delivers the updated day board to today's daily-request issue."""
import json
import unittest

from operations import worker


class FakeSink:
    def __init__(self, files):
        self.files = files

    def read(self, path):
        value = self.files.get(path)
        return value.encode() if isinstance(value, str) else value


def sink(newly):
    register = dict(races={'a': dict(status='assessed'), 'b': dict(status='assessed'), 'c': dict(status='stale_prices')},
                    attempts=[dict(run='1-1-daily', newly_assessed=2), dict(run='9-1-daily', newly_assessed=newly)])
    return FakeSink({'coverage/2026-12-08.json': json.dumps(register), 'runs/2026-12-08/9-1-daily/day-board.png': b'png'})


ISSUES = [dict(number=630, title='Doomben 3', created_at='2026-12-08T02:00:00Z'),
          dict(number=622, title='RMA', created_at='2026-12-08T01:16:39Z'),
          dict(number=600, title='RMA', created_at='2026-12-06T22:00:00Z')]


class AutoDelivery(unittest.TestCase):
    def test_posts_updated_board_on_todays_rma(self):
        sent = []
        worker.deliver_automatic_update('2026-12-08', '9-1-daily', sink=sink(1), api=lambda e: ISSUES,
                                        report=lambda issue, phase, body: sent.append((issue, phase, body)) or True)
        self.assertEqual(sent[0][:2], (622, 'auto-9-1-daily'))
        self.assertIn('+1 races assessed (2 of 3 today)', sent[0][2])
        self.assertIn('runs/2026-12-08/9-1-daily/day-board.png', sent[0][2])
        self.assertIn('updated by run', sent[0][2])

    def test_nothing_new_posts_nothing(self):
        sent = []
        worker.deliver_automatic_update('2026-12-08', '9-1-daily', sink=sink(0), api=lambda e: ISSUES,
                                        report=lambda *a: sent.append(a))
        self.assertEqual(sent, [])

    def test_no_daily_issue_today_posts_nothing(self):
        sent = []
        worker.deliver_automatic_update('2026-12-08', '9-1-daily', sink=sink(1), api=lambda e: ISSUES[2:],
                                        report=lambda *a: sent.append(a))
        self.assertEqual(sent, [])

    def test_errors_never_raise(self):
        self.assertIsNone(worker.deliver_automatic_update('2026-12-08', 'x', sink=FakeSink({}), api=lambda e: 1 / 0))


class SingleRaceDelivery(unittest.TestCase):
    def test_dispatched_single_race_posts_its_slip(self):
        sent = []
        files = FakeSink({'runs/2026-12-08/7-1-daily/combined-assessments.png': b'png'})
        req = dict(date='2026-12-08', meeting='BALLINA', race='2')
        worker.deliver_single_race_update(req, '7-1-daily', sink=files, api=lambda e: ISSUES,
                                          report=lambda i, p, b: sent.append((i, p, b)) or True)
        self.assertEqual(sent[0][:2], (622, 'auto-7-1-daily'))
        self.assertIn('BALLINA R2', sent[0][2])


class EarlyBoardDelivery(unittest.TestCase):
    DOC = dict(early_races=12, assessed_races=20, known_races=32, best_bets=[1, 2, 3], roughies=[1, 2])

    def test_rma_request_gets_labelled_early_board(self):
        sent = []
        worker.deliver_early_board('2026-12-08', '9-1-daily', self.DOC, number=622,
                                   report=lambda i, p, b: sent.append((i, p, b)) or True)
        issue, phase, body = sent[0]
        self.assertEqual((issue, phase), (622, 'early-9-1-daily'))
        self.assertIn('EARLY FORM BOARD — indicative prices, NOT current', body)
        self.assertIn('12 early-priced of 20 assessed (32 known today)', body)
        self.assertIn('runs/2026-12-08/9-1-daily/early-board.txt', body)

    def test_automatic_run_uses_todays_issue(self):
        sent = []
        worker.deliver_early_board('2026-12-08', '9-1-daily', self.DOC, api=lambda e: ISSUES,
                                   report=lambda i, p, b: sent.append(i) or True)
        self.assertEqual(sent, [622])

    def test_errors_never_raise(self):
        self.assertIsNone(worker.deliver_early_board('2026-12-08', 'x', {}, api=lambda e: 1 / 0))


class RunnerCommandText(unittest.TestCase):
    def test_automatic_and_venue_recovery_survive_to_the_runner(self):
        from unittest import mock
        from monty_operations import command
        seen = []

        def fake_run(args, **kw):
            seen.append(args[args.index('--command') + 1])
            raise RuntimeError('stop')
        for text in ('RMR AUTO VENUE Stony Creek', 'RMR AUTO', 'RMR', 'RM6 Ballina 2'):
            req = command(text, '2026-12-08')
            with mock.patch.object(worker.subprocess, 'run', side_effect=fake_run), \
                 mock.patch.object(worker, 'lifecycle', lambda *a, **k: None):
                try:
                    worker.operate(req, None, 'r', 'u', __import__('pathlib').Path('/tmp/x'))
                except Exception:
                    pass
        self.assertEqual(seen, ['RMR AUTO VENUE Stony Creek', 'RMR AUTO', 'RMR', 'RM6 BALLINA 2'])
        self.assertEqual(command(seen[0], '2026-12-08')['venue'], 'Stony Creek')


if __name__ == '__main__':
    unittest.main()
