import unittest
import json
from copy import deepcopy
from hashlib import sha256
from unittest.mock import Mock
from research.astra_gate import load, audit, coverage, enough, history
from research.astra_indices import features
from research.astra_contrasts import rank_arms, place_arms, controls


def fixture():
    starts = []
    for i in range(1,5):
        order = 'ABCD' if i<=2 else 'DBCA'
        rows = [dict(id=h,rank=order.index(h)+1,verified=True,completed=True,scratched=False,
                     placed=order.index(h)<3) for h in 'ABCD']
        time = f'2021-0{i}-01T04:00:00Z'
        starts.append(dict(at=time,official=True,known=time.replace('04:','05:'),race_id=str(i),verified=True,
                           starters=4,rows=rows,terms='exactly_three',places_verified=True,
                           places_known=time.replace('04:','05:')))
    return dict(day='2021-06-01T04:00:00Z',race_id='T',verified=True,starters=2,
                roster=[dict(id=h,linked=True,complete=True,scratched=False,starts=starts) for h in 'AD'])


class Gate(unittest.TestCase):
    def setUp(self):
        self.f = fixture()
        self.a = self.f['roster'][0]
        self.r = self.a['starts'][0]
        self.rows = self.r['rows']

    def counts(self,mode='A'):
        return audit([self.f],mode)['all']

    def test_forbidden_before_read(self):
        reader = Mock()
        for bad in ('2023','2024','2025','2026','../2021','2021/../../2024'):
            m = {'asof/2020.json':'a'*64, 'asof/'+bad+'.json':'b'*64}
            with self.assertRaises(ValueError):
                load(m,m,reader)
        reader.assert_not_called()

    def test_digest(self):
        raw = json.dumps([self.f]).encode()
        m = {'asof/2021.json':sha256(raw).hexdigest()}
        self.assertEqual(load(m,m,lambda _:raw),[self.f])
        with self.assertRaises(ValueError):
            load(m,m,lambda _:b'[]')

    def test_outcome_scope(self):
        self.f['winner']='A'
        with self.assertRaises(ValueError):
            self.counts()

    def test_leak(self):
        self.r['race_id']='T'
        self.assertEqual(self.counts()['target_leak'],2)

    def test_missing_prior_publication_timestamp_is_allowed(self):
        self.r.pop('known')
        self.r.pop('places_known')
        for mode in ('A', 'B4', 'B2'):
            self.assertEqual(self.counts(mode)['eligible_fields'], 1)
        self.r['verified'] = False
        self.assertEqual(self.counts()['identity'], 2)

    def test_same_day(self):
        self.r['at']=self.f['day']
        self.assertEqual(self.counts()['timestamp'],2)

    def test_duplicate(self):
        self.rows[1]['id']='A'
        self.assertEqual(self.counts()['identity'],2)

    def test_unverified_link(self):
        self.a['linked']=False
        self.assertEqual(self.counts()['unlinked'],1)

    def test_cross_runner(self):
        self.a['starts']=deepcopy(self.a['starts'])
        self.a['starts'][0]['rows'][0]['rank']=None
        self.assertEqual(self.counts()['race_conflict'],2)

    def test_scratch(self):
        self.rows[1]['scratched']=None
        self.assertEqual(self.counts()['scratch_unknown'],2)
        self.rows[1]['scratched']=True
        self.assertEqual(self.counts()['scratch_conflict'],2)

    def test_completed(self):
        self.rows[0]['completed']=False
        self.assertEqual(self.counts()['not_completed'],1)

    def test_field(self):
        self.r['starters']=5
        self.assertEqual(self.counts()['field_conflict'],2)

    def test_rank(self):
        for rank in (False,0,-1,5,1.5,2):
            self.rows[0]['rank']=rank
            self.assertEqual(self.counts()['rank_conflict'],2)

    def test_heat(self):
        self.rows[1]['rank']=1
        self.assertEqual(self.counts()['rank_conflict'],2)
        for a in self.rows[:2]:
            a['heat']='H'
        self.assertEqual(self.counts()['verified_heat_excluded'],2)
        self.rows[2]['rank']=2
        self.assertEqual(self.counts()['rank_conflict'],2)

    def test_place_independent(self):
        self.rows[0]['rank']=None
        self.assertEqual(self.counts()['missing_rank'],1)
        self.assertEqual(self.counts('B4')['eligible_fields'],1)
        self.rows[0]['placed']=False
        self.assertEqual(self.counts('B4')['place_unverified'],2)

    def test_place_terms(self):
        self.r['terms']='two'
        self.assertEqual(self.counts('B4')['place_unverified'],2)
        self.assertEqual(self.counts()['eligible_fields'],1)

    def test_short(self):
        self.a['starts']=self.a['starts'][2:]
        self.assertEqual(self.counts()['short_history'],1)
        self.assertEqual(self.counts('B2')['eligible_fields'],1)

    def test_gate(self):
        for n,d,want in [(500,60,True),(499,60,False),(500,59,False)]:
            self.assertEqual(enough(dict(all=dict(matched_fields=n,matched_dates=d))),want)

    def test_complete_form_field_does_not_count_as_a_matched_field(self):
        for mode in ('A', 'B4', 'B2'):
            x = self.counts(mode)
            self.assertEqual(x['eligible_fields'], 1)
            self.assertEqual(x.get('matched_fields', 0), 0)
        self.assertFalse(enough({'all': {'eligible_fields': 999, 'eligible_dates': 99}}))
        self.f.update(benchmark_verified=True, benchmark_roster=['A', 'C'])
        self.assertEqual(self.counts()['benchmark_unverified_or_unmatched'], 1)
        self.f['benchmark_roster'] = ['A', 'D']
        self.assertEqual(self.counts()['matched_dates'], 1)
        self.assertEqual(self.counts()['matched_fields'], 1)

    def test_conflicting_snapshots(self):
        other = deepcopy(self.f)
        other['race_id']='U'
        other['roster'][0]['starts'][0]['rows'][0]['rank']=None
        self.assertEqual(audit([self.f,other])['all']['race_conflict'],4)
        other['day']='2021-06-02T04:00:00Z'
        self.assertEqual(audit([self.f,other])['all']['eligible_fields'],1)

    def test_unverified_start(self):
        self.r['verified']=False
        self.assertEqual(self.counts()['identity'],2)

    def test_optional_publication_metadata_does_not_change_replicated_result(self):
        self.a['starts'] = deepcopy(self.a['starts'])
        self.a['starts'][-1]['known'] = None
        self.a['starts'][-1]['places_known'] = None
        self.assertEqual(self.counts()['eligible_fields'], 1)
        self.assertEqual(self.counts('B4')['eligible_fields'], 1)

    def test_minimum_gaps_use_same_history_and_are_inclusive(self):
        self.f['day'] = '2021-04-03T04:00:00Z'
        self.f.update(benchmark_verified=True, benchmark_roster=['A', 'D'])
        raw = json.dumps([self.f]).encode()
        manifest = {'asof/2021.json': sha256(raw).hexdigest()}
        output = coverage(manifest, manifest, lambda _: raw)
        for mode in ('A', 'B4', 'B2'):
            self.assertEqual(output[mode]['all']['matched_fields'], 1)
            self.assertEqual(output['sensitivity']['gap_3_days'][mode]['all']['minimum_gap'], 2)
            self.assertEqual(output['sensitivity']['gap_7_days'][mode]['all']['minimum_gap'], 2)
        self.f['day'] = '2021-04-04T04:00:00Z'
        self.assertEqual(audit([self.f], minimum_gap=3)['all']['matched_fields'], 1)
        self.f['day'] = '2021-04-08T04:00:00Z'
        self.assertEqual(audit([self.f], minimum_gap=7)['all']['matched_fields'], 1)

    def test_subsequent_result_is_rejected_before_its_rows_are_read(self):
        self.r['at'] = '2021-06-02T04:00:00Z'
        self.r.pop('rows')
        self.assertEqual(self.counts()['timestamp'], 2)

    def test_missing_place_never_extrapolated(self):
        self.rows[0]['placed']=None
        self.assertEqual(self.counts('B4')['place_unverified'],2)

    def test_manifest_pin_before_io(self):
        reader=Mock()
        with self.assertRaises(ValueError):
            load({'asof/2021.json':'0'*64},{'asof/2021.json':'1'*64},reader)
        reader.assert_not_called()

    def test_forecasts(self):
        odds = {'A':2,'D':2}
        def values(mode):
            return {a['id']:history(a,self.f,mode,set())[1] for a in self.f['roster']}
        frozen = features(__import__('datetime').date(2021,6,1),list(odds),values('A'),verified=True)
        arms = rank_arms(frozen,odds)
        self.assertEqual(len(arms),9)
        self.assertEqual(arms['level']['D'],.5)
        self.assertGreater(arms['momentum']['D'],arms['latest']['D'])
        self.assertGreater(arms['separation']['D'],arms['leader_only']['D'])
        self.assertEqual(controls(self.f,frozen,arms['market'])['concentration'],0)
        self.assertEqual(len(place_arms(values('B4'),odds,'B4')),7)
        self.assertEqual(len(place_arms(values('B2'),odds,'B2')),2)
        for x in arms.values():
            self.assertAlmostEqual(sum(x.values()),1)

    def test_official_result_required(self):
        for x in (False,None,1):
            self.a['starts'][-1]['official']=x
            for mode in ('A','B4','B2'):
                self.assertEqual(self.counts(mode)['unverified_official'],2)


    def test_calendar_gaps(self):
        for mode in ('A','B4','B2'):
            for days in (1,2,3,6,7):
                self.f['day']=f'2021-04-{days+1:02d}T03:00:00Z'
                for gap in (1,3,7):
                    c=audit([self.f],mode,minimum_gap=gap)['all']
                    self.assertEqual(c.get('eligible_fields',0),int(days>=gap))
                    self.assertEqual(c.get('minimum_gap',0),2*int(days<gap))


    def test_newest_start_cannot_be_skipped(self):
        recent=deepcopy(self.r)
        recent.update(at='2021-05-31T12:00:00Z',race_id='late')
        self.a['starts'].append(recent)
        self.assertEqual(audit([self.f],'A',minimum_gap=3)['all']['minimum_gap'],2)


    def test_no_odds_or_tips(self):
        for key in ('odds','expert_tips'):
            with self.assertRaises(ValueError):
                audit([dict(self.f,**{key:1})])

