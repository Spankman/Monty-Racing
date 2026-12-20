import json
import unittest
from research.test_astra_final import replay,total
from research.astra_identity import bridge


def rotate(i,r,m):
    for j,x in enumerate(r['runners']):
        x['tab_number']=tab=1+(i+j)%4
        m[j]=(tab,m[j][1],False,f'{j}-{tab}')


def support(i,r,m):
    rotate(i,r,m)
    for x in r['runners']:
        x.pop('horse_id')
        x['trainer']='Example Stable'


def audit(change,base=support):
    def mutate(i,r,m):
        base(i,r,m)
        change(i,r,m)
    return replay(mutate)['reconstructed']


class Linkage(unittest.TestCase):
    def test_changing_numbers(self):
        r=replay(rotate)
        self.assertEqual(total(r)['matched_fields'],0)
        ir=r['reconstructed']
        self.assertEqual(total(ir)['all_horse_id_fields'],1)
        self.assertEqual(total(ir)['matched_dates'],1)
        self.assertEqual(total(ir,'B2')['matched_fields'],3)
        for g in (3,7):
            self.assertEqual(total(ir,'A',g)['matched_fields'],0)
        self.assertFalse(any(ir['size_pass'].values()))

    def test_trainer_path(self):
        ir=replay(support)['reconstructed']
        self.assertEqual(total(ir)['trainer_supported_fields'],1)
        self.assertEqual(total(ir)['eligible_trainer_supported'],4)
        self.assertNotIn('Example Stable',json.dumps(ir))

    def test_no_name_only(self):
        for v in ('','unknown','N/A',None):
            r=audit(lambda i,r,m:r['runners'][0].update(trainer=v))
            self.assertEqual(total(r)['matched_fields'],0)
            self.assertEqual(total(r)['no_bridge'],1)
            self.assertEqual(r['diagnostics']['2020_4']['rank_present_fields'],1)

    def test_unconnected_switch(self):
        def mutate(i,r,m):
            if i==4:
                r['runners'][0]['trainer']='New Yard'
        self.assertEqual(total(audit(mutate))['no_bridge'],1)
        self.assertEqual(bridge([('','old'),('h','old'),('h','new'),('','new')]),'trainer_supported')
        self.assertIsNone(bridge([('h','old'),('other','old')]))

    def test_same_tab_changed_id(self):
        def mutate(i,r,m):
            if i==4:
                m[0]=(*m[0][:3],'new')
        ir=audit(mutate)
        self.assertEqual(total(ir)['selection_conflict'],1)
        self.assertEqual(total(ir,'B2')['matched_fields'],2)

    def test_reused_id(self):
        def mutate(i,r,m):
            if i==1:
                m[1]=(*m[1][:3],m[0][3])
        self.assertEqual(total(audit(mutate))['selection_conflict'],2)

    def test_conflicting_horse_id(self):
        def mutate(i,r,m):
            if i==1:
                r['runners'][0]['horse_id']='Z'
        self.assertEqual(total(audit(mutate,rotate))['horse_id_conflict'],1)

    def test_missing_selection(self):
        def mutate(i,r,m):
            if i==1:
                m[0]=(*m[0][:3],'')
        self.assertEqual(total(audit(mutate))['selection_unverified'],1)

    def test_origin(self):
        def mutate(i,r,m):
            r['runners'][0]['name']+=' (NZ)' if i==2 else ' (AUS)'
        self.assertEqual(total(audit(mutate))['origin_conflict'],1)

    def test_no_skipping(self):
        def mutate(i,r,m):
            if i==3:
                m.pop()
        self.assertEqual(total(audit(mutate))['matched_fields'],0)
        self.assertGreater(total(audit(mutate),'B2')['history_mismatch'],0)

    def test_result_invariance(self):
        def mutate(i,r,m):
            if i==4:
                r.update(official=False,status='abandoned')
                for x in r['runners']:
                    x.update(finish_position=42,placed=False)
        self.assertEqual(audit(mutate),replay(support)['reconstructed'])
