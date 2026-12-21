import math
import unittest
from unittest.mock import patch
from operations import v7_portable_recent as v

class PortableRecent(unittest.TestCase):
    def test_prior_exact_earlier_and_match(self):
        runner={'scratched':False,'runs':[{'date':'2026-12-20','status':'ran','position':1},{'date':'2026-12-15','status':'ran','position':2},{'date':'2026-12-01','status':'ran','position':1},{'date':'2026-12-21','status':'ran','position':99}]}
        row={'days_since_run_log':math.log(2),'last3_win_rate':2.3/6}
        x=v.prior_input('2026-12-21',runner,row)
        self.assertEqual(x['last3_wins'],2)
        self.assertIsNone(v.prior_input('2026-12-21',runner,dict(row,last3_win_rate=.99)))
        self.assertIsNone(v.prior_input('2026-12-21',dict(runner,scratched=True),row))
    def test_v7_only_full_field_rollback_and_purpose(self):
        rows=[{'number':str(i),'bookmaker':'TAB'} for i in range(1,4)]
        base={str(i):{'pi_probability':1/3,'signals':[]} for i in range(1,4)}
        race={'scheduled_start':'2026-12-21T03:45:00Z','data_completeness':{'active_runners':3},'market_integrity':{'complete_price_vector':True},'pi_runner_inputs':{str(i):{'portable_recent':{'revision':v.REVISION,'day':'2026-12-21','days_log':math.log(2+i),'last3_wins':4-i}} for i in range(1,4)}}
        self.assertIs(v.augment(race,rows,base,'V6','top'),base)
        top=v.augment(race,rows,base,'V7','top')
        rough=v.augment(race,rows,base,'V7','roughie')
        self.assertGreater(top['3']['pi_probability'],top['1']['pi_probability'])
        self.assertGreater(rough['1']['pi_probability'],rough['3']['pi_probability'])
        self.assertAlmostEqual(sum(x['pi_probability'] for x in rough.values()),1)
        self.assertEqual(base['1']['signals'],[])
        with patch.dict('os.environ',{'MONTY_V7_PORTABLE_RECENT':'off'}):
            self.assertIs(v.augment(race,rows,base,'V7','top'),base)
        del race['pi_runner_inputs']['3']
        self.assertIs(v.augment(race,rows,base,'V7','roughie'),base)
