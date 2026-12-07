import unittest
from operations.scorecard import settle_bet
from operations.scorecard_rollup import rollup


class PermanentScorecardTests(unittest.TestCase):
    def test_unknown_results_are_not_losses(self):
        race = dict(placings=[dict(number=1, position=1), dict(number=2, position=2)])
        self.assertEqual(settle_bet(race, 'WIN', [3])[0], 'UNSETTLED')
        self.assertEqual(settle_bet(race, 'WIN', [1])[0], 'UNSETTLED')
        self.assertEqual(settle_bet(race, 'QUINELLA BOXED', [1, 2])[0], 'HIT_NO_DIVIDEND')
        self.assertEqual(settle_bet(dict(placings=[dict(number=1, position=1),
                                                  dict(number=2, position=1)]),
                                    'WIN', [1])[0], 'UNSETTLED')

    def test_lifetime_separates_groups_and_excludes_unsettled_stake(self):
        win = dict(model='V6', source='overlay', kind='best', bet='WIN', odds=3,
                   qualification='STANDARD', outcome='WIN', stake=1, hypothetical_return=3)
        cards = {'2026-12-07': dict(date='2026-12-07', rows=[win]),
                 '2026-12-08': dict(date='2026-12-08', rows=[
                     dict(win, outcome='UNSETTLED', hypothetical_return=0),
                     dict(win, model='V7', bet='QUINELLA BOXED', outcome='HIT_NO_DIVIDEND')])}
        groups = rollup(cards)['groups']
        v6 = groups['lifetime | V6 | overlay | best | WIN | STANDARD']
        self.assertEqual((v6['selections'], v6['settled'], v6['unresolved'], v6['roi']), (2, 1, 1, 2))
        self.assertIn('weekly/2026-W50 | V7 | overlay | best | QUINELLA BOXED | STANDARD', groups)
