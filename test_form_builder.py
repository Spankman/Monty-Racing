import json
import unittest

from operations import form_builder as fb


def run(day, venue, race, pos, field, **kw):
    return dict(date=day, venue=venue, race_number=race, position=pos, field_size=field, **kw)


ROWS = [
    dict(input='Alpha', available=True, form=dict(runs=[
        run('2025-05-01', 'Doomben', 3, 1, 8, distance_m=1200, jockey='J One', weight_kg=57),
        run('2025-05-20', 'Doomben', 2, 1, 6, trial=True),
        run('2025-06-07', 'Eagle Farm', 4, 2, 3, distance_m=1400, jockey='J One', weight_kg=58, barrier=2, margin_l=0.5, sp=3.1),
        run('2025-06-07', 'Eagle Farm', 4, 2, 3),                                     # duplicate start
    ])),
    dict(input='Bravo', available=True, form=dict(runs=[
        run('2025-06-07', 'Eagle Farm', 4, 1, 3, distance_m=1400, jockey='J Two', barrier=1),
        run('2025-06-07', 'Eagle Farm', 2, 5, 9, distance_m=1000, jockey='J Two'),        # same-day earlier race
    ])),
    dict(input='Charlie', available=True, form=dict(runs=[run('2025-06-07', 'Eagle Farm', 4, 3, 3, jockey='J One')])),
    dict(input='Ghost', available=True, form=dict(ambiguous=True, runs=[run('2025-06-07', 'Eagle Farm', 4, 1, 3)])),
    dict(input='Gone', available=False),
]


class FormBuilder(unittest.TestCase):
    def setUp(self):
        self.races, self.summary = fb.build(ROWS, '2025-06-01', '2025-07-31')
        self.race = next(r for r in self.races if r['race_id'] == '2025-06-07|eaglefarm|4')

    def test_prior_starts_are_strictly_earlier_dates_and_exclude_trials(self):
        alpha = self.race['runners'][1]       # barrier 2
        f = alpha['features']
        self.assertEqual(f['prior_starts'], 1)
        self.assertEqual(f['pct_last1'], 1.0)
        self.assertEqual(f['days_since'], 37)
        self.assertEqual(f['distance_change'], 200)
        self.assertEqual(f['weight_change'], 1)
        bravo = self.race['runners'][0]
        self.assertEqual(bravo['features']['prior_starts'], 0)      # same-day race 2 never admitted

    def test_target_labels_never_leave(self):
        for r in self.races:
            for o in r['runners']:
                for k in fb.LABELS:
                    self.assertNotIn(k, o['current'])
                self.assertNotIn('Alpha', str(o))

    def test_connections_use_only_earlier_dates(self):
        alpha = self.race['runners'][1]['features']['jockey']
        self.assertEqual((alpha['starts'], alpha['wins']), (1, 1))
        charlie = self.race['runners'][2]['features']['jockey']
        self.assertEqual(charlie['starts'], 1)

    def test_eligibility_and_audit(self):
        self.assertTrue(self.race['whole_field'])
        self.assertFalse(self.race['history_ok'])     # 1 of 3 starters with history < 70%
        a = self.summary['audit']
        self.assertEqual((a['rows_ambiguous'], a['rows_unavailable'], a['runs_duplicate'], a['trials']), (1, 1, 1, 1))
        self.assertEqual(self.summary['counts']['races'], 2)

    def test_partial_field_flagged(self):
        r2 = next(r for r in self.races if r['race_id'] == '2025-06-07|eaglefarm|2')
        self.assertFalse(r2['whole_field'])
        self.assertEqual((r2['declared'], r2['observed']), (9, 1))



class BetfairRoster(unittest.TestCase):
    def test_roster_and_baseline_by_tab_number_without_results(self):
        import csv, gzip, os, tempfile
        d = tempfile.mkdtemp()
        cols = ['LOCAL_MEETING_DATE', 'TRACK', 'RACE_NO', 'RACING_TYPE', 'WIN_MARKET_ID', 'SELECTION_ID', 'TAB_NUMBER',
                'SCHEDULED_RACE_TIME', 'BEST_AVAIL_BACK_AT_SCHEDULED_OFF', 'WIN_RESULT', 'WIN_BSP']
        rows = [['2025-06-07', 'Eagle Farm', '4', 'Thoroughbred', 'M1', str(100 + n), str(n), '13:00:00', b, w, '9.9']
                for n, b, w in ((1, '2.0', 'WINNER'), (2, '3.0', 'LOSER'), (3, '6.0', 'LOSER'))]
        with gzip.open(os.path.join(d, 'ANZ_Thoroughbreds_2025_06.csv.gz'), 'wt', newline='') as fh:
            w = csv.writer(fh); w.writerow(cols); w.writerows(rows)
        rows_pe = [dict(input=h, available=True, form=dict(runs=[run('2025-06-07', 'Eagle Farm', 4, 1, 3, number=n)]))
                   for h, n in (('A', 1), ('B', 2), ('C', 3))]
        races, _ = fb.build(rows_pe, '2025-06-01', '2025-06-30')
        fb.attach_betfair(races, fb.load_betfair(d, ['2025-06']))
        bf = races[0]['betfair']
        self.assertTrue(bf['roster_complete'])
        self.assertAlmostEqual(sum(bf['market_baseline']['probability'].values()), 1.0)
        self.assertAlmostEqual(bf['market_baseline']['probability']['1'], 0.5)
        text = json.dumps(races)
        self.assertNotIn('WINNER', text)
        self.assertNotIn('9.9', text)
        self.assertEqual({o['selection_id'] for o in races[0]['runners']}, {'101', '102', '103'})
        self.assertEqual(fb.betfair_summary(races)['2025-06']['roster_complete'], 1)

    def test_race_scoped_name_match_when_pe_has_no_tab_number(self):
        import csv, gzip, os, tempfile
        d = tempfile.mkdtemp()
        cols = ['LOCAL_MEETING_DATE', 'TRACK', 'RACE_NO', 'WIN_MARKET_ID', 'SELECTION_ID', 'TAB_NUMBER', 'SELECTION_NAME',
                'SCHEDULED_RACE_TIME', 'BEST_AVAIL_BACK_AT_SCHEDULED_OFF']
        with gzip.open(os.path.join(d, 'ANZ_Thoroughbreds_2025_06.csv.gz'), 'wt', newline='') as fh:
            w = csv.writer(fh); w.writerow(cols)
            for n, h, b in ((1, 'Alpha', '2.0'), (2, 'Bravo', '3.0')):
                w.writerow(['2025-06-07', 'Eagle Farm', '4', 'M1', str(100 + n), str(n), f'{n}. {h}', '13:00:00', b])
        rows_pe = [dict(input=h, available=True, form=dict(runs=[run('2025-06-07', 'Eagle Farm', 4, 1, 2)]))
                   for h in ('Alpha', 'Bravo')]
        races, _ = fb.build(rows_pe, '2025-06-01', '2025-06-30')
        fb.attach_betfair(races, fb.load_betfair(d, ['2025-06']))
        self.assertTrue(races[0]['betfair']['roster_complete'])
        self.assertEqual({(o['number'], o['match_method']) for o in races[0]['runners']},
                         {('1', 'race_scoped_name'), ('2', 'race_scoped_name')})


if __name__ == '__main__':
    unittest.main()
