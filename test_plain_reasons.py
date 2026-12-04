import unittest
from operations.issue_delivery import plain_reasons


class PlainReasons(unittest.TestCase):
    def test_counts_and_plain_words(self):
        forecast = dict(blockers=['snapshot_validation: IncompleteFields'], provider_acquisition_diagnostics=dict(
            omissions=[dict(reason='TAB poll observation expired')] * 30 + [dict(reason='Declared runner absent from TAB field')] * 6))
        self.assertEqual(plain_reasons(forecast), "Why: 30 races: PuntersEdge prices were out of date (older than 5 minutes); "
                                                  "6 races: runner list didn't match the official acceptances.")

    def test_stale_advice_names_next_race(self):
        forecast = dict(blockers=['x'], provider_acquisition_diagnostics=dict(
            omissions=[dict(race_id='a', reason='TAB poll observation expired')],
            discovered_races=[dict(race_id='a', scheduled_start='2026-12-03T02:15:00Z')]))
        self.assertIn('next affected race 12:15 Brisbane', plain_reasons(forecast))

    def test_blocked_capture_reused_only_within_five_minutes(self):
        from datetime import datetime, timezone
        from operations.transport import blocked_reusable, reusable
        now = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
        index = dict(request_status='COMPLETED', status='DATA_BLOCKED', source_mode='LIVE', provider='PuntersEdge',
                     forecast_path='f', captured_at='2026-12-02T23:56:00+00:00', models={})
        self.assertTrue(blocked_reusable(index, dict(version='V6'), now))
        self.assertFalse(reusable(index, dict(version='V6'), now))
        self.assertFalse(blocked_reusable(dict(index, captured_at='2026-12-02T23:54:00+00:00'), dict(version='V6'), now))
        self.assertFalse(blocked_reusable(dict(index, status='COMPLETED_ASSESSMENTS'), dict(version='V6'), now))

    def test_explicit_retry_gets_one_fresh_capture(self):
        from operations.transport import fresh_retry_allowed
        blocked = dict(request_id=457, captured_at='2026-12-04T08:11:05+00:00', request=dict(command='RM6 CRANBOURNE 3'))
        together = dict(version='V6', requested_at='2026-12-04T08:10:30Z')     # sent before the block: share it
        retry = dict(version='V6', requested_at='2026-12-04T08:11:44Z')        # #458: asked again after the block
        self.assertFalse(fresh_retry_allowed(blocked, together))
        self.assertTrue(fresh_retry_allowed(blocked, retry))
        retried = dict(blocked, request=dict(blocked['request'], fresh_retry_of=456))
        self.assertFalse(fresh_retry_allowed(retried, retry))                  # a blocked retry is not retried again
        self.assertFalse(fresh_retry_allowed(blocked, dict(version='V6')))     # unknown request time: share

    def test_fallback_and_none(self):
        self.assertIn('no race had a complete', plain_reasons(dict(blockers=['snapshot_validation: IncompleteFields'])))
        self.assertIsNone(plain_reasons(dict(blockers=['other'])))


if __name__ == '__main__':
    unittest.main()
