"""Recovery planner: urgency window, measured rate, spacing and budget caps (dry-run logic)."""
import json
import unittest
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

    def test_runs_when_enough_urgent_races(self):
        d = plan(register(*self.busy()), {}, NOW, self.budget)
        self.assertTrue(d['run'], d['reasons'])
        self.assertEqual(d['mode'], 'dry-run')

    def test_excludes_closed_unsupported_assessed_and_far_races(self):
        reg = register(entry('assessed', 8, race='1'), entry('not_covered', 8, race='2'), entry('closed', -5, race='3'),
                       entry('stale_prices', 60, race='4'), entry('stale_prices', 0.5, race='5'))
        d = plan(reg, {}, NOW, self.budget)
        self.assertFalse(d['run'])
        self.assertEqual((d['outstanding'], d['urgent']), (1, []))

    def test_quiet_period_triggers_without_urgent_races(self):
        reg = register(*[entry('stale_prices', 120, race=str(i)) for i in range(1, 30)],
                       attempts=[dict(run='a', at=(NOW - timedelta(minutes=50)).isoformat())])
        self.assertTrue(plan(reg, {}, NOW, self.budget)['run'])
        reg['attempts'] = [dict(run='a', at=(NOW - timedelta(minutes=20)).isoformat())]
        self.assertFalse(plan(reg, {}, NOW, self.budget)['run'])

    def test_spacing_and_caps(self):
        recent = [dict(run='x', at=(NOW - timedelta(minutes=4)).isoformat())]
        self.assertIn('a capture ran in the last 10 minutes', plan(register(*self.busy(), attempts=recent), {}, NOW, self.budget)['reasons'])
        autos = [dict(run=f'{i}-auto', at='2026-12-05T00:00:00+00:00', credits=dict(measured_total=7)) for i in range(8)]
        reasons = plan(register(*self.busy(), attempts=autos), {}, NOW, self.budget)['reasons']
        self.assertIn('daily automatic run cap reached', reasons)
        reasons = plan(register(*self.busy()), dict(today=299, soft_limit_today=300), NOW, self.budget)['reasons']
        self.assertIn('daily soft credit limit reached', reasons)
        reasons = plan(register(*self.busy()), dict(balance=505), NOW, self.budget)['reasons']
        self.assertIn('balance at operational reserve', reasons)

    def test_dispatched_runs_count_toward_caps(self):
        reasons = plan(register(*self.busy()), {}, NOW, self.budget, dispatched_today=8)['reasons']
        self.assertIn('daily automatic run cap reached', reasons)

    def test_measured_rate_used(self):
        attempts = [dict(run='a', at='2026-12-05T01:55:00+00:00', newly_assessed=0, outstanding_before=60)] * 2
        d = plan(register(*self.busy(n=6), attempts=attempts), {}, NOW, self.budget)
        self.assertEqual(d['recovery_rate'], 0)
        self.assertFalse(d['run'])


if __name__ == '__main__':
    unittest.main()
