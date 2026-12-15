from datetime import date
from copy import deepcopy
import unittest

from research.form_blend_dataset import (History, Priors, admit, assemble, day_rows,
                                         locked_inputs, race_join, race_key)


def fixture(day, venue='Randwick', race_no=1, names=('One','Two','Three','Four','Five'), country='AU'):
    key = race_key(day, venue, race_no, country)
    market = dict(key=key, market_id=str(race_no), state='NSW' if country == 'AU' else 'NZ',
                  distance=1200, runners=[])
    source = dict(race_class='BM 64', runners=[])
    for i, name in enumerate(names, 1):
        market['runners'].append(dict(selection_id=str(i), tab=i, name=name.lower(),
            market_pct=110, odds=5+i/10, win=i == 1, place=i <= 3))
        source['runners'].append(dict(tab_number=i, name=name, trainer='Trainer', jockey='Rider',
                                     weight=55+i, finish_position=i))
    return market, source


class DatasetTest(unittest.TestCase):
    def test_80_percent_exact_tab_and_name_and_complete_prices(self):
        market, source = fixture(date(2021,1,1))
        source['runners'][1]['name'] = 'Wrong'
        market_rows = market['runners']
        rows, n = admit(market_rows, source['runners'])
        self.assertEqual(n,4)
        self.assertAlmostEqual(sum(r['market_probability'] for r in rows),1)
        self.assertIsNone(rows[1]['krok'])
        worse = deepcopy(source['runners'])
        worse[2]['tab_number']=9
        self.assertIsNone(admit(market_rows,worse))
        self.assertIsNone(admit([dict(market_rows[0],odds=None),*market_rows[1:]], source['runners']))
        self.assertIsNone(admit([dict(market_rows[0],market_pct=125.01),*market_rows[1:]],source['runners']))
        conflicting_tab = source['runners'] + [dict(tab_number=1,name='Other')]
        self.assertIsNone(race_join(conflicting_tab,market_rows)[0])

    def test_same_day_results_never_enter_features_or_priors(self):
        start = date(2021,1,1)
        priors = Priors()
        priors.frozen['jockey_win_rate'] = (.2, 10)
        priors.frozen['last3_win_rate'] = (.2, 10)
        h = History(priors)
        a, ka = fixture(start)
        b, kb = fixture(start, race_no=2, names=('Six','Seven','Eight','Nine','Ten'))
        races = list(assemble(start,[a,b],{a['key']:ka,b['key']:kb}))
        options=locked_inputs()
        rows = list(day_rows(races,h,options))
        self.assertTrue(all(r['factors']['jockey_win_rate'] is None for r in rows))
        self.assertTrue(all(r['factors']['last3_win_rate'] is None for r in rows))
        next_day = date(2021,1,2)
        c, kc = fixture(next_day)
        next_rows = list(day_rows(list(assemble(next_day,[c],{c['key']:kc})), h, options))
        self.assertAlmostEqual(next_rows[0]['factors']['jockey_win_rate'], .2)
        self.assertAlmostEqual(next_rows[0]['factors']['last3_win_rate'],3/11)
        self.assertEqual(next_rows[0]['factors']['days_since_last'],1)
        self.assertEqual(priors.frozen['last3_win_rate'],(.2,10))
        self.assertTrue(next_rows[0]['missing']['going_win_rate'])

    def test_collision_guard_separates_country_and_never_updates_ambiguous_horse(self):
        day = date(2021,1,1)
        a, ka = fixture(day)
        b, kb = fixture(day,race_no=2,names=('One','Six','Seven','Eight','Nine'))
        c, kc = fixture(day,venue='Trentham',country='NZ')
        races = list(assemble(day,[a,b,c],{a['key']:ka,b['key']:kb,c['key']:kc}))
        self.assertIsNone(races[0]['runners'][0]['horse'])
        self.assertIsNone(races[1]['runners'][0]['horse'])
        self.assertEqual(races[2]['runners'][0]['horse'],('one','NZ'))
        h = History(Priors())
        list(day_rows(races,h,locked_inputs()))
        self.assertNotIn(('one','AU'),h.runners)
        self.assertIn(('one','NZ'),h.runners)

    def test_lock_hashes_and_empirical_prior(self):
        self.assertIn('randwick',locked_inputs()['metro'])
        priors=Priors()
        for won in (True,True,False):
            priors.add('track','a',won)
        for won in (False,False,True):
            priors.add('track','b',won)
        priors.fit()
        self.assertIsNotNone(priors.rate('track',[True]))
        self.assertIsNone(priors.rate('track',[]))
