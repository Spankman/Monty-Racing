import unittest

from operations import results_fallback
from operations.scorecard import index_results, race_key


class KrokFallback(unittest.TestCase):
    def test_reads_nested_meetings_and_fills_only_missing_races(self):
        payload = dict(success=True, data=[dict(
            venue='Bendigo', country='AU', races=[
                dict(race_number=6, results=[dict(tab_number=10, finish_position=1, sp=4.8),
                                            dict(tab_number=3, finish_position=2)]),
                dict(race_number=7, results=[dict(tab_number=1, finish_position=2)])])])   # no winner: skipped
        races = results_fallback.parse(payload)
        self.assertEqual([(r['venue'], r['race_number']) for r in races], [('Bendigo', 6)])
        self.assertEqual(races[0]['placings'][0], dict(number=10, position=1, win_price=4.8))
        pe = [dict(country='AU', venue='Hobart', race_number=8, status='final', placings=[dict(number=6, position=1)])]
        merged, added = results_fallback.fill_missing(pe, races + [dict(races[0], venue='Hobart', race_number=8)], race_key)
        self.assertEqual(added, 1)
        self.assertIn(race_key('Bendigo', 6), index_results(merged))

    def test_flat_races_and_non_au_ignored_and_errors_never_raise(self):
        payload = dict(data=[dict(track='Moe', race_no='1', country='AU', placings=[dict(number=1, position='1st')]),
                             dict(track='Ellerslie', race_no=2, country='NZ', placings=[dict(number=3, position=1)])])
        self.assertEqual([(r['venue'], r['race_number']) for r in results_fallback.parse(payload)], [('Moe', 1)])
        def boom(path, params):
            raise ValueError('down')
        self.assertEqual(results_fallback.krok_results('2026-12-13', get=boom), [])
        self.assertEqual(results_fallback.shape(dict(a=[dict(b=1)])), dict(a=[dict(b='int')]))


if __name__ == '__main__':
    unittest.main()
