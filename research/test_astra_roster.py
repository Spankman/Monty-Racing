import unittest
from datetime import date,timedelta
from pathlib import Path
from unittest.mock import Mock,patch
from research.astra_extract import inventory,markets,market_row,roster,previous,read_day
from research.astra_roster import Gate

D=date(2020,1,1)
KEY=('m','TEST',1)


def fixture(i):
    d=D+timedelta(days=i)
    rows=[dict(name=h,tab_number=j,horse_id=h,is_scratched=False,starts_365d=i)
          for j,h in enumerate('ABCD',1)]
    r=dict(id=str(i+1),local_date=str(d),runners=[dict(x,finish_position=j,placed=j<=3)
           for j,x in enumerate(rows,1)],official=True,paid_places=3,places_verified=True)
    dec=dict(number=1,declared_at=str(d)+'T07:00:00+10:00',
             scheduled_start=str(d)+'T13:00:00+10:00',runners=rows)
    m=[market_row(dict(TAB_NUMBER=x['tab_number'],SELECTION_NAME=x['name'],
                       WIN_RESULT='WINNER' if j==1 else 'LOSER')) for j,x in enumerate(rows,1)]
    return d,r,m,{r['id']:[dec]}


def replay(change=lambda *a:None):
    g=Gate()
    for i in range(5):
        d,r,m,dec=fixture(i)
        change(i,r,m,dec)
        s,a=roster(KEY,m,r,dec)
        g.day(d,[dict(status=s,roster=a,market=str(i),race_id=r['id'],size=4,kind='BM')])
        if i<4:
            g.remember(d,previous(r,d,d+timedelta(days=1)),bool(a))
    return g.summary()


class TestProjection(unittest.TestCase):
    def test_wrong_pin(self):
        with patch('subprocess.check_output',return_value='other'),patch.object(Path,'read_bytes') as read:
            with self.assertRaises(ValueError):
                inventory(Path.cwd(),{'source_refs':{'krok-research':'pin'}})
            read.assert_not_called()

    def test_forbidden(self):
        decrypt=Mock()
        for y in (2019,2023,2024,2026):
            with self.assertRaises(ValueError):
                read_day(Path.cwd(),date(y,1,1),decrypt,{})
        decrypt.assert_not_called()
        with self.assertRaises(ValueError):
            markets([{'LOCAL_MEETING_DATE':'2023-01-02'}],2022,12)

    def test_invariance(self):
        def mutate(i,r,m,dec):
            if i==4:
                r['runners'].reverse()
                for a in r['runners']:
                    a.update(finish_position=10,placed=None,dividend=99)
        self.assertEqual(replay(),replay(mutate))
        self.assertEqual(market_row({'WIN_RESULT':'WINNER'}),market_row({'WIN_RESULT':'LOSER'}))

    def test_gap(self):
        c=replay()['coverage']
        for k,n in [('A',1),('B4',1),('B2',3)]:
            self.assertEqual(c[k][1]['all']['matched_fields'],n)
            for gap in (3,7):
                self.assertEqual(c[k][gap]['all']['matched_dates'],0)

    def test_final(self):
        c=replay(lambda i,r,m,dec:dec.clear())
        self.assertEqual(c['rosters']['all']['final_only'],5)
        self.assertFalse(any(c['size_pass'].values()))
        self.assertEqual(c['coverage']['A'][1]['all']['matched_fields'],0)

    def test_late(self):
        d,r,m,dec=fixture(0)
        dec['1'][0]['declared_at']=dec['1'][0]['scheduled_start']
        self.assertEqual(roster(KEY,m,r,dec)[0],'final_only')

    def test_tab(self):
        d,r,m,dec=fixture(0)
        self.assertFalse(roster(KEY,m+[m[0]],r,dec)[1])
        r['runners'][0]['is_scratched']=True
        self.assertFalse(roster(KEY,m,r,dec)[1])

    def test_country(self):
        d,r,m,dec=fixture(0)
        r['runners'][0]['name']='A (NZ)'
        m[0]=market_row({'TAB_NUMBER':1,'SELECTION_NAME':'A (AUS)','WIN_RESULT':'LOSER'})
        self.assertFalse(roster(KEY,m,r,dec)[1])

    def test_prior_only(self):
        d,r,m,dec=fixture(0)
        with self.assertRaises(ValueError):
            previous(r,d,d)

    def test_missing(self):
        c=replay(lambda i,r,m,dec:r['runners'][0].pop('finish_position'))
        self.assertGreater(c['rosters']['all']['missing_ranks_last_four_by_name'],0)
        self.assertEqual(c['coverage']['A'][1]['all']['matched_fields'],0)

    def test_place_terms(self):
        c=replay(lambda i,r,m,dec:r.update(paid_places=2))
        self.assertEqual(c['coverage']['B2'][1]['all']['matched_fields'],0)
        self.assertEqual(c['coverage']['A'][1]['all']['matched_fields'],1)


class MonthlyArchiveContract(unittest.TestCase):
    header = b'WIN_RESULT,WIN_MARKET_ID,LOCAL_MEETING_DATE,TRACK,RACE_NO,STATE_CODE,SELECTION_NAME,TAB_NUMBER'
    row = b'REMOVED,m,2020-01-10,Test,1,QLD,Example,1'

    def check(self,raw,**changes):
        from collections import Counter
        from hashlib import sha256
        from research.astra_extract import verified_month
        meta=dict(sha256=sha256(raw).hexdigest(),bytes=len(raw),rows=raw.count(b'\n'))
        meta.update(changes)
        stats=Counter()
        verified_month(raw,meta,2020,1,stats)
        return stats

    def test_header_and_endings(self):
        for sep in (b'\n',b'\r\n'):
            for end in (b'',sep):
                raw=sep.join([self.header,self.row,self.row])+end
                stats=self.check(raw)
                self.assertEqual(stats['manifest_lf_bytes'],2+bool(end))
                self.assertEqual(stats['parsed_anz_records'],2)

    def test_quote_blank_bom(self):
        raw=b'\xef\xbb\xbf'+self.header+b'\n\n'+self.row.replace(b'Example',b'"Ex,\nample"')+b'\n'
        stats=self.check(raw)
        self.assertEqual(stats['manifest_lf_bytes'],4)
        self.assertEqual(stats['parsed_anz_records'],1)

    def test_count_corruption_before_parser(self):
        raw=self.header+b'\n'+self.row+b'\n'
        with patch('research.astra_extract.csv.DictReader') as parser:
            for bad in [dict(rows=1),dict(rows=3),dict(rows=True),dict(bytes=1),dict(sha256='0'*64)]:
                with self.assertRaises(ValueError):
                    self.check(raw,**bad)
            parser.assert_not_called()

    def test_invalid_records(self):
        for bad in (b'',self.row+b',extra',self.row[:-2],b'"unclosed',self.row.replace(b'2020',b'2023')):
            with self.assertRaises(ValueError):
                self.check(self.header+b'\n'+bad)

    def test_duplicate_column(self):
        with self.assertRaisesRegex(ValueError,'input schema'):
            self.check(self.header+b',TRACK\n'+self.row+b',Test')
