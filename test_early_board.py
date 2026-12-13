"""Two-stage coverage (owner P0, 9 Dec): early form board, roughie reporting rules, recovery state."""
import unittest

from operations import early_board as eb


def race(meeting, n, runners, best=(), early=True):
    total = sum(1 / o for _, o, _ in runners)
    ranked = [dict(number=str(num), horse=f'H{num}', odds=o, probability=p, market_probability=(1 / o) / total)
              for num, o, p in runners]
    return dict(country='AU', meeting=meeting, race=str(n), scheduled_start='2026-12-09T05:00:00Z',
                price_observed_at='2026-12-08T23:41:00Z', early_indicative=early,
                models=dict(V6=dict(status='SCORED', ranked_runners=ranked, best_bets=[dict(number=b) for b in best],
                                    progression_bet_type='WIN', ordered_selections=ranked[:1])))


FIELD = [(1, 2.0, .45), (2, 4.0, .22), (3, 8.0, .12), (4, 15.0, .09), (5, 30.0, .04)]   # #4: advantage>0, EV>0


def field(i):
    """FIELD with distinct ratings per race (owner 12 Dec rule takes whole tied groups, so identical races all tie)."""
    return [(1, 2.0, .45 - .01 * i), (2, 4.0, .22), (3, 8.0, .12), (4, 15.0, .09 + .001 * i), (5, 30.0, .04)]


class Roughies(unittest.TestCase):
    def doc(self, races):
        return eb.document(dict(date='2026-12-09', races=races))

    def test_best_bet_races_never_hold_roughies_and_target_three(self):
        races = [race(f'M{i}', 1, field(i)) for i in range(6)]
        d = self.doc(races)
        self.assertEqual(len(d['best_bets']), 3)
        bet_races = {(b['meeting'], b['race']) for b in d['best_bets']}
        self.assertEqual(len(d['roughies']), 3)
        self.assertFalse(bet_races & {(r['meeting'], r['race']) for r in d['roughies']})
        self.assertTrue(all(r['odds'] >= 10 for r in d['roughies']))

    def test_one_per_race_and_standard_vs_relaxed_labels(self):
        d = self.doc([race(f'M{i}', 1, field(i)) for i in range(4)])
        self.assertEqual(len({(r['meeting'], r['race']) for r in d['roughies']}), len(d['roughies']))
        self.assertEqual({r['qualification'] for r in d['roughies']}, {'STANDARD'})
        neg = [(1, 2.0, .40), (2, 3.0, .40), (3, 15.0, .02), (4, 40.0, .01)]          # all $10+ have negative EV
        d = self.doc([race(f'M{i}', 1, field(i)) for i in range(3)] + [race('N', 1, neg)])
        self.assertEqual([r['qualification'] for r in d['roughies']], ['RELAXED'])
        self.assertLess(d['roughies'][0]['expected_value'], 0)                       # never shown as positive
        self.assertIn('relaxed, negative EV', eb.text(d))

    def test_tied_groups_then_stop(self):
        d = self.doc([race(f'M{i}', 1, field(i)) for i in range(8)])
        self.assertEqual(len(d['roughies']), 3)                  # owner 12 Dec: 5 standard candidates, top 3 groups
        d = self.doc([race(f'M{i}', 1, FIELD) for i in range(5)])
        self.assertEqual(len(d['best_bets']), 5)                 # five equally rated first: all five, then stop

    def test_shortfall_reason_when_too_few_races(self):
        d = self.doc([race(f'M{i}', 1, FIELD) for i in range(3)])                    # all three are best bets
        self.assertEqual(d['roughies'], [])
        self.assertIn('outside the best-bet races', d['roughie_shortfall_reason'])

    def test_scores_and_probabilities_unchanged(self):
        r = race('M', 1, FIELD)
        before = [dict(x) for x in r['models']['V6']['ranked_runners']]
        eb.document(dict(date='d', races=[r]))
        self.assertEqual(before, r['models']['V6']['ranked_runners'])

    def test_expiry_during_inference_excludes_raw_and_retained_assessments(self):
        expiry = 'race_closed_or_snapshot_expired_during_inference'
        for status in ({'expired_at_completion': True}, {'no_bet_reasons': [expiry]}):
            with self.subTest(status=status):
                ineligible = race('Expired', 1, FIELD)
                ineligible['models']['V6'].update(status)
                eligible = race('Indicative', 1, FIELD)
                bets, roughies = eb.candidates(dict(races=[ineligible, eligible]))
                self.assertEqual({row['meeting'] for row in bets + roughies}, {'Indicative'})

    def test_text_never_calls_prices_current(self):
        t = eb.text(self.doc([race('M', 1, FIELD)]))
        self.assertIn('NOT current', t)
        self.assertIn('PARTIAL COVERAGE', t)


class Coverage(unittest.TestCase):
    def test_early_scored_race_stays_recoverable(self):
        from operations.coverage import observe
        from operations.recovery_planner import RECOVERABLE
        seen = observe(dict(races=[race('Taree', 1, FIELD)]))
        self.assertEqual(seen['taree|1']['status'] if 'taree|1' in seen else list(seen.values())[0]['status'], 'early_assessed')
        self.assertIn('early_assessed', RECOVERABLE)


