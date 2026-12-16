import unittest

from operations import slip_runs


def s(p, race):
    return dict(meeting='M', race=str(race), probability=p, model_version='V6')


def r(score, race, engine='V6'):
    return dict(meeting='M', race=str(race), ruffy_score=score, model_version=engine)


class Top3Combined(unittest.TestCase):
    def test_top_three_overall_with_ties_from_16_dec(self):
        sweet = [s(.2745, 1), s(.2638, 2), s(.2527, 3), s(.2515, 4), s(.17, 5)]
        rough = [r(.0942, 6), r(.0922, 7), r(.0912, 8), r(.0416, 9, 'V7'), r(.028, 10, 'V7')]
        got_s, got_r = slip_runs.top3_combined(sweet, rough)
        self.assertEqual([x['race'] for x in got_s], ['1', '2', '3'])
        self.assertEqual([x['race'] for x in got_r], ['6', '7', '8'])

    def test_tie_at_third_keeps_the_whole_group(self):
        rough = [r(.09, 1), r(.08, 2), r(.07, 3, 'V7'), r(.07, 4), r(.01, 5)]
        self.assertEqual([x['race'] for x in slip_runs.top3_combined([], rough)[1]], ['1', '2', '3', '4'])

    def test_picks_applies_from_16_dec_only(self):
        runs = [dict(sweet=[s(.3 - i / 100, i) for i in range(1, 6)], roughies=[r(.1 - i / 100, i) for i in range(6, 12)])]
        self.assertEqual([len(x) for x in slip_runs.picks(dict(runs=runs), '2026-12-16')], [3, 3])
        self.assertEqual(len(slip_runs.picks(dict(runs=runs), '2026-12-15')[0]), 5)


if __name__ == '__main__':
    unittest.main()
