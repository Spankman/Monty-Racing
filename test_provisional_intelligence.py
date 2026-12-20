"""Provisional Intelligence overlay regressions (offline synthetic races)."""
from copy import deepcopy
import json
import os
import unittest
from unittest.mock import patch

from operations import provisional_intelligence as pi
from operations.daily_best_bets import race_key, select
from operations.ruffies import daily_shortlist, daily_text, MIN_ROUGHIE_ODDS
from operations.tickets import combined
import monty_operations as ops
import test_daily_race_exclusion as exclusion


def strip(rows):
    return [{k: v for k, v in row.items() if k != 'provisional_intelligence'} for row in rows]


class ProvisionalIntelligence(unittest.TestCase):
    def setUp(self):
        fixture = exclusion.DailyRaceExclusion()
        fixture.setUp()
        self.fx = fixture
        self.now = fixture.now
        self.real = pi.load_config()
        # Most tests check the original signals; the always-on favourite-longshot tilt is tested on its own.
        self.config = deepcopy(self.real)
        self.config['signals']['favourite_longshot']['enabled'] = False
        patcher = patch.object(pi, 'load_config', return_value=self.config)
        patcher.start()
        self.addCleanup(patcher.stop)

    def card(self, race_class=None, distance=None):
        races = self.fx.card()
        for race in races:
            if race_class is not None:
                race['provider_race_class'] = race_class
            if distance is not None:
                race['provider_distance_m'] = distance
        return races

    def test_config_matches_reproduced_evidence(self):
        from research.provisional_intelligence_evidence import main
        report, text = main(write=False)
        with open(pi.CONFIG_PATH.with_name('provisional_intelligence_evidence.json')) as handle:
            self.assertEqual(handle.read(), text)
        for name, spec in self.real['signals'].items():
            evidence = (report['retired'].get(name) or report['rq_study'].get(name) or report['continuous'].get(name) or report['signals'].get(name)
                        or report['unreproduced'][name])
            self.assertAlmostEqual(spec['weight'], evidence['shrunk_log_weight'], places=4)
            if evidence['shrunk_log_weight'] == 0:
                self.assertFalse(spec['enabled'])

    def test_favourite_longshot_tilts_towards_short_prices(self):
        rows = [dict(number=1, probability=0.5, odds=2.0), dict(number=2, probability=0.3, odds=3.5),
                dict(number=3, probability=0.2, odds=11.0)]
        config = dict(self.real, signals={'favourite_longshot': self.real['signals']['favourite_longshot']})
        out = pi.adjust({}, rows, config)
        self.assertGreater(out['1']['pi_probability'], 0.5)
        self.assertLess(out['3']['pi_probability'], 0.2)
        self.assertAlmostEqual(sum(v['pi_probability'] for v in out.values()), 1.0)
        config['signals'] = {'favourite_longshot': dict(config['signals']['favourite_longshot'], enabled=False)}
        self.assertAlmostEqual(pi.adjust({}, rows, config)['3']['pi_probability'], 0.2)

    def test_master_switch_and_environment_rollback_restore_baseline_exactly(self):
        races = self.card('CL1', 1400)
        forecast = self.fx.forecast(races)
        baseline = select(forecast, 'V6', self.now, intelligence=False)
        off = dict(self.config, enabled=False)
        with patch.object(pi, 'load_config', return_value=off):
            self.assertEqual(select(forecast, 'V6', self.now), baseline)
            self.assertEqual(daily_shortlist(races, 'V6', self.now, excluded_races=baseline),
                             daily_shortlist(races, 'V6', self.now, excluded_races=baseline, intelligence=False))
        with patch.dict(os.environ, MONTY_PROVISIONAL_INTELLIGENCE='off'):
            self.assertIsNone(pi.active_config(self.config))
            self.assertEqual(select(forecast, 'V6', self.now), baseline)

    def test_missing_inputs_are_neutral(self):
        races = self.card()  # no class or distance recorded
        forecast = self.fx.forecast(races)
        on, off = select(forecast, 'V6', self.now), select(forecast, 'V6', self.now, intelligence=False)
        self.assertEqual(strip(on.values()), strip(off.values()))
        for row in on.values():
            self.assertEqual([s for s in row['provisional_intelligence']['signals'] if s['contribution']], [])
            self.assertAlmostEqual(row['provisional_intelligence']['pi_probability'], row['probability'], places=12)

    def test_frozen_probabilities_and_scores_untouched(self):
        races = self.card('Class 1', 1400)
        before = deepcopy(races)
        choices = select(self.fx.forecast(races), 'V6', self.now)
        rows = daily_shortlist(races, 'V6', self.now, excluded_races=choices)
        self.assertEqual(races, before)
        for row in rows:
            self.assertEqual(row['ruffy_score'], row['predictive_advantage'])
            overlay = row['provisional_intelligence']
            self.assertGreater(overlay['pi_ruffy_score'], row['ruffy_score'])
            self.assertEqual({s['signal'] for s in overlay['signals'] if s['enabled']},
                             {'distance_1200_1599_roughie'})

    def test_overlay_can_reorder_roughies_but_keeps_gates(self):
        # Races 4-7 are roughie candidates; give only the weakest a Class 1 card.
        races = self.card()
        races[6]['provider_distance_m'] = 1400
        choices = select(self.fx.forecast(races), 'V6', self.now)
        strong = dict(self.config, strength=40.0)
        with patch.object(pi, 'load_config', return_value=strong):
            rows = daily_shortlist(races, 'V6', self.now, excluded_races=choices)
        baseline = daily_shortlist(races, 'V6', self.now, excluded_races=choices, intelligence=False)
        self.assertEqual([r['race'] for r in baseline], ['4', '5', '6'])
        self.assertEqual(rows[0]['race'], '7')
        self.assertTrue(all(r['odds'] >= MIN_ROUGHIE_ODDS for r in rows))
        self.assertEqual(len({race_key(r) for r in rows}), len(rows))
        self.assertFalse({race_key(r) for r in rows} & set(choices))
        self.assertIn('PI-2026-12-04.4', '\n'.join(daily_text(dict(daily_ruffies=rows), self.now)))

    def test_standard_qualifiers_never_displaced(self):
        races = self.card('CL2', 1300)
        forecast = self.fx.forecast(races)
        baseline = select(forecast, 'V6', self.now, intelligence=False)
        with patch.object(pi, 'load_config', return_value=dict(self.config, strength=200.0)):
            boosted = select(forecast, 'V6', self.now)
        standards = {k for k, v in baseline.items() if v['qualification'] == 'STANDARD'}
        self.assertTrue(standards <= set(boosted))
        for key in standards:
            self.assertEqual(boosted[key]['primary_number'], baseline[key]['primary_number'])
            self.assertEqual(boosted[key]['selections'], baseline[key]['selections'])

    def test_relaxed_leader_can_change_and_is_labelled(self):
        races = self.card('CL1', 1400)
        for race in races:
            for model in race['models'].values():
                model['best_bets'] = []  # force relaxed path
        forecast = self.fx.forecast(races)
        with patch.object(pi, 'load_config', return_value=dict(self.config, strength=200.0)):
            boosted = select(forecast, 'V6', self.now)
        changed = [row for row in boosted.values() if row['provisional_intelligence']['primary_changed']]
        self.assertTrue(changed)
        for row in changed:
            self.assertGreaterEqual(row['odds'], MIN_ROUGHIE_ODDS)
            self.assertEqual(row['qualification'], 'RELAXED')
            self.assertFalse(row['actual_wager'])
        from operations.daily_best_bets import label
        self.assertIn('distance_1200_1599_roughie', label(changed[0]))

    def test_disabled_signal_contributes_nothing(self):
        config = deepcopy(self.config)
        config['signals']['class_1_2_roughie']['enabled'] = False
        config['signals']['distance_1200_1599_roughie']['enabled'] = False
        race = self.card('CL1', 1400)[0]
        rows = race['models']['V6']['ranked_runners']
        adjusted = pi.adjust(race, rows, config)
        for row in rows:
            self.assertAlmostEqual(adjusted[str(row['number'])]['pi_probability'], row['probability'], places=12)

    def test_class_parsing(self):
        row = dict(number='1', odds=15.0, probability=.1)
        spec = self.config['signals']['class_1_2_roughie']
        for text, expected in [('CL1', 1), ('Class 2', 1), ('CLASS 1 HANDICAP', 1), ('C2', 1),
                               ('CL3', 0), ('BM64', 0), ('Class 12', 0), ('Maiden', 0)]:
            self.assertEqual(pi._class_1_2_roughie(dict(provider_race_class=text), row, spec)[0], expected, text)

    def test_private_derived_forecast_keeps_overlay_inputs(self):
        from operations.private_delivery import derived_forecast
        races = self.card('CL1', 1400)
        data = derived_forecast(self.fx.forecast(races))
        self.assertTrue(all(r['provider_race_class'] == 'CL1' and r['provider_distance_m'] == 1400
                            for r in data['races']))
        view = combined(data, self.now, private_daily_ruffies=True)
        self.assertTrue(any(s['enabled'] for row in view['daily_ruffies']
                            for s in row['provisional_intelligence']['signals']))

    def test_beaten_fav_signal_uses_recorded_input_and_is_neutral_without_it(self):
        race = self.card()[0]
        rows = race['models']['V6']['ranked_runners']
        target = str(rows[-1]['number'])
        plain = pi.adjust(race, rows, self.config)
        race['pi_runner_inputs'] = {target: dict(beaten_fav_step_up=1.0)}
        boosted = pi.adjust(race, rows, self.config)
        self.assertGreater(boosted[target]['pi_probability'], plain[target]['pi_probability'])
        self.assertIn('beaten_fav_step_up', [s['signal'] for s in boosted[target]['signals']])

    def test_combined_ticket_and_projection_carry_baseline(self):
        races = self.card('CL1', 1400)
        view = combined(self.fx.forecast(races), self.now, private_daily_ruffies=True)
        self.assertIn('daily_best_bets_baseline', view)
        self.assertIn('daily_ruffies_baseline', view)
        self.assertEqual(strip(view['daily_best_bets']), strip(view['daily_best_bets_baseline']))
        projection = ops.projection(self.fx.forecast(races), dict(version='V6', view='provisional',
                                                                private_daily_ruffies=True), self.now)
        self.assertIn('daily_ruffies_baseline', projection)


if __name__ == '__main__':
    unittest.main()


class V7WeightedSweetSpot(unittest.TestCase):
    def test_top_rated_v7_honours_overlay_even_for_standard_leader(self):
        from operations.daily_best_bets import candidate_pool
        fixture=exclusion.DailyRaceExclusion();fixture.setUp()
        race=fixture.race(1,.45,.095)
        for version in ('V6','V7'):
            race['models'][version]['best_bets']=[{'number':'1'}]
        forecast=fixture.forecast([race]); original=deepcopy(forecast)
        config=pi.load_config()
        override={str(n):{'pi_probability':p,'signals':[]} for n,p in [('1',.2),('2',.5),('3',.2),('4',.1)]}
        with patch.object(pi,'active_config',return_value=config),patch.object(pi,'adjust',return_value=override):
            old=list(candidate_pool(forecast,'V6',fixture.now,top_rated=True).values())[0]
            new=list(candidate_pool(forecast,'V7',fixture.now,top_rated=True).values())[0]
        self.assertEqual(old['primary_number'],'1')
        self.assertEqual(new['primary_number'],'2')
        self.assertEqual(new['provisional_intelligence']['baseline_primary_number'],'1')
        self.assertEqual(forecast,original)
