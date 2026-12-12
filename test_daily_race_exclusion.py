"""Offline owner-rule regressions; synthetic races, no provider acquisition."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import monty_operations as ops
from operations.daily_best_bets import race_key, select
from operations.ruffies import daily_shortlist
from operations.private_delivery import bundle
from operations.tickets import combined
import test_ruffies as fixtures


class DailyRaceExclusion(unittest.TestCase):
    def setUp(self):
        fixture = fixtures.Ruffies()
        fixture.setUp()
        self.now, self.base, self.model = fixture.now, fixture.race, fixture.model

    def race(self, number, leader=.45, rough=.095, meeting='Test Track'):
        race = dict(deepcopy(self.base), country='AU', meeting=meeting,
                    race=str(number), price_observed_at=self.now.isoformat())
        rows = deepcopy(self.model['ranked_runners'])
        probs = {'1': leader, '2': .15, '3': 1-leader-.15-rough, '4': rough}
        for row in rows:
            row['probability'] = probs[row['number']]
        race['models'] = {}
        for version in ('V6', 'V7'):
            model = deepcopy(self.model)
            model.update(ops.selection(rows, version), model_version=version)
            race['models'][version] = model
        return race

    def forecast(self, races):
        return dict(schema='fixture', date='2026-11-26', run_id='exclusion-fixture',
                    provider='PuntersEdge', source_mode='LIVE', status='COMPLETED_ASSESSMENTS',
                    models={}, blockers=[], captured_at=self.now.isoformat(), races=races)

    def card(self):
        return [self.race(i, leader, rough) for i, (leader, rough) in enumerate([
            (.60,.20), (.58,.19), (.56,.18), (.45,.095), (.44,.09), (.43,.085), (.42,.08)], 1)]

    def test_exclusion_precedes_audit_and_replaces_with_next_eligible_races(self):
        import operations.ruffies as ruffies
        for version in ('V6', 'V7'):
            races = self.card()
            choices = select(self.forecast(races), version, self.now)
            self.assertEqual({key[2] for key in choices}, {'1','2','3'})
            original = deepcopy(races)
            with patch.object(ruffies, 'audit', wraps=ruffies.audit) as audit:
                rows = daily_shortlist(races, version, self.now, excluded_races=choices)
            self.assertEqual([r['race'] for r in rows], ['4','5','6'])
            self.assertEqual({call.args[0]['race'] for call in audit.call_args_list}, {'4','5','6','7'})
            self.assertTrue(all(r['qualification']=='RELAXED' and r['odds']>=10 for r in rows))
            self.assertTrue(all(r['ruffy_score']==r['predictive_advantage'] for r in rows))
            self.assertEqual(races, original)

    def test_insufficient_pool_never_reintroduces_best_bet_race(self):
        races = self.card()[:5]
        choices = select(self.forecast(races), 'V6', self.now)
        rows = daily_shortlist(races, 'V6', self.now, excluded_races=choices)
        self.assertEqual({r['race'] for r in rows}, {'4','5'})
        self.assertEqual(daily_shortlist(races[:3], 'V6', self.now, excluded_races=choices), [])

    def test_additional_standard_qualifiers_and_one_per_race(self):
        races = self.card()[:3] + [self.race(i, .40, p) for i,p in enumerate((.14,.13,.12,.11,.09),4)]
        # A second $10+ candidate in one race must not add a second daily ruffy.
        for model in races[3]['models'].values():
            next(r for r in model['ranked_runners'] if r['number']=='3')['odds'] = 12
        for version in ('V6','V7'):
            choices = select(self.forecast(races), version, self.now)
            rows = daily_shortlist(races, version, self.now, excluded_races=choices)
            self.assertEqual({r['race'] for r in rows}, {'4','5','6'})   # owner 12 Dec: top tied groups to >= 3, then stop
            self.assertEqual(len({race_key(r) for r in rows}),len(rows))
            self.assertTrue(all(r['qualification']=='STANDARD' for r in rows))

    def test_identical_race_numbers_at_different_meetings_remain_distinct(self):
        races = [self.race(1,meeting='Alpha'),self.race(1,meeting='Beta')]
        rows = daily_shortlist(races, 'V6', self.now, excluded_races={('AU','alpha','1')})
        self.assertEqual([r['meeting'] for r in rows], ['Beta'])

    def test_all_daily_views_combined_receipt_and_tracking_agree(self):
        forecast = self.forecast(self.card());original = deepcopy(forecast)
        for version, mode in [('V6','official'),('V6','provisional'),('V7','shadow'),('V7','provisional')]:
            view = ops.projection(forecast,dict(version=version,view=mode,private_daily_ruffies=True),self.now)
            self.assertEqual({r['race'] for r in view['daily_ruffies']},{'4','5','6'})
            self.assertFalse({race_key(r) for r in view['daily_best_bets']} & {race_key(r) for r in view['daily_ruffies']})
        view = combined(forecast,self.now,private_daily_ruffies=True)
        self.assertEqual([r['race'] for r in view['daily_ruffies']],['4','5','6'])
        files,index = bundle(forecast,self.now);receipt=json.loads(files[index['receipt_path']])
        self.assertEqual(receipt['daily_selection_rule'],'best_bet_race_precedence.v1')
        for version in ('V6','V7'):
            self.assertEqual([r['race'] for r in receipt['daily_roughie_tracking'][version]],['4','5','6'])
        from operations.audit.daily_roughie_roi import report
        report(receipt,[])
        forged = deepcopy(receipt)
        overlapping = daily_shortlist(forecast['races'],'V6',self.now,excluded_races=())[0]
        forged['daily_roughie_tracking']['V6'].append(overlapping)
        with self.assertRaisesRegex(ValueError,'exclusion'):
            report(forged,[])
        self.assertEqual(forecast,original)

    def test_provisional_exotic_keeps_its_longshot_leg_but_not_daily_ruffy(self):
        race=self.race(1,.4,.1)
        for model in race['models'].values():
            by={r['number']:r for r in model['ranked_runners']}
            for n,p,o in [('1',.4,3),('2',.3,3),('3',.2,12),('4',.1,3)]:
                by[n].update(probability=p,odds=o)
        f=self.forecast([race]);original=deepcopy(f)
        view=ops.projection(f,dict(version='V6',view='provisional',private_daily_ruffies=True),self.now)
        self.assertEqual(view['daily_best_bets'][0]['qualification'],'RELAXED')
        self.assertIn('TRIFECTA',view['daily_best_bets'][0]['assessment_type'])
        self.assertTrue(any(r['number']=='3' and r['odds']==12 for r in view['daily_best_bets'][0]['selections']))
        self.assertEqual(view['daily_ruffies'],[])
        # Explicit scoped requests retain exactly their original projection.
        for version,mode in [('V6','official'),('V6','provisional'),('V7','shadow'),('V7','provisional')]:
            req=dict(version=version,view=mode,meeting='Test Track',race='1')
            self.assertEqual(ops.projection(f,dict(req,private_daily_ruffies=True),self.now),ops.projection(f,req,self.now))
        scoped=deepcopy(f)
        scoped['races'][0]['single_race_assessment']=True
        files,index=bundle(scoped,self.now)
        self.assertNotIn('daily_selection_rule',json.loads(files[index['receipt_path']]))
        self.assertEqual(f,original)
