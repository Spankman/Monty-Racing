"""Owner 15 Dec 09:32: $6–$7.99 is a 5% form factor: rating = 85% V6 + 10% tips + 5% band (live from 16 Dec)."""
import unittest

from operations import sweet_band, tips_blend


def forecast(date):
    v6 = [dict(number='1', probability=0.40, odds=2.5), dict(number='2', probability=0.30, odds=6.5),
          dict(number='3', probability=0.20, odds=7.0), dict(number='4', probability=0.10, odds=15.0)]
    return dict(date=date, captured_at=f'{date}T00:00:00+00:00', races=[dict(
        meeting='Terang', race=4, scheduled_start=f'{date}T05:00:00Z', models=dict(V6=dict(ranked_runners=v6)))])


def tip(date, number):
    return dict(date=date, meeting='Terang', race=4, number=number, horse='x', source='a',
                published_at='2026-12-01T00:00:00+00:00', captured_at='x')


class BandFactor(unittest.TestCase):
    def probs(self, out):
        return {r['number']: r['probability'] for r in out['races'][0]['models']['V6']['ranked_runners']}

    def test_85_10_5_mix(self):
        out, summary = tips_blend.apply(forecast('2026-12-16'), [tip('2026-12-16', 1)], weight=0.10, band_weight=0.05)
        p = self.probs(out)
        self.assertAlmostEqual(p['1'], 0.85 * 0.40 + 0.10)
        self.assertAlmostEqual(p['2'], 0.85 * 0.30 + 0.025)          # two band runners share the 5%
        self.assertAlmostEqual(p['4'], 0.85 * 0.10)
        self.assertAlmostEqual(sum(p.values()), 1.0)
        self.assertEqual(summary['band_weight'], 0.05)

    def test_band_only_when_no_tips_and_off_before_16_dec(self):
        out, _ = tips_blend.apply(forecast('2026-12-16'), [], weight=0.10, band_weight=0.05)
        self.assertAlmostEqual(self.probs(out)['3'], 0.95 * 0.20 + 0.025)
        self.assertEqual(sweet_band.weight_for('2026-12-15'), 0.0)
        self.assertEqual(sweet_band.weight_for('2026-12-16'), 0.05)

    def test_band_edges(self):
        self.assertTrue(sweet_band.in_band(6.0))
        self.assertTrue(sweet_band.in_band(7.99))
        self.assertFalse(sweet_band.in_band(8.0))
        self.assertFalse(sweet_band.in_band(5.99))


if __name__ == '__main__':
    unittest.main()
