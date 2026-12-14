import unittest
from reconcile_frozen_checkpoint import reconcile


class ReconcileTests(unittest.TestCase):
    def test_classifies_absent_invalid_and_partially_joined(self):
        def p(m, tab):
            return dict(WIN_MARKET_ID=m, TAB_NUMBER=tab)
        def q(m, tab, price='5', state='WINNER'):
            return dict(p(m, tab), BEST_AVAIL_BACK_AT_SCHEDULED_OFF=price, STATE_CODE='VIC',
                        RACE_TYPE='Hcap', WIN_RESULT=state)
        rows = [p('a','1'), p('a','2'), p('b','1'), p('c','1'), p('d','1')]
        market = [q('a','1'), q('c','1', ''), q('d','2')]
        result = reconcile(rows, market)
        self.assertEqual(result['v6_markets'], 4)
        self.assertEqual(result['legacy_joined_races'], 1)
        self.assertEqual(result['legacy_partial_or_duplicate_roster_races'], 1)
        self.assertEqual(result['market_absent'], 1)
        self.assertEqual(result['market_present_no_eligible_quotes_or_status'], 1)
        self.assertEqual(result['eligible_market_no_matching_tab'], 1)
        self.assertEqual(result['v6_lost_runner_keys'], 4)
