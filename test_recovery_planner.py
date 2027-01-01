"""Recovery planner: urgency window, measured rate, spacing and budget caps (dry-run logic)."""
import json
import unittest
from test_morning_watchdog import MorningWatchdogTests  # integration test suite
from unittest import mock
from datetime import datetime, timedelta, timezone

from operations.recovery_planner import plan
from operations.credit_ledger import BUDGET

NOW = datetime(2026, 12, 5, 2, 0, tzinfo=timezone.utc)


def entry(status, minutes, meeting='Doomben', race='1'):
    return dict(meeting=meeting, race=race, status=status, scheduled_start=(NOW + timedelta(minutes=minutes)).isoformat())


def register(*entries, attempts=()):
    return dict(races={f'{e["meeting"]}|{e["race"]}': e for e in entries}, attempts=list(attempts))


class Planner(unittest.TestCase):
    def setUp(self):
        self.budget = json.loads(json.dumps(BUDGET))
        self.budget['auto_recovery'].update(min_recoverable_races=3, mode='dry-run', max_quiet_minutes=45,
                                            max_runs_per_day=8, max_credits_per_day=80)

    def busy(self, n=14, minutes=8):
        return [entry('stale_prices', minutes, race=str(i)) for i in range(1, n + 1)]

    def test_runs_when_races_enter_live_window(self):
        reg = register(*self.busy(), attempts=[dict(run='a', at=(NOW - timedelta(hours=3)).isoformat())])
        d = plan(reg, {}, NOW, self.budget)
        self.assertTrue(d['run'], d['reasons'])
        self.assertEqual(d['mode'], 'dry-run')

    def test_excludes_closed_unsupported_assessed(self):
        reg = register(entry('assessed', 8, race='1'), entry('not_covered', 8, race='2'), entry('closed', -5, race='3'),
                       attempts=[dict(run='a', at=(NOW - timedelta(minutes=12)).isoformat())])
        d = plan(reg, {}, NOW, self.budget)
        self.assertFalse(d['run'])
        self.assertEqual(d['policy']['outstanding'], 0)

    def test_card_races_wait_for_reprice(self):
        far = [entry('stale_prices', 300, race=str(i)) for i in range(1, 30)]
        recent = [dict(run='a', at=(NOW - timedelta(minutes=12)).isoformat())]
        self.assertFalse(plan(register(*far, attempts=recent), {}, NOW, self.budget)['run'])
        older = [dict(run='a', at=(NOW - timedelta(minutes=self.budget['auto_recovery']['card_retry_minutes'] + 5)).isoformat())]
        self.assertTrue(plan(register(*far, attempts=older), {}, NOW, self.budget)['run'])

    def test_spacing_and_caps(self):
        recent = [dict(run='x', at=(NOW - timedelta(minutes=4)).isoformat())]
        self.assertIn('a capture ran in the last 10 minutes', plan(register(*self.busy(), attempts=recent), {}, NOW, self.budget)['reasons'])
        autos = None
        autos = [dict(run=f'{i}-auto', at='2026-12-05T00:00:00+00:00', credits=dict(measured_total=7)) for i in range(8)]
        reasons = plan(register(*self.busy(), attempts=autos), {}, NOW, self.budget)['reasons']
        self.assertIn('daily automatic run cap reached', reasons)
        reasons = plan(register(*self.busy()), dict(today=299 + self.budget['auto_recovery']['max_credits_per_day'], soft_limit_today=300), NOW, self.budget)['reasons']
        self.assertIn('daily soft credit limit reached', reasons)
        reasons = plan(register(*self.busy()), dict(balance=505), NOW, self.budget)['reasons']
        self.assertIn('balance at operational reserve', reasons)

    def test_dispatched_runs_count_toward_caps(self):
        reasons = plan(register(*self.busy()), {}, NOW, self.budget, dispatched_today=8)['reasons']
        self.assertIn('daily automatic run cap reached', reasons)


