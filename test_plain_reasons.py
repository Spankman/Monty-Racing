import unittest
from operations.issue_delivery import plain_reasons


class PlainReasons(unittest.TestCase):
    def test_counts_and_plain_words(self):
        forecast = dict(blockers=['snapshot_validation: IncompleteFields'], provider_acquisition_diagnostics=dict(
            omissions=[dict(reason='TAB poll observation expired')] * 30 + [dict(reason='Declared runner absent from TAB field')] * 6))
        self.assertEqual(plain_reasons(forecast), "Why: 30 races: PuntersEdge prices were out of date (older than 5 minutes); "
                                                  "6 races: runner list didn't match the official acceptances.")

    def test_fallback_and_none(self):
        self.assertIn('no race had a complete', plain_reasons(dict(blockers=['snapshot_validation: IncompleteFields'])))
        self.assertIsNone(plain_reasons(dict(blockers=['other'])))


if __name__ == '__main__':
    unittest.main()
