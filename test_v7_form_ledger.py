from datetime import datetime
import math
from unittest import TestCase
from unittest.mock import patch

from operations import v7_form_ledger as live


class ActiveV7FormTest(TestCase):
    start = '2026-12-28T04:20:00Z'
    observed = '2026-12-28T03:59:00Z'
    now = datetime.fromisoformat('2026-12-28T04:01:00Z')

    def setUp(self):
        self.rows = [dict(number=str(i), probability=p,
                          score_trace={'v7_form_native': {'prep': (0., True), 'distance': (0., True)}})
                     for i, p in enumerate((.35, .35, .30), 1)]

    def evidence(self, **tags):
        return dict(tags=tags, start=self.start, observed_at=self.observed,
                    source='pe-form-cache/2026-12-28/id.json')

    def test_signed_coefficients_and_neutral_unknown(self):
        inputs = {'1': self.evidence(prep=2, distance='down'), '2': self.evidence(prep=3, distance='up')}
        rows, receipt = live.adjust(self.rows, inputs, self.start, self.now)
        p = [r['probability'] for r in rows]
        self.assertGreater(p[0], .35)
        self.assertLess(p[1], .35)
        self.assertAlmostEqual(sum(p), 1.)
        self.assertNotIn('3', receipt['inputs'])
        self.assertAlmostEqual(p[0] / p[2], .35 / .30 * math.exp(live.PREP[2] + live.DISTANCE['down']))
        with patch.dict('os.environ', {'MONTY_V7_FORM_LEDGER': 'off'}):
            restored, receipt = live.adjust(self.rows, inputs, self.start, self.now)
        self.assertIs(restored, self.rows)
        self.assertIsNone(receipt)

    def test_replace_native_terms_and_bound_after_renormalisation(self):
        self.rows[0]['score_trace']['v7_form_native']['prep'] = (-4., True)
        self.rows[1]['score_trace']['v7_form_native']['prep'] = (4., True)
        inputs = {'1': self.evidence(prep=1), '2': self.evidence(prep=2)}
        rows, _ = live.adjust(self.rows, inputs, self.start, self.now)
        out = [r['probability'] for r in rows]
        self.assertGreater(out[0], .35)
        self.assertLess(out[1], .35)
        self.assertAlmostEqual(sum(out), 1.)
        self.assertTrue(all(.85 - 1e-12 <= q / p <= 1.15 + 1e-12 for q, p in zip(out, (.35, .35, .30))))
        identical, _ = live.adjust(self.rows, {}, self.start, self.now)
        self.assertIs(identical, self.rows)

    def test_cache_guard_ignores_future_same_day_and_ambiguous_starts(self):
        form = dict(meeting_date='2026-12-28', race_id='id', start_time=self.start, form_as_at=self.start,
                    distance_m=1400)
        horse = dict(scratched=False, last_start_date='2026-12-20', runs=[
            dict(status='ran', date='2026-12-20', distance_m=1200),
            dict(status='ran', date='2026-09-01', distance_m=1200)])
        value = live.cache_input('2026-12-28', 'id', form, horse, self.now)
        self.assertEqual(value['tags'], {'prep': 2, 'distance': 'up'})
        for forbidden in ('2026-12-28', '2026-12-29', '2026-12-20'):
            runner = dict(horse, runs=horse['runs'] + [dict(status='ran', date=forbidden)])
            self.assertIsNone(live.cache_input('2026-12-28', 'id', form, runner, self.now))
        self.assertIsNone(live.cache_input('2026-12-28', 'other', form, horse, self.now))
        bad = dict(self.evidence(prep=2), observed_at='2026-12-28T04:03:00Z')
        self.assertIs(live.adjust(self.rows, {'1': bad}, self.start, self.now)[0], self.rows)

    def test_missing_native_family_is_neutral(self):
        self.rows[0]['score_trace'] = {}
        self.assertIs(live.adjust(self.rows, {'1': self.evidence(prep=2)}, self.start, self.now)[0], self.rows)

    def test_ancillary_selection_uses_v7_only_on_adjusted_fields(self):
        model = dict(status='SCORED', v7_form_ledger=dict(revision=live.REVISION, status='APPLIED'))
        self.assertEqual(live.assessment_model({'models': {'V7': model}}), 'V6')   # owner 28 Dec: place/exotics stay V6
        self.assertEqual(live._assessment_model_v7({'models': {'V7': model}}), 'V7')
        with patch.dict('os.environ', {'MONTY_V7_FORM_LEDGER': 'off'}):
            self.assertEqual(live.assessment_model({'models': {'V7': model}}), 'V6')

    def test_normal_selection_uses_adjusted_rank_and_v6_is_unchanged(self):
        from monty_operations import selection
        rows = [dict(r, odds=float(i + 3), horse=f'Fixture {i}') for i, r in enumerate(self.rows, 1)]
        self.assertEqual(selection(rows, 'V7')['best_chance']['number'], '1')
        adjusted, compare = live.adjust(rows, {'2': self.evidence(prep=2)}, self.start, self.now)
        self.assertEqual(selection(adjusted, 'V7')['best_chance']['number'], '2')
        self.assertEqual(selection(rows, 'V6')['best_chance']['number'], '1')
        self.assertEqual(compare['without']['2'], .35)

    def test_exotic_fields_and_best_place_take_adjusted_v7_only_when_enabled(self):
        from operations.best_exotics import latest_fields
        from operations.best_place import picks
        models = {}
        runners_v6 = [dict(number=i, horse=f'Runner {i}', odds=15.0 if i == 1 else 5.0,
                           probability=.30 if i == 1 else .10) for i in range(1, 9)]
        runners_v7 = [dict(r, odds=15.0 if r['number'] in (1, 2) else 5.0,
                           probability=.30 if r['number'] == 2 else .10) for r in runners_v6]
        models['V6'] = dict(ranked_runners=runners_v6)
        models['V7'] = dict(status='SCORED', ranked_runners=runners_v7,
                            v7_form_ledger=dict(revision=live.REVISION, status='APPLIED'))
        race = dict(meeting='Fixture', country='AU', race='1', scheduled_start=self.start, models=models)
        old = dict(race, runners=runners_v6)
        new = dict(race, runners=runners_v7, model_version='V7')
        run = dict(captured_at=self.observed, pool=dict(black_book_fields=[old], v7_form_exotic_fields=[new]))
        # Owner 28 Dec (option 2): exotics and BEST PLACE stay on V6 even when V7 is adjusted.
        self.assertEqual(next(iter(latest_fields([run], self.now).values()))['runners'][0]['number'], 1)
        chosen = picks(dict(races=[race]), self.now)
        self.assertEqual(chosen[0]['number'], 1)
        self.assertNotIn('model_version', chosen[0])
        with patch.dict('os.environ', {'MONTY_V7_FORM_LEDGER': 'off'}):
            self.assertEqual(next(iter(latest_fields([run], self.now).values()))['runners'][0]['number'], 1)
            self.assertEqual(picks(dict(races=[race]), self.now)[0]['number'], 1)

    def test_at_baseline_uses_previous_exclusions(self):
        from operations.slip_runs import add_run, picks
        old = dict(meeting='A', country='AU', race='1', number=1, scheduled_start=self.start, probability=.1)
        adjusted = dict(old, number=2, probability=.11)
        baseline = dict(sweet=[old], roughies=[])
        ledger = add_run(None, dict(path='synthetic', sweet=[adjusted], roughies=[], at_baseline=baseline),
                         999, self.now)
        self.assertEqual(picks(ledger)[0][0]['number'], 2)
        original = dict(runs=[dict(run, **run.get('at_baseline', {})) for run in ledger['runs']])
        self.assertEqual(picks(original)[0][0]['number'], 1)

    def test_native_replacement_excludes_nonoverlapping_terms(self):
        import numpy as np
        names = [*live.NATIVE['prep'], *live.NATIVE['distance'], 'benchmark_class']
        terms = names + [n + '_missing' for n in names]
        values = np.ones((2, len(terms)))
        values[:, names.index('benchmark_class')] = 90
        observed = np.ones((2, len(names)), dtype=bool)
        out = live.native_terms(values, terms, observed, names)
        self.assertEqual(out['prep'], [(6., True), (6., True)])
        self.assertEqual(out['distance'], [(6., True), (6., True)])
