from collections import Counter
from datetime import date,timedelta
import io
import json
import unittest
from unittest.mock import Mock,patch
import zipfile
from pathlib import Path
from research.astra_recover import Recovery,parse_zip,explicit,inventory,FILES,PIN
from research.astra_extract import previous
from research.test_astra_roster import fixture
from research.test_astra_final import replay

D=date(2022,11,1)
V='demo'


def sample():
    r=fixture(0)[1]
    r.update(local_date=str(D),race_no=1,track=V)
    r['runners'][-1]['finish_position']=None
    return r


def zipped(ext='csv',key='FinishPosition'):
    stream=io.BytesIO()
    rows=[dict(RaceNumber=1,TabNumber=i,HorseName=nm,**{key:i}) for i,nm in enumerate('ABCD',1)]
    if ext=='csv':
        body=','.join(rows[0])+'\n'+''.join(','.join(map(str,x.values()))+'\n' for x in rows)
    elif ext=='xml':
        body='<Race>'+''.join('<Runner>'+''.join(f'<{k}>{v}</{k}>' for k,v in x.items())+'</Runner>' for x in rows)+'</Race>'
    else:
        body=json.dumps(rows)
    with zipfile.ZipFile(stream,'w') as z:
        z.writestr('race.'+ext,body)
    return stream.getvalue()


def apply(r,rq=None,matched=True):
    g=Recovery({})
    g.close(D)
    if rq:
        g.rq[V]=rq
    orig=previous(r,D,D+timedelta(days=1))
    return orig,g.recover(D,r,orig,matched)


class RankRecovery(unittest.TestCase):
    def test_formats(self):
        self.assertEqual([explicit(x) for x in ['04','4th','1st','2nd','3rd','11th','12th','21st']],[4,4,1,2,3,11,12,21])
        for x in ('1th','3rd/10','4 DH',0,False,'DNP','unplaced','-1',None):
            self.assertIsNone(explicit(x))

    def test_explicit_sources(self):
        for field,value in [('finish_position','04'),('finishing_position','4th'),('official_finish_position',4)]:
            r=sample()
            r['runners'][-1][field]=value
            before,after=apply(r)
            self.assertIsNone(before['rows'][-1]['rank'])
            self.assertEqual(after['rows'][-1]['rank'],4)
            self.assertTrue(after['rows'][-1]['completed'])

    def test_no_inferred_remainder(self):
        r=sample()
        r['runners'][-1].update(position=4,placed=False,final_position=4,rank=4)
        self.assertIsNone(apply(r)[1]['rows'][-1]['rank'])
        self.assertFalse(parse_zip(zipped('csv','Position'),D,V,Counter()))

    def test_complete_external_rank(self):
        for ext in ('csv','xml','json'):
            rq=parse_zip(zipped(ext),D,V,Counter())
            self.assertEqual(apply(sample(),rq)[1]['rows'][-1]['rank'],4)
            rq[1][0]=(1,('wrong',''),1)
            self.assertIsNone(apply(sample(),rq)[1]['rows'][-1]['rank'])

    def test_exclusions(self):
        for flag,value in [('completed',False),('is_dead_heat',True),('dnf',True),
                          ('disqualified',True),('finish_position','DNF'),('dead_heat_group','G')]:
            r=sample()
            r['runners'][-1].update({flag:value},finishing_position=4)
            self.assertIsNone(apply(r)[1]['rows'][-1]['rank'])
        r=sample()
        r['runners'][-1].update(finishing_position=4)
        self.assertIsNone(apply(r,matched=False)[1]['rows'][-1]['rank'])
        r['official']=False
        self.assertIsNone(apply(r)[1]['rows'][-1]['rank'])

    def test_rank_collision(self):
        r=sample()
        r['runners'][-1].update(finishing_position=3)
        self.assertIsNone(apply(r)[1]['rows'][-1]['rank'])
        r['runners'][-1].update(finishing_position=4)
        r['runners'][1]['finish_rank']=3
        self.assertIsNone(apply(r)[1]['rows'][-1]['rank'])

    def test_prior_only(self):
        g=Recovery({})
        with self.assertRaises(ValueError):
            g.recover(D,sample(),None,True)
        for d in (date(2019,12,31),date(2022,12,31),date(2023,1,1),date(2024,1,1)):
            with self.assertRaises(ValueError):
                g.close(d)

    def test_partition_before_payload(self):
        leaked=[['raw/rq-sectionals/2023-01-01/Test.zip.gz',10,'0'*64]]+FILES[1:]
        with patch('research.astra_recover.FILES',leaked),patch('subprocess.check_output',return_value=PIN),patch('gzip.open') as op:
            with self.assertRaisesRegex(ValueError,'partition'):
                inventory(Path.cwd())
            op.assert_not_called()

    def test_ceiling_excludes_no_identity(self):
        def no_bridge(i,r,m):
            for x in r['runners']:
                x.pop('horse_id')
        data=replay(no_bridge)['reconstructed']['diagnostics']['2020_4']
        self.assertEqual(data['aligned_fields'],1)
        self.assertEqual(data['identity_complete_fields'],0)
        self.assertEqual(replay()['reconstructed']['diagnostics']['2020_4']['identity_complete_dates'],1)
