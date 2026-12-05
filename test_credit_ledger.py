"""Credit ledger: categories, no double counting, projections and warnings."""
import json
import unittest
from datetime import datetime, timezone

from operations import credit_ledger
from test_coverage import Sink

SAT = datetime(2026, 12, 5, 2, 0, tzinfo=timezone.utc)


def credits(capture=7, form=0, unknown=0):
    return dict(capture=dict(measured_credits=capture, unknown_cost_attempts=unknown), pe_form=dict(measured_credits=form))


class Ledger(unittest.TestCase):
    def test_categories(self):
        scored = dict(races=[dict(models=dict(V6=dict(status='SCORED')))])
        self.assertEqual(credit_ledger.categorise(dict(command='RMR'), scored, credits(7, 21))['recovery'], 7)
        self.assertEqual(credit_ledger.categorise(dict(command='RMR'), scored, credits(7, 21))['historical_form'], 21)
        self.assertEqual(credit_ledger.categorise(dict(command='RM6', meeting='Trentham'), dict(races=[]), credits())['failed'], 7)
        self.assertEqual(credit_ledger.categorise(dict(command='RM6'), scored, credits())['routine'], 7)

    def test_record_once_and_report(self):
        sink = Sink()
        amounts = credit_ledger.categorise(dict(command='RMR'), dict(races=[dict(models=dict(V6=dict(status='SCORED')))]), credits(7, 21))
        usage = dict(credits_limit=7500, credits_remaining=6000)
        rep = credit_ledger.record(dict(run='r1', command='RMR', amounts=amounts, account_usage=usage), sink=sink, now=SAT)
        rep = credit_ledger.record(dict(run='r1', command='RMR', amounts=amounts, account_usage=usage), sink=sink, now=SAT)
        self.assertEqual((rep['today'], rep['allowance'], rep['allowance_verified'], rep['balance']), (28, 7500, True, 6000))
        self.assertEqual(len(json.loads(sink.files['credits/2026-12.json'])['entries']), 1)
        self.assertIn("Monty's ledger: today 28", credit_ledger.plain(rep))

    def test_untracked_spend_detected(self):
        sink = Sink()
        zero = dict.fromkeys(credit_ledger.CATEGORIES, 0)
        seven = dict(zero, recovery=7)
        credit_ledger.record(dict(run='a', amounts=seven, account_usage=dict(credits_used=1000, credits_limit=7500)), sink=sink, now=SAT)
        rep = credit_ledger.record(dict(run='b', amounts=seven, account_usage=dict(credits_used=1050, credits_limit=7500,
                                                                               credits_remaining=6450)), sink=sink, now=SAT)
        self.assertEqual((rep['plan_used_today_between_snapshots'], rep['untracked_today']), (50, 43))
        self.assertIn('outside Monty', ' '.join(rep['warnings']))
        self.assertIn('PuntersEdge (all use): 1050 of 7500', credit_ledger.plain(rep))

    def test_warning_over_soft_limit(self):
        sink = Sink()
        amounts = dict.fromkeys(credit_ledger.CATEGORIES, 0)
        amounts['research'] = 400
        rep = credit_ledger.record(dict(run='big', command='research', amounts=amounts), sink=sink, now=SAT)
        self.assertTrue(rep['warnings'])


if __name__ == '__main__':
    unittest.main()
