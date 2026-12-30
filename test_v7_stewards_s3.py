"""Owner 30 Dec: experimental stewards S3 nudge + live index (synthetic only)."""
from datetime import datetime, timedelta, timezone, date
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from operations import v7_stewards_s3 as s3
from research import stewards_live_index as idx

START = '2026-12-30T04:00:00Z'
NOW = datetime(2026, 12, 30, 1, tzinfo=timezone.utc)


def race(days_list):
    rows = [dict(number=str(i), probability=.25) for i in range(1, 5)]
    runners = [dict(number=str(i), name=f'Horse {i}', days_since_run_log=math.log1p(d)) for i, d in enumerate(days_list, 1)]
    return rows, runners


class S3Tests(unittest.TestCase):
    def test_flagged_runner_lifted_and_mass_kept(self):
        rows, runners = race([14, 14, 3, 21])
        flagged = {'horse 1': ['2026-12-16'], 'horse 3': ['2026-12-27'], 'horse 4': ['2026-11-01']}
        out, cmp_ = s3.adjust(rows, runners, START, now=NOW, flags_index=flagged)
        p = {r['number']: r['probability'] for r in out}
        self.assertTrue(math.isclose(sum(p.values()), 1, abs_tol=1e-9))
        self.assertGreater(p['1'], .25)                 # last start 16 Dec (14 days) flagged → lifted
        self.assertLess(p['3'], .25)                    # 3-day gap: under 7 days, neutral (others renormalised)
        self.assertEqual(set(cmp_['flagged']), {'1'})   # horse 4's flag is not its last start
        self.assertTrue(cmp_['experimental'])
        self.assertAlmostEqual(p['1'] / p['2'], 1.12, places=6)

    def test_neutral_cases(self):
        rows, runners = race([14] * 4)
        self.assertEqual(s3.adjust(rows, runners, START, now=NOW, flags_index={}), (rows, None))
        self.assertEqual(s3.adjust(rows, runners, START, now=NOW, flags_index={'nobody': ['2026-12-16']}), (rows, None))
        with patch.dict(os.environ, {'MONTY_V7_STEWARDS_S3': 'off'}):
            self.assertEqual(s3.adjust(rows, runners, START, now=NOW, flags_index={'horse 1': ['2026-12-16']}), (rows, None))
        self.assertEqual(s3.adjust(rows, runners, START, now=NOW + timedelta(hours=5),
                                   flags_index={'horse 1': ['2026-12-16']}), (rows, None))

    def test_live_index_reads_live_dates_only_and_applies_attribution(self):
        with tempfile.TemporaryDirectory() as root:
            for day, rows in (('2026-12-20', [dict(horse='WIDE ONE', incidents=[dict(incident='wide_without_cover', role='unclear', negated=False)]),
                                              dict(horse='NOT WIDE', incidents=[dict(incident='wide_without_cover', role='unclear', negated=True)]),
                                              dict(horse='CAUSED', incidents=[dict(incident='wide_without_cover', role='unclear', negated=False),
                                                                              dict(incident='checked_hampered_crowded', role='cause', negated=False)])]),
                              ('2025-06-01', [dict(horse='SEALED', incidents=[dict(incident='wide_without_cover', role='unclear', negated=False)])])):
                Path(root, day).mkdir()
                Path(root, day, 'abcd.json').write_text(json.dumps(dict(date=day, races={'1': rows})))
            doc = idx.build(root, date(2026, 12, 30))
        self.assertEqual(doc['horses'], {'wide one': ['2026-12-20']})
        self.assertEqual(doc['reports'], 1)

    def test_collector_refuses_sealed_dates(self):
        from research import rq_stewards
        with patch.object(sys, 'argv', ['rq_stewards', '--start', '2025-01-01', '--end', '2025-01-03']), \
                self.assertRaises(SystemExit):
            rq_stewards.main()


if __name__ == '__main__':
    unittest.main()