class VenueRecovery(unittest.TestCase):
    def setUp(self):
        self.budget = json.loads(json.dumps(BUDGET))
        self.now = datetime(2026, 12, 8, 3, 20, tzinfo=timezone.utc)
        self.reg = dict(races={
            'b|2': dict(meeting='Ballina', race='2', status='stale_prices', scheduled_start='2026-12-08T03:35:00Z'),
            'n|2': dict(meeting='Newcastle', race='2', status='stale_prices', scheduled_start='2026-12-08T03:25:00Z'),
            's|3': dict(meeting='Stony Creek', race='3', status='stale_prices', scheduled_start='2026-12-08T04:00:00Z'),
            'c|3': dict(meeting='Cairns', race='3', status='assessed', scheduled_start='2026-12-08T03:30:00Z'),
            'x|1': dict(meeting='Gone', race='1', status='stale_prices', scheduled_start='2026-12-08T03:21:00Z')})

    def test_one_capture_per_venue_with_a_race_3_to_20_min_out(self):
        from operations.recovery_planner import venue_plan
        got = venue_plan(self.reg, self.now, {}, [], self.budget, {})
        self.assertEqual([g['venue'] for g in got], ['Ballina', 'Newcastle'])   # not assessed, not >20 or <3 min

    def test_same_venue_not_recaptured_within_10_min(self):
        from operations.recovery_planner import venue_plan
        recent = {'ballina': self.now - timedelta(minutes=6), 'newcastle': self.now - timedelta(minutes=11)}
        self.assertEqual([g['venue'] for g in venue_plan(self.reg, self.now, recent, [], self.budget, {})], ['Newcastle'])

    def test_caps_and_soft_limit_stop_venue_captures(self):
        from operations.recovery_planner import venue_plan
        self.assertEqual(venue_plan(self.reg, self.now, {}, ['daily soft credit limit reached'], self.budget, {}), [])
        est = self.budget['auto_recovery']['estimated_credits_per_run']
        got = venue_plan(self.reg, self.now, {}, [], self.budget, dict(today=200 + self.budget['auto_recovery']['max_credits_per_day'] - est, soft_limit_today=200))
        self.assertEqual(len(got), 1)


class SingleRaceRecovery(unittest.TestCase):
    def setUp(self):
        self.budget = json.loads(json.dumps(BUDGET))
        self.now = datetime(2026, 12, 8, 3, 20, tzinfo=timezone.utc)
        self.reg = dict(races={
            'b|2': dict(meeting='Ballina', race='2', status='stale_prices', scheduled_start='2026-12-08T03:45:00Z'),
            's|2': dict(meeting='Stony Creek', race='2', status='stale_prices', scheduled_start='2026-12-08T03:24:00Z'),
            'n|3': dict(meeting='Newcastle', race='3', status='stale_prices', scheduled_start='2026-12-08T04:05:00Z'),
            'c|3': dict(meeting='Cairns', race='3', status='assessed', scheduled_start='2026-12-08T03:40:00Z')})

    def test_one_request_per_unassessed_race_6_to_30_min_out(self):
        from operations.recovery_planner import race_plan
        self.assertEqual(race_plan(self.reg, self.now, [], [], self.budget, {}), ['RM6 Ballina 2'])

    def test_never_twice_and_caps_apply(self):
        from operations.recovery_planner import race_plan
        self.assertEqual(race_plan(self.reg, self.now, ['RM6 BALLINA 2'], [], self.budget, {}), [])
        self.assertEqual(race_plan(self.reg, self.now, [], ['daily soft credit limit reached'], self.budget, {}), [])
        self.assertEqual(race_plan(self.reg, self.now, [], [], self.budget, dict(today=195 + self.budget['auto_recovery']['max_credits_per_day'], soft_limit_today=200)), [])


class NightlyScorecard(unittest.TestCase):
    def test_dispatches_once_after_racing_if_cron_missed(self):
        from operations.recovery_planner import nightly_scorecard
        now = datetime(2026, 12, 9, 9, 46, tzinfo=timezone.utc)
        sent = []
        self.assertTrue(nightly_scorecard(now, runs=0, dispatch=lambda: sent.append(1)))
        self.assertFalse(nightly_scorecard(now, runs=1, dispatch=lambda: sent.append(1)))
        self.assertFalse(nightly_scorecard(now.replace(hour=8), runs=0, dispatch=lambda: sent.append(1)))
        self.assertEqual(sent, [1])


class MorningDispatch(unittest.TestCase):
    def test_primary_watchdog_and_recheck_each_dispatch_once(self):
        from operations.recovery_planner import morning_phase
        at = datetime(2026, 12, 11, 22, 10, tzinfo=timezone.utc)
        self.assertEqual(morning_phase(at, []), 'primary')
        self.assertIsNone(morning_phase(at, ['MORNING primary']))
        self.assertEqual(morning_phase(at + timedelta(minutes=15), ['MORNING primary']), 'watchdog')
        self.assertEqual(morning_phase(at + timedelta(minutes=35), ['MORNING watchdog']), 'retry')
        self.assertIsNone(morning_phase(at + timedelta(minutes=35), ['MORNING watchdog', 'MORNING retry']))
        self.assertIsNone(morning_phase(at, None))


