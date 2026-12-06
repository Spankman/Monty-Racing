"""Single-race reliability: sponsored venue names, fast lane ownership, live priority."""
import os
import unittest
from datetime import datetime, timezone
from unittest import mock

from operations.meeting_names import matching, same_meeting


class MeetingNames(unittest.TestCase):
    def test_sponsored_venue_matches(self):
        self.assertTrue(same_meeting('Gold Coast', 'Tab Park Gold Coast'))
        self.assertTrue(same_meeting('GOLD COAST', 'tab park gold coast'))
        self.assertTrue(same_meeting('Tab Park Gold Coast', 'Gold Coast'))
        self.assertFalse(same_meeting('Gold Coast', 'Gold Coast Polytrack'))
        self.assertFalse(same_meeting('Coast', 'Tab Park Gold Coasts'))

    def test_exact_name_wins(self):
        self.assertEqual(matching('Gold Coast', ['Gold Coast', 'Tab Park Gold Coast']), ['Gold Coast'])
        self.assertEqual(matching('Gold Coast', ['Tab Park Gold Coast', 'Doomben']), ['Tab Park Gold Coast'])

    def test_single_race_prepare_finds_sponsored_meeting(self):
        from operations.single_race import prepare
        payload = dict(success=True, meta=dict(provider='PuntersEdge', omissions=[]), data=[dict(
            venue='Tab Park Gold Coast', country='AU', type='T', date='2026-12-05', status='open',
            races=[dict(number=1, status='open', runners=[dict(number=1, name='Alpha', odds=3.0)])])])
        try:
            prepare(payload, '2026-12-05', dict(meeting='Gold Coast', race='1', country=None))
        except Exception as error:  # anything past meeting lookup is fine here
            self.assertNotEqual(getattr(error, 'code', ''), 'meeting_absent_from_provider_snapshot')

    def test_projection_keeps_sponsored_meeting(self):
        from monty_operations import projection
        forecast = dict(races=[dict(meeting='Tab Park Gold Coast', race='1', country='AU')], schema='x', run_id='r',
                        date='2026-12-05', status='OK', models={})
        with mock.patch('monty_operations.current_result', side_effect=RuntimeError('reached')):
            with self.assertRaises(Exception):
                projection(forecast, dict(view='provisional', version='V6', meeting='Gold Coast', race='1'))


class Lanes(unittest.TestCase):
    def test_recent_single_race_owned_by_fast_lane(self):
        from operations import transport, worker
        now = datetime(2026, 12, 5, 3, 10, tzinfo=timezone.utc)
        transport.CREATED.update({504: '2026-12-05T03:06:24Z', 300: '2026-12-05T02:00:00Z', 505: '2026-12-05T03:09:08Z'})
        self.assertTrue(worker.owned_by_single_lane(504, dict(meeting='Gold Coast'), now))
        self.assertFalse(worker.owned_by_single_lane(300, dict(meeting='Gold Coast'), now))   # missed trigger: recover
        self.assertFalse(worker.owned_by_single_lane(505, dict(meeting=None), now))           # whole-day request

    def test_single_lane_never_sweeps(self):
        from operations import worker
        with mock.patch.dict(os.environ, MONTY_LANE='single'), \
                mock.patch.object(worker, 'request_for_issue', return_value=dict(command='RM6', meeting='Gold Coast', race='1', view='provisional')), \
                mock.patch.object(worker, 'requests', side_effect=AssertionError('swept')):
            items = list(worker.work_items('queue', '504', datetime(2026, 12, 5, 13, 10, tzinfo=timezone.utc), 'r'))
        self.assertEqual([n for n, _ in items], [504])