class Adapter(unittest.TestCase):
    def test_expired_clock_kept_only_in_early_mode(self):
        from collections import Counter
        from datetime import datetime, timedelta, timezone
        from puntersedge_adapter import board_quote_clocks, ProviderError
        now = datetime(2026, 12, 9, 1, 0, tzinfo=timezone.utc)
        old = (now - timedelta(minutes=30)).isoformat()
        card = dict(runners=[dict(is_scratched=False, odds=[dict(captured_at=old)])])
        source = dict(runners=[dict(bookmakers=[dict(key='tab', refresh_tier='card')])])
        with self.assertRaises(ProviderError):
            board_quote_clocks(source, dict(card), now, now - timedelta(minutes=5), Counter())
        c = dict(card)
        board_quote_clocks(source, c, now, now - timedelta(minutes=5), Counter(), allow_expired=True)
        self.assertTrue(c['early_indicative'])


class PrivateForecastKeepsEarlyFlag(unittest.TestCase):
    def test_early_indicative_survives_private_projection(self):
        # 9 Dec: the projection dropped the flag, so publish() found no early races and wrote nothing.
        from operations.private_delivery import derived_forecast as private_forecast
        fc = dict(schema='x', date='2026-12-09', races=[dict(meeting='Wyong', race='4', early_indicative=True, models={})])
        self.assertTrue(private_forecast(fc)['races'][0]['early_indicative'])


class RestrictedLabels(unittest.TestCase):
    def test_maiden_and_2yo_tags(self):
        from operations.meeting_names import restricted_tag
        self.assertEqual(restricted_tag('Maiden'), 'MAIDEN')
        self.assertEqual(restricted_tag('MDN-SW'), 'MAIDEN')
        self.assertEqual(restricted_tag('2YO Handicap'), '2YO')
        self.assertEqual(restricted_tag('Two Year Old Plate'), '2YO')
        self.assertEqual(restricted_tag('BenchMark 68'), '')
        self.assertEqual(restricted_tag(None), '')

    def test_small_field_tag(self):
        from operations.meeting_names import race_tags
        self.assertEqual(race_tags('Maiden', 6), ['MAIDEN', 'SMALL FIELD (6)'])
        self.assertEqual(race_tags('BenchMark 68', 7), ['SMALL FIELD (7)'])
        self.assertEqual(race_tags('BenchMark 68', 8), [])
        self.assertEqual(race_tags(None, None), [])


if __name__ == '__main__':
    unittest.main()


class EngineIntegration(unittest.TestCase):
    """Early race is scored (genuine V6/V7 rows) yet never enters the official fresh day board."""
    def test_early_race_scored_but_not_official(self):
        import test_monty_operations as original
        import monty_operations as ops
        from datetime import timedelta
        from operations.daily_best_bets import candidate_pool
        t = original.RunTests('setUp')
        original.RunTests.setUp(t)
        race = t.payload['data'][0]['races'][0]
        old = (t.now - timedelta(minutes=40)).isoformat()
        race['early_indicative'] = True
        race['price_observed_at'] = old
        f = ops.execute(t.day, t.root / 'early', t.v7, run_id='early', payload=t.payload, captured=t.now,
                        request=ops.command('RM6', t.day), fixture=True, scorer=t.scorer)
        r = f['races'][0]
        self.assertTrue(r.get('early_indicative'))
        self.assertEqual(r['models']['V6']['status'], 'SCORED')
        self.assertIn('EARLY_BOARD_ONLY_PRICES_OLDER_THAN_5_MINUTES', r['models']['V6']['no_bet_reasons'])
        self.assertEqual(candidate_pool(f, 'V6', t.now), {})          # official board: 5-minute rule unchanged
        self.assertTrue(eb.document(f)['best_bets'])                    # early board: assessed


    def test_price_aged_before_inference_falls_to_early_board(self):
        """11 Dec: fresh at capture, older than 5 minutes at inference -> EARLY board, never official, never dropped."""
        import test_monty_operations as original
        import monty_operations as ops
        from datetime import timedelta
        from operations.daily_best_bets import candidate_pool
        t = original.RunTests('setUp')
        original.RunTests.setUp(t)
        race = t.payload['data'][0]['races'][0]
        race['price_observed_at'] = (t.now - timedelta(minutes=6)).isoformat()   # no early flag from the adapter
        f = ops.execute(t.day, t.root / 'aged', t.v7, run_id='aged', payload=t.payload, captured=t.now,
                        request=ops.command('RM6', t.day), fixture=True, scorer=t.scorer)
        r = f['races'][0]
        self.assertTrue(r.get('early_indicative') and r.get('aged_before_inference'))
        self.assertEqual(r['models']['V6']['status'], 'SCORED')
        self.assertEqual(candidate_pool(f, 'V6', t.now), {})
        self.assertTrue(eb.document(f)['best_bets'])