class Loop(unittest.TestCase):
    def test_racing_ticks_stop_at_nightly_boundary(self):
        from operations import recovery_planner as rp
        t = [datetime(2026, 12, 6, 6, 0, tzinfo=timezone.utc)]
        calls = []
        n = rp.loop(clock=lambda: t[0], sleep=lambda s: t.__setitem__(0, t[0] + timedelta(seconds=s)),
                    once=lambda: calls.append(t[0]), redispatch=lambda: calls.append('redispatch'), active=lambda now: now.hour < 10)
        self.assertEqual(n, len(calls))
        self.assertEqual(calls[-1].strftime('%H:%M'), '09:40')      # last tick before 09:45Z

    def test_hands_over_before_six_hours(self):
        from operations import recovery_planner as rp
        t = [datetime(2026, 12, 5, 23, 50, tzinfo=timezone.utc)]
        events = []
        rp.loop(clock=lambda: t[0], sleep=lambda s: t.__setitem__(0, t[0] + timedelta(seconds=s)),
                once=lambda: events.append('tick'), redispatch=lambda: events.append('redispatch'), active=lambda t: True)
        self.assertEqual(events[-1], 'redispatch')
        self.assertLessEqual(events.count('tick'), 70)          # 5-minute ticks (8 Dec P0)

    def test_default_runs_all_racing_day_without_single_requests(self):
        # 8 Dec P0: the default loop no longer stops when the owner makes no single-race requests.
        from operations import recovery_planner as rp
        t = [datetime(2026, 12, 8, 1, 30, tzinfo=timezone.utc)]
        ticks = rp.loop(clock=lambda: t[0], sleep=lambda s: t.__setitem__(0, t[0] + timedelta(seconds=s)), once=lambda: None)
        self.assertGreater(ticks, 60)

    def test_overnight_handoff_works_without_any_cron(self):
        from operations import recovery_planner as rp
        t = [datetime(2026, 12, 11, 16, 20, tzinfo=timezone.utc)]  # 02:20 Brisbane next day
        events, titles = [], []
        def tick():
            phase = rp.morning_phase(t[0], titles)
            if phase:
                events.append((phase, t[0].strftime('%H:%M')))
                titles.append('MORNING ' + phase)
        sleep = lambda secs: t.__setitem__(0, t[0] + timedelta(seconds=secs))
        self.assertEqual(rp.loop(clock=lambda: t[0], sleep=sleep, once=tick,
                                redispatch=lambda: events.append('handoff')), 0)
        self.assertEqual(events, ['handoff'])
        rp.loop(clock=lambda: t[0], sleep=sleep, once=tick,
                active=lambda now: now < datetime(2026, 12, 11, 22, 30, tzinfo=timezone.utc))
        self.assertEqual(events[:3], ['handoff', ('primary', '22:10'), ('watchdog', '22:25')])


class OperationalSpendOnly(unittest.TestCase):
    """11 Dec: backfill/research spend (243 credits) hit the 200 soft limit and blocked every near-jump capture."""
    def test_history_and_research_do_not_block_operations(self):
        from operations import recovery_planner as rp
        cfg = dict(max_credits_per_day=600)
        ledger = dict(today=264, soft_limit_today=200,
                      today_by_category=dict(routine=7, recovery=14, historical_form=195, research=48))
        self.assertEqual(rp.operational_today(ledger), 21)
        self.assertEqual(rp.operational_limit(ledger, cfg), 800)
        self.assertEqual(rp.operational_today(dict(today=50)), 50)       # older ledgers without categories


