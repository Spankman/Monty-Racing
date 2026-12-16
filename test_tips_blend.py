import unittest

from operations import tips_blend as tb


def runner(n, p, odds=5.0):
    return dict(number=str(n), probability=p, odds=odds, bookmaker='TAB')


def forecast(meeting='Orange', start='2026-12-15T04:00:00Z', captured='2026-12-14T22:10:00+00:00'):
    v6 = [runner(1, 0.40), runner(2, 0.36), runner(3, 0.24)]
    models = dict(V6=dict(ranked_runners=v6, best_bets=[dict(number='1', probability=0.40)]),
                  V7=dict(ranked_runners=[runner(1, 0.5), runner(2, 0.5)]))
    return dict(date='2026-12-15', captured_at=captured,
                races=[dict(meeting=meeting, race=1, scheduled_start=start, models=models)])


def tip(number, source, meeting='Orange', published='2026-12-14T07:00:00+00:00'):
    return dict(date='2026-12-15', meeting=meeting, race=1, number=number, horse='x', source=source,
                published_at=published, captured_at=published)


class TipsBlend(unittest.TestCase):
    def test_two_tips_lift_runner_two_over_runner_one_and_v7_untouched_when_off(self):
        out, summary = tb.apply(forecast(), [tip(2, 'a'), tip(2, 'b')], weight=0.10, v7_weight=0.0)
        ranked = {r['number']: r for r in out['races'][0]['models']['V6']['ranked_runners']}
        self.assertAlmostEqual(ranked['2']['probability'], 0.9 * 0.36 + 0.1)
        self.assertAlmostEqual(ranked['1']['probability'], 0.9 * 0.40)
        self.assertAlmostEqual(sum(r['probability'] for r in ranked.values()), 1.0)
        self.assertEqual(ranked['1']['probability_v6_pure'], 0.40)
        self.assertAlmostEqual(out['races'][0]['models']['V6']['best_bets'][0]['probability'], 0.36)
        self.assertEqual(out['races'][0]['models']['V7']['ranked_runners'][0]['probability'], 0.5)
        self.assertEqual(summary['races_blended'], 1)

    def test_v7_gets_the_same_blend_when_on(self):
        out, summary = tb.apply(forecast(), [tip(2, 'a'), tip(2, 'b')], weight=0.10, v7_weight=0.10)
        v7 = {r['number']: r['probability'] for r in out['races'][0]['models']['V7']['ranked_runners']}
        self.assertAlmostEqual(v7['2'], 0.9 * 0.5 + 0.1)
        self.assertAlmostEqual(v7['1'], 0.9 * 0.5)
        self.assertEqual((summary['races_blended'], summary['v7_weight']), (1, 0.10))

    def test_tips_after_the_capture_or_switched_off_change_nothing(self):
        late = [tip(2, 'a', published='2026-12-14T23:00:00+00:00')]
        out, _ = tb.apply(forecast(), late, weight=0.10)
        self.assertEqual(out['races'][0]['models']['V6']['ranked_runners'][1]['probability'], 0.36)
        out, summary = tb.apply(forecast(), [tip(2, 'a')], weight=0.0)
        self.assertEqual(summary['status'], 'OFF')

    def test_sponsored_meeting_name_matches_plain_tip(self):
        out, summary = tb.apply(forecast(meeting='Ladbrokes Park Hillside'), [tip(2, 'a', meeting='Sandown')], weight=0.10)
        self.assertEqual(summary['races_blended'], 1)

    def test_tip_loading_failure_falls_back_to_pure_v6(self):
        tb._cache.clear()
        f = forecast()
        out, summary = tb.apply(f, None, weight=0.10)           # no private token in tests: load fails
        self.assertEqual(summary['status'], 'UNAVAILABLE')
        self.assertIs(out, f)


if __name__ == '__main__':
    unittest.main()


class SlipLabel(unittest.TestCase):
    def test_win_strategy_slip_no_longer_shows_tips_label(self):      # owner 16 Dec 10:28
        from datetime import datetime, timezone
        from operations.ticket_png import render_text
        view = dict(date='2026-12-15', version='V6', races=[], daily_ruffies=[], sweet_spot=[], win_strategy=True,
                    status_text='Official V6 + tips 10% · latest capture 08:10:00 AEST', tips_label='V6 + tips 10%')
        text = render_text(view, datetime(2026, 12, 14, 22, 15, tzinfo=timezone.utc), historical=True)
        self.assertNotIn('tips 10%', text)
