from datetime import date, datetime, timezone
from hashlib import sha256
import json
from unittest.mock import Mock
import unittest

from research.astra_coverage import Partition, audit, audit_partitions


class Coverage(unittest.TestCase):
    def setUp(self):
        self.hist = {h: [dict(horse_id=h, race_id=h + str(i), ran=True, scratched=False, dead_heat=False,
                    official=True, completed=True, race_verified=True, starters_verified=True,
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
        self.assertEqual((x["runner_missing_rank"], x["runner_eligible"], x["fields_incomplete"]), (1,1,1))

    def test_local_midnight(self):
        row = self.hist["A"][-1]
        row.pop("observed_at")
        row["started_at"] = datetime(2022,5,31,14,tzinfo=timezone.utc)
        self.assertEqual(self.count()["runner_date"], 1)
        row["started_at"] = datetime(2022,5,31,13,59,tzinfo=timezone.utc)
        self.assertEqual(self.count()["eligible_days"], 1)
        for gap in (3,7):
            result=audit([self.field],verified_manifest=True,gap=gap)
            self.assertEqual(result[2022]['runner_minimum_gap'],1)
            self.assertFalse(result['gate']['ready'])
        row['completed']=False
        self.assertEqual(self.count()['runner_unverified_official_completion'],1)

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



    def test_forbidden_partition_rejects_the_full_manifest_before_reader(self):
        reader = Mock()
        allowed = Partition('astra-development/2022/part.json', 2022, '0' * 64)
        for year in (2019, 2023, 2024, 2026):
            forbidden = Partition(f'astra-development/{year}/part.json', year, '1' * 64)
            with self.assertRaises(ValueError):
                audit_partitions([allowed, forbidden], reader, verified_manifest=True)
        with self.assertRaises(ValueError):
            audit_partitions([Partition('astra-development/2023/part.json', 2022, '0' * 64)],
                             reader, verified_manifest=True)
        reader.assert_not_called()

    def test_partition_digest_and_target_outcomes_are_rejected(self):
        payload = dict(schema='astra-outcome-free.v1', year=2022, fields=[])
        raw = json.dumps(payload).encode()
        part = Partition('astra-development/2022/part.json', 2022, sha256(raw).hexdigest())
        self.assertFalse(audit_partitions([part], lambda _: raw, verified_manifest=True)['gate']['ready'])
        with self.assertRaisesRegex(ValueError, 'digest'):
            audit_partitions([part], lambda _: raw + b' ', verified_manifest=True)
        with self.assertRaisesRegex(ValueError, 'outcome-bearing'):
            audit([dict(self.field, winner='A')], verified_manifest=True)

    def test_target_result_in_prior_history_is_rejected_even_with_earlier_clock(self):
        self.hist['A'][-1]['race_id'] = self.field['race_id']
        self.assertEqual(self.count()['runner_target_history'], 1)

    def test_conflicting_positions_and_unresolved_dead_heat(self):
        a, b = self.hist['A'][-1], self.hist['B'][-1]
        b['race_id'] = a['race_id']
        self.assertEqual(self.count()['runner_conflicting_result'], 2)
        a.update(dead_heat=True, dead_heat_group=['A', 'B'])
        self.assertEqual(self.count()['runner_conflicting_result'], 2)
        b.update(dead_heat=True, dead_heat_group=['A', 'B'])
        self.assertEqual(self.count()['runner_verified_dead_heat'], 2)
        b['starters'] = 9
        self.assertEqual(self.count()['runner_conflicting_result'], 2)

    def test_scratch_is_excluded_but_ambiguous_start_is_not_imputed(self):
        a = self.hist['A'][-1]
        a.update(ran=False, scratched=True, finish=None)
        self.assertEqual(self.count()['fields_eligible'], 1)
        a.update(ran=True)
        self.assertEqual(self.count()['runner_unknown_start'], 1)

    def test_race_day_gate_and_strata(self):
        self.field['race_class'] = 'BM 64'
        result = audit([self.field], verified_manifest=True)
        self.assertEqual(result[2022]['by_class']['BM 64']['fields_eligible'], 1)
        self.assertEqual(result[2022]['by_field_size']['2']['eligible_days'], 1)
        self.assertEqual(result['gate']['eligible_races'], 0)
        self.field.update(benchmark_roster=['A', 'B'], benchmark_roster_verified=True,
                          decision_at=datetime(2022, 6, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(audit([self.field], verified_manifest=True)['gate']['eligible_races'], 1)
        self.assertFalse(result['gate']['ready'])
