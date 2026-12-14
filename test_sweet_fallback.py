import json
import unittest

from operations.sweet_fallback import fill, protection_key, published_races, relaxed_rows


def row(race, odds, p, number='1'):
    return dict(country='AU', meeting='Orange', race=str(race), odds=odds, probability=p, primary_number=number)


class SweetFallbackTests(unittest.TestCase):
    def test_fixed_band_protection_distinct_races_and_ties(self):
        standard = [row(1, 4, .13)]
        alternatives = [
            row(2, 3.99, .8), row(3, 10.01, .7), row(4, 6, .6), row(5, 7, .22),
            row(5, 8, .21), row(6, 10, .17), row(7, 5, .17),
        ]
        picks = fill(standard, alternatives, {protection_key(row(4, 2, .7))})
        self.assertEqual([r['race'] for r in picks], ['5', '6', '7', '1'])
        self.assertEqual([r['sweet_spot_tier'] for r in fill(standard, alternatives, None)], ['STANDARD'])

    def test_relaxed_rows_choose_strongest_in_band_without_editing_probability(self):
        field = [dict(number='1', odds=2, probability=.55), dict(number='2', odds=3.5, probability=.2),
                 dict(number='3', odds=4, probability=.15), dict(number='4', odds=10, probability=.1)]
        race = dict(row(4, 2,.55), models={'V6': {'ranked_runners': field}})
        leader = row(4, 2,.55)
        rows = relaxed_rows({'races': [race]}, {('AU','orange','4'):leader})
        self.assertEqual((rows[0]['primary_number'], rows[0]['probability']),('3',.15))
        self.assertEqual(leader['primary_number'],'1')

    def test_protection_uses_terminal_ticket_only(self):
        class Sink:
            def read(self, path, *, ref=None):
                if path.endswith('.txt'):
                    return b'BEST BETS'
                return json.dumps({'engines': {'V6': {'best_bets': [row(5, 2, .4)]}}}).encode()
        issues = [{'number': n, 'title': title, 'user': {'login': 'Spankman'}, 'created_at': '2026-12-15T00:00:00Z'}
                  for n,title in [(1,'Monty command: BEST BETS'),(2,'RMA SS')]]
        link = f"https://github.com/Spankman/Monty-Private-Archive/raw/{'a' * 40}/runs/2026-12-15/run/traditional-best-bets.txt"
        self.assertEqual(published_races(Sink(),'2026-12-15',api=lambda _: issues,
                                        find=lambda n,_: {'body':link} if n == 1 else None), {('AU','orange','5')})
        with self.assertRaises(ValueError):
            published_races(Sink(),'2026-12-15',api=lambda _: issues,find=lambda *_: None)
