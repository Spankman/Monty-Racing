import json
import unittest
from datetime import timedelta
from research.astra_final import Final, inspect_field
from research.astra_extract import roster, previous
from research.test_astra_roster import fixture, KEY


def replay(change=lambda *args:None):
    gate=Final()
    for i in range(5):
        day,r,m,_=fixture(i)
        members=[(*x[:3],str(x[0])) for x in m]
        change(i,r,members)
        status,active=roster(KEY,members,r,{})
        inspect_field(gate.schema,day,members,r,status)
        field=dict(status=status,roster=active,members=members,market=str(i),race_id=r['id'],size=4,kind='BM')
        good=gate.day(day,[field])
        if i<4:
            gate.remember(day,previous(r,day,day+timedelta(days=1)),r,r['id'] in good)
    return gate.summary()


def total(data,mode='A',gap=1):
    return data['coverage'][mode][gap]['all']


class FinalTests(unittest.TestCase):
    def test_final_subset(self):
        data=replay()
        for key,n in [('A',1),('B4',1),('B2',3)]:
            self.assertEqual(total(data,key)['matched_dates'],n)
            self.assertEqual(total(data,key)['matched_fields'],n)
            for gap in (3,7):
                self.assertEqual(total(data,key,gap)['matched_fields'],0)
        self.assertFalse(any(data['size_pass'].values()))

    def test_betfair_bridge(self):
        def change(i,r,m):
            for a in r['runners']:
                a.pop('horse_id')
        self.assertEqual(total(replay(change))['matched_fields'],1)

    def test_missing_ids(self):
        def change(i,r,m):
            r['runners'][0].pop('horse_id')
            m[0]=(*m[0][:3],'')
        self.assertGreater(total(replay(change))['unstable_id'],0)

    def test_alias(self):
        def change(i,r,m):
            if i==2:
                m[1]=(*m[1][:3],m[0][3])
        self.assertGreater(total(replay(change))['id_conflict'],0)

    def test_unmatched_barrier(self):
        def change(i,r,m):
            if i==2:
                m.pop()
        self.assertGreater(total(replay(change))['history_mismatch'],0)

    def test_place_terms(self):
        data=replay(lambda i,r,m:r.update(paid_places=2))
        self.assertEqual(total(data,'B2')['matched_fields'],0)
        self.assertEqual(total(data)['matched_fields'],1)

    def test_official(self):
        data=replay(lambda i,r,m:r.update(official=False,status='resulted'))
        self.assertEqual(total(data)['matched_fields'],0)
        self.assertGreater(total(data)['unverified_official'],0)

    def test_target_invariance(self):
        def change(i,r,m):
            if i==4:
                r['runners'].reverse()
                for x in r['runners']:
                    x.update(finish_position=9,placed=False,dividend='PRIVATE')
                r.update(official=False,paid_places=2)
        self.assertEqual(replay(),replay(change))
        self.assertNotIn('PRIVATE',json.dumps(replay(change)))

    def test_country(self):
        def change(i,r,m):
            r['runners'][0]['name']+=' (NZ)' if i==3 else ' (AUS)'
        self.assertGreater(total(replay(change))['origin_conflict'],0)

    def test_diagnostic_cannot_promote(self):
        data=replay(lambda i,r,m:r.update(official=False,is_official=True))
        self.assertEqual(data['schema']['2020']['last_4_rank_present_fields'],1)
        self.assertEqual(total(data)['matched_fields'],0)

    def test_missing_latest(self):
        def change(i,r,m):
            if i==3:
                r['runners'][0].pop('finish_position')
        self.assertEqual(total(replay(change))['matched_fields'],0)

    def test_integrated_private_projection(self):
        from unittest.mock import patch
        from pathlib import Path
        from io import StringIO
        import gzip, hashlib, tempfile
        from research.astra_extract import extract
        lines=['WIN_RESULT,WIN_MARKET_ID,LOCAL_MEETING_DATE,TRACK,RACE_NO,STATE_CODE,SELECTION_NAME,TAB_NUMBER,SELECTION_ID']
        docs={}
        for i in range(5):
            d,r,m,_=fixture(i)
            r.update(track='TEST',race_no=1,race_type='T')
            docs[d]=([r],[])
            for tab,(nm,_),_,_ in m:
                lines.append(f'LOSER,{i+1},{d},TEST,1,QLD,{nm},{tab},{tab}')
        raw='\n'.join(lines).encode()
        meta=dict(sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),rows=len(lines)-1)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'synthetic.gz'
            path.write_bytes(gzip.compress(raw))
            with patch('research.astra_extract.inventory',return_value=[(2020,1,path,meta,list(docs))]), \
                 patch('research.astra_extract.decryptor',return_value=(None,lambda:None)), \
                 patch.dict('os.environ',MONTY_RECOVERY_KEY='fixture',MONTY_RECOVERY_PASSPHRASE='fixture'), \
                 patch('research.astra_extract.read_day',side_effect=lambda root,d,*args:docs.get(d,([],[]))):
                out=StringIO()
                extract(Path(folder),out)
                from research.astra_recover import Recovery
                row=docs[min(docs)][0][0]['runners'][0]
                row['finish_position']='1st'
                recovered=StringIO()
                extract(Path(folder),recovered,Recovery({}))
                pair=json.loads(recovered.getvalue())
                self.assertEqual(pair['final_starters']['reconstructed']['coverage']['A']['1']['all']['matched_fields'],0)
                self.assertEqual(pair['recovery']['reconstructed']['coverage']['A']['1']['all']['matched_fields'],1)
                self.assertEqual(pair['recovery']['evidence']['2020']['ranks_recovered'],1)
                row['finish_position']=1
                duplicate=dict(docs[d][0][0],id='duplicate',track='OTHER')
                docs[d][0].append(duplicate)
                disputed=StringIO()
                extract(Path(folder),disputed)
        collision=json.loads(disputed.getvalue())['final_starters']['reconstructed']
        self.assertEqual(collision['coverage']['A']['1']['all']['ambiguous_source'],4)
        self.assertEqual(collision['coverage']['A']['1']['all']['matched_fields'],0)
        result=json.loads(out.getvalue())
        self.assertEqual(result['final_starters']['reconstructed']['coverage']['A']['1']['all']['matched_fields'],1)
        self.assertEqual(result['rosters']['all']['final_only'],5)
        self.assertEqual(result['coverage']['A']['1']['all']['matched_fields'],0)
        self.assertEqual(result['final_starters']['coverage']['A']['1']['all']['matched_fields'],1)
        self.assertNotIn('LOSER',out.getvalue())
