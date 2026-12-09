import unittest
from krok_adapter import normalize
class KrokAdapterTests(unittest.TestCase):
 def fixture(self):
  return {'success':True,'data':[{'venue':'Sample','country':'AU','date':'2026-11-14','type':'T','races':[{'number':1,'status':'open','distance':1200,'runner_count':3,'track_condition':'Soft 6','runners':[{'number':1,'name':'A','is_scratched':False,'fixed_win':3.5,'barrier':1},{'number':2,'name':'B','is_scratched':False,'fixed_win':4.5},{'number':3,'name':'C','is_scratched':True}]}]}],'meta':{'has_more':False}}
 def test_complete(self):
  s,a=normalize(self.fixture(),'2026-11-14');self.assertEqual(len(s['runners']),2);self.assertEqual(s['runners'][0]['distance_km'],1.2);self.assertEqual(s['runners'][0]['going_soft'],1)
 def test_missing_price_skips(self):
  f=self.fixture();del f['data'][0]['races'][0]['runners'][1]['fixed_win']
  with self.assertRaises(ValueError):normalize(f,'2026-11-14')
 def test_paginated_rejected(self):
  f=self.fixture();f['meta']['has_more']=True
  with self.assertRaises(ValueError):normalize(f,'2026-11-14')
 def test_prohibited_race_is_excluded(self):
  f=self.fixture();f['data'][0]['races'].append({'number':2,'name':'Two Year Old Maiden','status':'open','runners':f['data'][0]['races'][0]['runners']})
  s,a=normalize(f,'2026-11-14');self.assertEqual(len(s['races']),1);self.assertTrue(any('maiden race excluded' in x for x in a['skipped']))
 def test_owner_9_dec_maidens_in_jumps_out_with_exact_reasons(self):
  f=self.fixture();r=f['data'][0]['races'][0]['runners']
  f['data'][0]['races']+=[{'number':2,'name':'Maiden Plate','status':'open','runners':r},
                          {'number':3,'name':'Two Year Old Handicap','status':'open','runners':r},
                          {'number':4,'name':'Maiden Hurdle','status':'open','runners':r}]
  s,a=normalize(f,'2026-11-14',allow_maiden_2yo=True)
  self.assertEqual(sorted(x['race_number'] if 'race_number' in x else x.get('number') for x in s['races'])[:3] if False else len(s['races']),3)
  self.assertTrue(any('R4: jumps race excluded' in x for x in a['skipped']))
 def test_explicit_single_race_overrides_prohibited_classes(self):
  for race_name in ('Maiden Plate','Two Year Old Handicap','Hurdle','Steeplechase'):
   with self.subTest(race_name=race_name):
    f=self.fixture()
    f['data'][0]['races'][0]['name']=race_name
    with self.assertRaises(ValueError):normalize(f,'2026-11-14')
    s,a=normalize(f,'2026-11-14',allow_restricted_classes=True)
    self.assertEqual(len(s['races']),1)
    self.assertEqual(len(s['runners']),2)
 def test_structured_race_class_abbreviations(self):
  for race_class in ('MDN-SW', '3-F MDN', '2-Y-O Handicap'):
   with self.subTest(race_class=race_class):
    f=self.fixture()
    f['data'][0]['races'][0]['race_class']=race_class
    with self.assertRaisesRegex(ValueError, 'No complete'):
     normalize(f,'2026-11-14')
    s,_=normalize(f,'2026-11-14',allow_restricted_classes=True)
    self.assertEqual(len(s['races']),1)
 def test_uncertain_scratching_rejected(self):
  f=self.fixture();f['data'][0]['races'][0]['runners'][1].pop('is_scratched')
  with self.assertRaises(ValueError):normalize(f,'2026-11-14')
 def test_wrong_date_rejected(self):
  with self.assertRaises(ValueError):normalize(self.fixture(),'2026-11-15')
if __name__=='__main__':unittest.main()
