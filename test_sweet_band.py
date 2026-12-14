import unittest

from operations import sweet_band


def fc(date, p6=0.29, p_top=0.30):
    rest = (1 - p_top - p6) / 3
    runners = [dict(number='1', probability=p_top, odds=4.5), dict(number='2', probability=p6, odds=6.5)] + \
        [dict(number=str(n), probability=rest, odds=12.0) for n in (3, 4, 5)]
    return dict(date=date, races=[dict(meeting='Terang', race='4', models=dict(V6=dict(ranked_runners=runners)))])


class SweetBand(unittest.TestCase):
    def top(self, forecast):
        return max(forecast['races'][0]['models']['V6']['ranked_runners'], key=lambda r: r['probability'])['number']

    def test_band_runner_within_five_percent_becomes_top_from_16_dec(self):
        out, changed = sweet_band.boost(fc('2026-12-16'))
        self.assertEqual(self.top(out), '2')
        self.assertEqual(changed, {('Terang', '4')})
        self.assertAlmostEqual(sum(r['probability'] for r in out['races'][0]['models']['V6']['ranked_runners']), 1.0)

    def test_gap_too_big_or_before_16_dec_changes_nothing(self):
        out, changed = sweet_band.boost(fc('2026-12-16', p6=0.25))
        self.assertEqual((self.top(out), changed), ('1', set()))
        original = fc('2026-12-15')
        out, changed = sweet_band.boost(original)
        self.assertIs(out, original)

    def test_band_edges(self):
        self.assertTrue(sweet_band.in_band(6.0))
        self.assertTrue(sweet_band.in_band(7.99))
        self.assertFalse(sweet_band.in_band(8.0))
        self.assertFalse(sweet_band.in_band(5.99))


if __name__ == '__main__':
    unittest.main()
