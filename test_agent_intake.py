"""Agent assignment intake: owner only, required fields, duplicate guard, not-started flag, no Monty trigger."""
import unittest
from datetime import datetime, timezone

from operations import agent_intake

NOW = datetime(2026, 12, 6, 2, 0, tzinfo=timezone.utc)


def issue(n, agent='Codex', task='Settle the day board', user='Spankman', created='2026-12-06T01:50:00Z', labels=()):
    body = f"### Agent\n\n{agent}\n\n### Priority\n\nHigh\n\n### Task\n\n{task}\n\n### PuntersEdge credit budget\n\n10\n\n### Notes, files owned, approvals\n\n_No response_\n"
    return dict(number=n, title='[Assignment] job', body=body, user=dict(login=user), created_at=created,
                labels=[dict(name=l) for l in labels])


class Intake(unittest.TestCase):
    def test_queue_with_codex_launch_text(self):
        d = agent_intake.intake(issue(10), [issue(10)], NOW)
        self.assertEqual(d['labels'], ['agent:codex', 'state:queued'])
        self.assertIn('@codex Monty assignment #10', d['comment'])

    def test_owner_only_and_required_fields(self):
        self.assertEqual(agent_intake.intake(issue(10, user='someone'), [], NOW)['action'], 'ignore')
        self.assertEqual(agent_intake.intake(issue(10, task='_No response_'), [], NOW)['action'], 'reject')

    def test_duplicate_within_24h_closed(self):
        d = agent_intake.intake(issue(11, task='settle  the DAY board'), [issue(10), issue(11)], NOW)
        self.assertEqual((d['action'], d['of']), ('duplicate', 10))
        old = issue(9, created='2026-12-04T00:00:00Z')
        self.assertEqual(agent_intake.intake(issue(11), [old], NOW)['action'], 'queue')
        self.assertEqual(agent_intake.intake(issue(11, agent='Claude'), [issue(10)], NOW)['action'], 'queue')

    def test_not_started_flag(self):
        q = issue(10, created='2026-12-04T00:00:00Z', labels=['state:queued'])
        self.assertTrue(agent_intake.stale(q, [], NOW))
        self.assertFalse(agent_intake.stale(q, [dict(body='STARTED — task link')], NOW))
        self.assertFalse(agent_intake.stale(issue(10, labels=['state:queued']), [], NOW))

    def test_assignment_titles_do_not_trigger_monty(self):
        from operations.transport import addressed_to_monty
        self.assertFalse(addressed_to_monty(dict(title='[Assignment] RM6 review', user=dict(login='Spankman'))))
        self.assertFalse(addressed_to_monty(dict(title='[Assignment] Doomben 3 audit', user=dict(login='Spankman'))))


if __name__ == '__main__':
    unittest.main()
