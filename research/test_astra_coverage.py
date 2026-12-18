from datetime import date, datetime, timezone
import unittest

from research.astra_coverage import audit


class Coverage(unittest.TestCase):
    def setUp(self):
        self.hist = {h: [dict(horse_id=h, race_id=str(i), ran=True,
                    identity_verified=True, result_verified=True, finish=2, starters=8,
                    started_at=datetime(2022,i,1,2,tzinfo=timezone.utc),
                    observed_at=datetime(2022,i,1,3,tzinfo=timezone.utc))
                    for i in range(1,6)] for h in ("A","B")}
        self.field = dict(day=date(2022,6,1), timezone="Australia/Brisbane",
                          race_id="x", roster_verified=True, roster=["A","B"], history=self.hist)

    def count(self):
        return audit([self.field], verified_manifest=True)[2022]

    def test_four_not_six(self):
        self.hist["A"][0]["finish"] = None
        self.assertEqual(self.count()["fields_eligible"], 1)
        self.hist["A"][2]["finish"] = None
        x = self.count()
        self.assertEqual((x["runner_rank_or_size"], x["runner_eligible"], x["fields_incomplete"]), (1,1,1))

    def test_local_midnight(self):
        row = self.hist["A"][-1]
        row["observed_at"] = datetime(2022,5,31,14,tzinfo=timezone.utc)
        self.assertEqual(self.count()["runner_availability"], 1)
        row["observed_at"] = datetime(2022,5,31,13,59,tzinfo=timezone.utc)
        self.assertEqual(self.count()["eligible_days"], 1)
        row["observed_at"] = row["started_at"].replace(hour=1)
        self.assertEqual(self.count()["runner_availability"], 1)

    def test_identity(self):
        self.hist["A"][1]["horse_id"] = "B"
        del self.hist["B"]
        x = self.count()
        self.assertEqual((x["runner_identity"], x["runner_missing_link"]), (1,1))

    def test_unknown(self):
        self.hist["A"][3]["ran"] = None
        self.hist["B"] = self.hist["B"][:3]
        x = self.count()
        self.assertEqual((x["runner_unknown_start"], x["runner_short_history"]), (1,1))

    def test_scope(self):
        with self.assertRaises(ValueError):
            audit([self.field])
        with self.assertRaises(ValueError):
            audit([self.field]*2, verified_manifest=True)
        with self.assertRaises(ValueError):
            audit([dict(day=date(2023,1,1))], verified_manifest=True)

    def test_roster(self):
        self.field["roster"] = ["A","A"]
        self.assertEqual(self.count()["fields_invalid_roster"], 1)