class JobTimer(unittest.TestCase):
    """Owner 2 Jan 2027: every timed job runs on Monty's own timer."""

    def at(self, when):
        from datetime import datetime
        from operations.morning_watchdog import BRISBANE
        return datetime.fromisoformat(when).replace(tzinfo=BRISBANE)

    def started(self, when, count=0):
        """Everything due at this moment, started one per round."""
        from operations.recovery_planner import run_jobs
        sent, settled = [], set()
        while run_jobs(self.at(when), runs=lambda job, since: count, start=lambda job: sent.append(job['workflow']), settled=settled):
            pass
        return sent

    def test_times(self):
        hunter, weekly, intake = 'monty-edge-hunter.yml', 'monty-weekly-live-performance.yml', 'monty-agent-intake.yml'
        self.assertEqual(self.started('2027-01-03T02:15'), [])
        self.assertEqual(self.started('2027-01-03T02:20'), [hunter])
        self.assertIn(hunter, self.started('2027-01-03T06:00'))              # caught up after a gap
        self.assertEqual(self.started('2027-01-03T11:00'), [intake])         # Sunday
        self.assertEqual(self.started('2027-01-04T11:00'), [weekly, intake])  # Monday
        self.assertIn('monty-connections-rides.yml', self.started('2027-01-07T01:45'))
        self.assertNotIn('monty-connections-rides.yml', self.started('2027-01-06T01:45'))
        self.assertIn('monty-betfair-monthly.yml', self.started('2027-02-06T05:40'))
        self.assertNotIn('monty-betfair-monthly.yml', self.started('2027-02-05T05:40'))
        self.assertEqual(self.started('2027-01-04T07:00', count=1), [])      # already ran

    def test_late_scorecard_carries_past_midnight_and_uses_saved_results_only(self):
        from operations.recovery_planner import JOBS, job_start
        self.assertEqual([(j['at'], j['inputs']) for j in JOBS if j['workflow'] == 'monty-scorecard.yml'], [('21:35', ()), ('23:00', ('cached=true',))])
        self.assertEqual([j['at'] for j in JOBS if j['workflow'] == 'monty-scorecard.yml' and job_start(j, self.at('2027-01-03T00:10'))], ['23:00'])

    def test_one_start_per_round_and_a_failure_is_retried_without_blocking(self):
        from operations.recovery_planner import run_jobs
        settled, sent, broken = set(), [], [True]

        def start(job):
            if broken[0] and 'tas' in job['workflow']:
                raise OSError('down')
            sent.append(job['workflow'])
        go = lambda when: run_jobs(self.at(when), runs=lambda j, s: 0, start=start, settled=settled)  # noqa: E731
        go('2027-01-03T22:05')
        self.assertEqual(sent, ['monty-scorecard.yml'])
        broken[0] = False
        for when in ('22:10', '22:15', '22:20'):
            go('2027-01-03T' + when)
        self.assertEqual(sent, ['monty-scorecard.yml', 'tas-stewards.yml', 'rq-stewards-research.yml'])

    def test_starts_are_staggered(self):
        from operations.recovery_planner import JOBS, TIPS_SLOTS
        times = sorted([int(j['at'][:2]) * 60 + int(j['at'][3:]) for j in JOBS] + list(TIPS_SLOTS) + [8 * 60 + 10, 19 * 60 + 45])
        self.assertGreaterEqual(min(b - a for a, b in zip(times, times[1:])), 15)

    def test_only_the_safety_net_is_left_on_githubs_cron(self):
        from pathlib import Path
        import re
        from operations.recovery_planner import JOBS
        folder = Path(__file__).parent / '.github' / 'workflows'
        timed = [p.name for p in folder.glob('*.yml') if re.search(r'^\s*- cron:', p.read_text(), re.M)]
        self.assertEqual(timed, ['monty-operations.yml'])
        for job in JOBS:
            if not job['private']:
                self.assertIn('workflow_dispatch:', (folder / job['workflow']).read_text(), job['workflow'])


class TipsTimer(unittest.TestCase):
    """Owner 1 Jan 2027: Monty's own timer starts the tips and Kash capture."""

    def at(self, hhmm):
        from datetime import datetime
        from operations.morning_watchdog import BRISBANE
        h, m = map(int, hhmm.split(':'))
        return datetime(2027, 1, 2, h, m, 2, tzinfo=BRISBANE)

    def test_due_times(self):
        from operations.recovery_planner import tips_slot
        self.assertIsNone(tips_slot(self.at('07:40')))
        self.assertEqual(f"{tips_slot(self.at('07:45')):%H:%M}", '21:45')
        self.assertIsNone(tips_slot(self.at('08:50')))
        self.assertEqual(tips_slot(self.at('10:30')), tips_slot(self.at('10:00')))
        self.assertIsNone(tips_slot(self.at('23:00')))

    def test_once_per_slot(self):
        from operations.recovery_planner import collect_tips
        sent = []
        self.assertTrue(collect_tips(self.at('07:45'), runs=0, dispatch=lambda: sent.append(1)))
        self.assertFalse(collect_tips(self.at('07:50'), runs=1, dispatch=lambda: sent.append(1)))
        self.assertFalse(collect_tips(self.at('07:00'), runs=0, dispatch=lambda: sent.append(1)))
        self.assertEqual(len(sent), 1)

    def test_tips_failure_never_stops_the_racing_tick(self):
        from datetime import timedelta
        from operations.recovery_planner import loop
        clock = [self.at('08:10')]
        ticks = []
        def broken(now):
            raise OSError('github down')
        loop(clock=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + timedelta(seconds=s)),
             once=lambda: ticks.append(1), active=lambda now: now < self.at('08:20'), tips=broken)
        self.assertEqual(len(ticks), 3)          # 08:10, 08:15 and 08:20


if __name__ == '__main__':
    unittest.main()