class PrivateCommitRace(unittest.TestCase):
    def test_commit_rebuilds_on_moved_head(self):
        from operations import private_delivery as pd
        heads = iter(['h1', 'h2', 'h2', 'h2'])
        state = dict(patches=0)
        sink = pd.Sink.__new__(pd.Sink)
        sink.branch = pd.BRANCH

        def api(path, method='GET', body=None, optional=False):
            if path == '':
                return dict(private=True)
            if path.startswith('git/ref/heads/'):
                return dict(object=dict(sha=next(heads)))
            if path.startswith('git/commits/') and method == 'GET':
                return dict(tree=dict(sha='t'))
            if path == 'git/refs/heads/' + pd.BRANCH and method == 'PATCH':
                state['patches'] += 1
                if state['patches'] == 1:
                    raise pd.PrivateDeliveryError('not fast-forward')
                return {}
            return dict(sha='x' + str(state['patches']))
        sink.api = api
        with mock.patch.object(pd.time, 'sleep'):
            self.assertTrue(sink.commit({'a.json': b'{}'}))
        self.assertEqual(state['patches'], 2)

    def test_ledger_reappends_after_conflict(self):
        from operations import credit_ledger, private_delivery as pd
        from test_coverage import Sink as Mem

        class Racy(Mem):
            fail = True

            def commit(self, files, message='', retries=5):
                if self.fail:
                    self.fail = False
                    self.files['credits/2026-12.json'] = b'{"entries": [{"run": "other", "day": "2026-12-05", "amounts": {"routine": 7}}]}'
                    raise pd.RefConflict('moved')
                super().commit(files, message)
        sink = Racy()
        amounts = dict.fromkeys(credit_ledger.CATEGORIES, 0)
        rep = credit_ledger.record(dict(run='mine', amounts=dict(amounts, single_race=5)), sink=sink,
                                   now=datetime(2026, 12, 5, 3, 0, tzinfo=timezone.utc))
        import json
        runs = [e['run'] for e in json.loads(sink.files['credits/2026-12.json'])['entries']]
        self.assertEqual(runs, ['other', 'mine'])
        self.assertEqual(rep['today'], 12)


class DelayedStarts(unittest.TestCase):
    def rec(self, start_min, captured_min=-0.5, verified=None):
        from datetime import timedelta
        now = datetime(2026, 12, 5, 4, 0, tzinfo=timezone.utc)
        return now, dict(scheduled_start=(now + timedelta(minutes=start_min)).isoformat(),
                         captured_at=(now + timedelta(minutes=captured_min)).isoformat(),
                         price_observed_at=(now + timedelta(minutes=captured_min)).isoformat(),
                         market_open_verified=verified)

    def test_freshness(self):
        from monty_operations import freshness
        now, r = self.rec(0.5)                                   # 30 s before the advertised start
        self.assertEqual(freshness(r, now), 'FRESH AT CHECK TIME')
        now, r = self.rec(-1)                                    # past start, not verified
        self.assertEqual(freshness(r, now), 'CLOSED — JUMP TIME REACHED')
        now, r = self.rec(-3, captured_min=-1, verified=True)    # delayed start, verified open
        self.assertEqual(freshness(r, now), 'FRESH AT CHECK TIME')
        now, r = self.rec(-5, captured_min=-2.5, verified=True)  # verified, but beyond 120 s
        self.assertEqual(freshness(r, now), 'STALE — REQUEST A FRESH RUN')

    def test_expiry(self):
        from operations.private_delivery import race_expiry
        from monty_operations import timestamp
        now, r = self.rec(2)
        self.assertEqual(race_expiry(r), timestamp(r['scheduled_start']))       # no one-minute freeze
        now, r = self.rec(-3, captured_min=-1, verified=True)
        self.assertEqual((race_expiry(r) - timestamp(r['captured_at'])).total_seconds(), 120)


class LivePriority(unittest.TestCase):
    def test_background_waits_for_live_request(self):
        from operations import live_priority
        calls = iter([[dict(event='issues')], [], [], []])
        live_priority._last.update(at=0.0, busy=False)
        with mock.patch.dict(os.environ, MONTY_BACKGROUND='research'):
            waited = live_priority.wait_for_live(fetch=lambda url: next(calls), sleep=lambda s: None)
        self.assertEqual(waited, live_priority.POLL)

    def test_scheduled_queue_polls_do_not_block_and_live_runs_never_wait(self):
        from operations import live_priority
        live_priority._last.update(at=0.0, busy=False)
        with mock.patch.dict(os.environ, MONTY_BACKGROUND='research'):
            self.assertEqual(live_priority.wait_for_live(fetch=lambda url: [dict(event='schedule')], sleep=lambda s: None), 0)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('MONTY_BACKGROUND', None)
            self.assertEqual(live_priority.wait_for_live(fetch=lambda url: 1 / 0), 0)


if __name__ == '__main__':
    unittest.main()
