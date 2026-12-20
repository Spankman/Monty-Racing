import unittest
from collections import Counter
from datetime import timedelta
from research.astra_evidence import Evidence, official_status, field_difference, terms_schema
from research.astra_extract import previous
from research.test_astra_final import replay, total
from research.test_astra_roster import fixture, D


def official(i,r,m):
    r.pop('official')
    r.update(result_status=' Official ',status='resulted')


class EvidenceTests(unittest.TestCase):
    def test_explicit_status(self):
        result=replay(official)
        self.assertEqual(total(result)['matched_fields'],1)
        self.assertEqual(result['schema']['2020']['verified_official_prior'],4)

    def test_contradictions(self):
        for k,v in [('official',False),('is_official',False),('status','abandoned'),
                    ('is_resulted',False),('race_status','interim'),('cancelled',True),
                    ('result_status','pending'),('result_status','unofficial')]:
            record=dict(status='resulted',result_status='official')
            record[k]=v
            self.assertFalse(official_status(record),k)
        self.assertFalse(official_status(dict(official=True,result_status='interim')))
        self.assertFalse(official_status(dict(status='resulted')))

    def test_official_does_not_invent_completion(self):
        d,r,m,_=fixture(0)
        official(0,r,m)
        r['runners'][0].pop('finish_position')
        x=previous(r,d,d+timedelta(days=1))['rows'][0]
        self.assertIsNone(x['rank'])
        self.assertFalse(x['completed'])
        r['runners'][1]['is_scratched']=True
        self.assertFalse(previous(r,d,d+timedelta(days=1))['official'])

    def test_target_status_unused(self):
        def mutate(i,r,m):
            if i==4:
                r.update(result_status='unofficial',status='void')
        self.assertEqual(replay(),replay(mutate))

    def test_selection_id_by_tab(self):
        e=Evidence()
        for i,(t,s) in enumerate([(1,'10'),(2,'20'),(1,'10'),(1,'20'),(1,'20'),(2,'20')]):
            e.market(D+timedelta(days=i),[dict(members=[(t,('A','AU'),False,s)])])
        c=e.years['2020']
        self.assertEqual(c['changed_tab_changed_id'],2)
        self.assertEqual(c['changed_tab_same_id'],1)
        self.assertEqual(c['same_tab_changed_id'],1)
        self.assertEqual(c['same_tab_same_id'],1)
        self.assertEqual(c['repeat_name_tab_same_id'],3)

    def test_split_and_reconciliation(self):
        def mutate(i,r,m):
            if i==2:
                m[0]=(*m[0][:3],'other')
                r['runners'][1]['horse_id']='C'
        result=replay(mutate)
        c=result['evidence']['years']['2020']
        self.assertEqual(c['conflict_total'],total(result)['id_conflict'])
        self.assertGreater(c['conflict_b_name_many_ids'],0)
        self.assertGreater(c['conflict_k_id_many_names'],0)
        self.assertEqual(total(result)['matched_fields'],0)

    def test_scratching_disputes(self):
        d,r,m,_=fixture(0)
        m[0]=(1,m[0][1],True,'1')
        c=Counter()
        field_difference(c,m,r['runners'])
        self.assertEqual(c['only_matching_removal_disputes'],1)
        field_difference(c,m[1:],r['runners'])
        self.assertEqual(c['krok_extra_absent_betfair'],1)
        self.assertEqual(c['only_matching_removal_disputes'],1)
        m[0]=(1,('Z',''),True,'1')
        field_difference(c,m,r['runners'])
        self.assertEqual(c['krok_extra_marked_removed'],2)
        self.assertEqual(c['krok_extra_removed_same_identity'],1)

    def test_terms_independent(self):
        c=Counter()
        terms_schema(['PLACE_RESULT','PLACE_MARKET_ID','NUMBER_OF_WINNERS'],c)
        self.assertEqual(c['months_with_candidate_terms'],0)
        terms_schema(['PLACE_NUMBER_OF_WINNERS'],c)
        self.assertEqual(c['months_with_candidate_terms'],1)
        def change(i,r,m):
            official(i,r,m)
            r.pop('places_verified')
        result=replay(change)
        self.assertEqual(total(result,'B4')['matched_fields'],0)
        self.assertEqual(total(result,'B2')['matched_fields'],0)

    def test_removed_and_duplicate_not_persistence(self):
        e=Evidence()
        a=(1,('A','AU'),False,'1')
        b=(2,('A','AU'),True,'2')
        for i,l in enumerate([[a,a],[b],[a]]):
            e.market(D+timedelta(days=i),[dict(members=l)])
        self.assertEqual(e.years['2020'],{'bf_observations':1})
