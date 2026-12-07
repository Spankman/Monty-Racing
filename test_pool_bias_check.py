import unittest
from operations import pool_bias_check as P


def race(order_nums=('1', '2', '3', '4', '5'), qn=12.0, tf=80.0):
    sps = {'1': 2.5, '2': 4.0, '3': 6.0, '4': 9.0, '5': 15.0}
    pos = {n: i + 1 for i, n in enumerate(order_nums)}
    return dict(country='AU', category='horse', status='final',
                runners=[dict(number=int(n), status='ran', sp=sp, position=pos[n]) for n, sp in sps.items()],
                dividends=dict(exotics=[dict(code='QN', product='NSW', amount=qn), dict(code='TF', product='NSW', amount=tf)]))


class PoolBias(unittest.TestCase):
    def test_rules_and_periods(self):
        codes, res, calib = P.analyse([('2026-08-01', [race()]), ('2026-10-05', [race(('2', '1', '3', '4', '5'))])])
        self.assertEqual(codes['QN'], 2)
        dev = res['QN ranks 1+2']['develop']
        self.assertEqual(dev, [('2026-08-01', 1.0, 12.0)])
        self.assertEqual(res['TF 1-2-3']['develop'][0][2], 80.0)
        self.assertEqual(res['TF 2-1-3']['check'][0][2], 80.0)
        self.assertEqual(P.roi(dev)['roi'], 11.0)


if __name__ == '__main__':
    unittest.main()
