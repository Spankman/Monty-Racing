import unittest
from research.pace_position_calibrated import evaluate, best_weights, history_value
from collections import Counter
from datetime import date


class CalibratedPaceTests(unittest.TestCase):
    def test_no_same_day_or_wrong_checkpoint_history(self):
        fields={
            date(2022,12,31): [('a',200,[('x',0,0),('y',.5,.5),('z',1,1)])],
            date(2023,1,1): [('b',200,[('x',0,0),('y',.5,.5),('w',1,1)]),
                             ('c',250,[('u',0,0),('v',.5,.5),('z',1,1)])],
            date(2023,1,2): [('d',200,[('x',0,0),('y',.5,.5),('w',1,1)])],
        }
        out=evaluate(fields,date(2023,1,1))
        self.assertEqual(out['forecast_fields'],3)
        self.assertEqual(out['no_history_runners'],4)
        self.assertEqual(out['two_plus_runners'],2)
        self.assertEqual(out['all_runners_prior_fields'],1)
        self.assertEqual(history_value([(date(2023,1,1),250,.1)],200),(.5,0))

    def test_prior_fit_and_neutral_small_sample(self):
        loss=Counter({(0,0):20,(1,0):1})
        # All unlisted weights need realistic larger aggregate losses.
        from research.pace_position_calibrated import GRID
        loss.update({w:100 for w in GRID if w not in loss})
        self.assertEqual(best_weights(loss,29,'no_history'),(0,0))
        self.assertEqual(best_weights(loss,30,'no_history'),(1,0))

    def test_duplicate_horse_same_day_skips_ambiguous_fields(self):
        fields={date(2023,1,1): [('a',200,[('x',0,0),('y',.5,.5),('z',1,1)]),
                                ('b',200,[('x',0,0),('u',.5,.5),('v',1,1)])]}
        self.assertEqual(evaluate(fields)['duplicate_day_fields_skipped'],2)
