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


class FormFavFallback(unittest.TestCase):
    def test_only_missing_final_races_are_fetched_and_read(self):
        calls = []

        class Fake:
            def get(self, path, params):
                calls.append((path, params.get('track'), params.get('race')))
                if path == '/form/meetings':
                    return dict(meetings=[dict(slug='bendigo', name='Bendigo', country='au',
                                               races=[dict(raceNumber=5), dict(raceNumber=6), dict(raceNumber=7)]),
                                          dict(slug='ellerslie', name='Ellerslie', country='nz', races=[dict(raceNumber=1)])])
                if params['race'] == 6:
                    return dict(resultStatus='final', track='Bendigo',
                                placings=[dict(number=10, position=1, name='Singles Moment'), dict(number=3, position=2)])
                return dict(resultStatus='interim', placings=[])
        have = {race_key('Bendigo', 5)}
        races = results_fallback.formfav_results('2026-12-13', have, race_key, client=Fake())
        self.assertEqual([(r['venue'], r['race_number'], r['placings'][0]['number']) for r in races], [('Bendigo', 6, 10)])
        self.assertEqual([c for c in calls if c[0] == '/results'], [('/results', 'bendigo', 6), ('/results', 'bendigo', 7)])


    def test_published_picks_are_asked_directly_when_the_meeting_list_is_empty(self):
        asked = []

        class Fake:
            def get(self, path, params):
                if path == '/form/meetings':
                    return dict(meetings=[])
                asked.append((params['track'], params['race']))
                return dict(resultStatus='final', placings=[dict(number=3, position=1), dict(number=1, position=2)])
        races = results_fallback.formfav_results('2026-12-13', {race_key('Hobart', 8)}, race_key, client=Fake(),
                                                 wanted=[('Nowra', '8'), ('Hobart', '8'), ('Sunshine Coast', 7)])
        self.assertEqual(asked, [('nowra', 8), ('sunshine-coast', 7)])
        self.assertEqual([(r['venue'], r['race_number']) for r in races], [('Nowra', 8), ('Sunshine Coast', 7)])


    def test_non_final_puntersedge_race_is_filled_and_replaced(self):
        pe = [dict(country='AU', venue='Nowra', race_number=8, status='interim', placings=[])]
        ff = [dict(country='AU', venue='Nowra', race_number=8, status='final', placings=[dict(number=3, position=1)])]
        self.assertEqual(results_fallback.settled_keys(pe, race_key), set())
        merged, added = results_fallback.fill_missing(pe, ff, race_key)
        self.assertEqual((added, len(merged), merged[0]['status']), (1, 1, 'final'))


if __name__ == '__main__':
    unittest.main()
