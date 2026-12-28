from datetime import date, datetime, timezone
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from research import v7_form_shadow_20261228 as shadow


class V7FormShadowTest(TestCase):
    def setUp(self):
        self.rows = [dict(date='2026-12-28', country='AU', meeting='Synthetic', race='1',
                          number=str(n), horse=f'Example {n}', field_size='3', odds=str(price),
                          market_source='forecast', v6_source='forecast', v7_source='forecast',
                          price_time='2026-12-28T04:00:00Z', identity_time='2026-12-28T04:00:30Z',
                          v6_time='2026-12-28T04:01:00Z', v7_time='2026-12-28T04:01:00Z',
                          start_time='2026-12-28T04:20:00Z', form_time='2026-12-28T03:59:00Z',
                          form_source='form', days_since_last='11', prep_stage='2',
                          distance_change_m='200', class_change='2', v6_probability=str(p),
                          v7_probability=str(p))
                     for n, price, p in [(1, 3, .6), (2, 4, .3), (3, 10, .1)]]

    def test_no_double_counting_and_band_edges(self):
        result, reason = shadow.evaluate(self.rows, ('prep', 'distance', 'class'))
        self.assertIsNone(reason)
        self.assertEqual(result['probabilities']['v7'], [.6, .3, .1])
        self.assertEqual(result['picks_by_band']['sweet_proxy']['prep'], 2)
        self.assertEqual(result['picks_by_band']['longshot_proxy']['distance'], 3)
        price, _ = shadow.evaluate(self.rows, ())
        self.assertNotIn('prep', price['probabilities'])

    def test_missing_future_and_stale_inputs_are_not_promoted(self):
        for row in self.rows:
            row['form_time'] = '2026-12-28T04:02:00Z'
        result, _ = shadow.evaluate(self.rows, ('prep',))
        self.assertEqual(result['factors_known'], {'prep': 0})
        self.assertNotIn('prep', result['probabilities'])
        for row in self.rows:
            row['price_time'] = '2026-12-28T03:55:00Z'
        self.assertEqual(shadow.evaluate(self.rows, ('prep',)), (None, 'incompatible_price_clock'))
        with self.assertRaisesRegex(ValueError, 'inadmissible'):
            shadow.read_day(Path('2024-01.csv.gz'), date(2024, 1, 1))

    def test_named_bookmaker_and_immutable_sidecar(self):
        now = datetime(2026, 12, 28, 4, 2, tzinfo=timezone.utc)
        quotes = {int(r['number']): dict(bookmaker='Synthetic Book', odds=r['odds'],
                                       observed_at=r['price_time'], forecast_source='forecast') for r in self.rows}
        self.assertIsNone(shadow.prospective_packet(self.rows, now, (), quotes))
        packet = shadow.prospective_packet(self.rows, now, ('prep',), quotes)
        self.assertEqual(packet['race_identity'], ('2026-12-28', 'AU', 'Synthetic', '1'))
        sink = Mock()
        with patch.object(shadow, 'datetime', wraps=datetime) as clock:
            clock.now.return_value = now
            shadow.archive_packet(packet, sink)
        args, kwargs = sink.commit.call_args
        self.assertEqual(tuple(args[0]), kwargs['create_only'])
        self.assertTrue(next(iter(args[0])).startswith(shadow.ROOT + '/'))
        outcome = dict(status='final', race_identity=list(packet['race_identity']),
                       runners=[dict(number=int(r['number']), horse=r['horse'],
                                     position=int(r['number']), scratched=False) for r in self.rows])
        settlement = shadow.settle_packet(packet, outcome, now)
        self.assertEqual(settlement['gross_quote_returns']['short']['prep'], 2)
        self.assertIsNone(shadow.settle_packet(packet, outcome, shadow.stamp(packet['start_time'])))
        outcome['runners'][0]['scratched'] = True
        self.assertIsNone(shadow.settle_packet(packet, outcome, now))
        quotes[2]['bookmaker'] = 'Unmatched Book'
        self.assertIsNone(shadow.prospective_packet(self.rows, now, ('prep',), quotes))
