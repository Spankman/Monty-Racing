from hashlib import sha256
import json
import unittest
from unittest.mock import Mock
from research.astra_calendar import calendar_audit
from research.astra_gate import enough
from research.test_astra_gate import fixture


class Calendar(unittest.TestCase):
    def setUp(self):
        self.f = fixture()
        self.f.update(day='2021-04-04T00:00:00Z', benchmark_verified=True, benchmark_roster=['A','D'])
        for a in self.f['roster']:
            self.rows = a.pop('starts')
        for r in self.rows:
            r.pop('known')
            r.pop('places_known')

    def run_audit(self):
        data = {f'astra-development/2021/{k}-2021-04-04.json':json.dumps(v).encode()
                for k,v in [('declarations',[self.f]),('prior',self.rows)]}
        return calendar_audit({p:sha256(raw).hexdigest() for p,raw in data.items()},data.__getitem__)

    def test_gap_sweep(self):
        out=self.run_audit()
        for counts in out['coverage'].values():
            self.assertEqual(counts[1]['all']['matched_fields'],1)
            self.assertEqual(counts[3]['all']['matched_dates'],1)
            self.assertEqual(counts[7]['all']['minimum_gap'],2)
        self.assertFalse(out['primary_size_pass'])
        self.assertFalse(enough({'all':dict(matched_fields=600,matched_dates=99,minimum_gap_days=3)}))

    def test_future(self):
        self.rows[0]['at']='2021-04-05T00:00:00Z'
        with self.assertRaises(ValueError):
            self.run_audit()

    def test_wrong_partition(self):
        reader=Mock()
        for pins in ({},{'astra-development/2023/prior-2023-01-01.json':'0'*64},
                     {'astra-development/2022/prior-2022-01-01.json':'1'*64}):
            with self.assertRaises(ValueError):
                calendar_audit(pins,reader)
        reader.assert_not_called()

    def test_target_exclusion(self):
        self.f['winner']='A'
        with self.assertRaises(ValueError):
            self.run_audit()

    def test_unverified_place(self):
        self.rows[-1]['places_verified']=False
        c=self.run_audit()['coverage']
        self.assertEqual(c['A'][1]['all']['matched_fields'],1)
        self.assertEqual(c['B4'][1]['all']['place_unverified'],2)
