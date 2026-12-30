"""TAS stewards flags-only parser (synthetic text; no real report content)."""
from datetime import date
import sys
import types
import unittest
from unittest.mock import patch

from research import tas_stewards as tas

SAMPLE = """RACE 1 SAMPLE MAIDEN 1200 METRES
1 5 ALPHA STAR 3 J Rider Raced wide without cover throughout.
2 2 BETA BOY 1 K Jockey Raced wide.
3 7 GAMMA RAY 4 L Pilot Did not race wide without cover
in the early stages.
Race 2 SAMPLE HANDICAP 1400 METRES
1 1 DELTA DAWN 2 M Rider Slow to begin.
4 3 ECHO'S WAY 6 N Rider Wide without cover from the 800 metres.
"""


class TasTests(unittest.TestCase):
    def test_rows_and_continuations(self):
        rows = tas.runners(SAMPLE)
        self.assertEqual([r['horse'] for r in rows], ['ALPHA STAR', 'BETA BOY', 'GAMMA RAY', 'DELTA DAWN', "ECHO'S WAY"])
        self.assertIn('early stages', rows[2]['comment'])

    def test_only_exact_s3_definition_flags(self):
        names = tas.flagged(SAMPLE)
        self.assertEqual(names, ['alpha star', "echo's way"])   # 'raced wide' alone and negated mentions don't count

    def test_season_page(self):
        self.assertTrue(tas.season_pages(date(2026, 12, 30))[0].endswith('2026-2027'))
        self.assertTrue(tas.season_pages(date(2027, 3, 1))[0].endswith('2026-2027'))
        self.assertTrue(tas.season_pages(date(2027, 8, 2))[0].endswith('2027-2028'))

    def test_collect_keeps_flags_only_and_live_dates(self):
        listing = ('<a href="/hubfs/2026-10-20%20-%20Club%20-%20Stewards%20Report.pdf">old</a>'
                   '<a href="/hubfs/2026-12-20%20-%20Club%20-%20Stewards%20Report.pdf">new</a>').encode()

        class Http:
            def get(self, url):
                return listing if url.endswith('2026-2027') else b'%PDF'
        fake = types.SimpleNamespace(PdfReader=lambda _: types.SimpleNamespace(
            pages=[types.SimpleNamespace(extract_text=lambda: SAMPLE)]))
        state, flags = {}, {}
        with patch.dict(sys.modules, {'pypdf': fake}):
            out = tas.collect(Http(), state, flags, date(2026, 12, 30))
        self.assertEqual(out, dict(pending=1, processed=1))            # 20 Oct is before the live window
        self.assertEqual(flags, {'alpha star': ['2026-12-20'], "echo's way": ['2026-12-20']})
        entry = next(iter(state.values()))
        self.assertEqual((entry['status'], entry['runners'], entry['flagged']), ('stored_flags', 5, 2))
        self.assertNotIn('comment', str(state))                        # no report text retained


if __name__ == '__main__':
    unittest.main()
