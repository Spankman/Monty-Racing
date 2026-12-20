import unittest
from datetime import date
from research.astra_place_terms import three_terms


class Terms(unittest.TestCase):
    def setUp(self):
        self.args=(date(2021,1,1),date(2021,1,2),'1.1020',[1,2,3,4,5])
        self.u=dict(day='2021-01-01',id='1.1020',countryCode='AU',marketType='PLACE',
                    numberOfWinners=3,inPlay=False,pt=100,off=200,active=[1,2,3,4,5])

    def test_removal(self):
        self.assertTrue(three_terms(*self.args,[dict(self.u,pt=90,active=[1,2,3,4,5,6]),self.u]))

    def test_evidence(self):
        for change in (dict(id='1.1021'),dict(marketType='WIN'),dict(numberOfWinners=2),
                       dict(numberOfWinners=None),dict(pt=200),dict(inPlay=True),
                       dict(active=[1,2,3,4,4]),dict(result='excluded')):
            self.assertFalse(three_terms(*self.args,[dict(self.u,**change)]))
        self.assertFalse(three_terms(*self.args,[dict(self.u,pt=90,numberOfWinners=2),self.u]))

    def test_date(self):
        for target in (date(2021,1,1),date(2023,1,1),date(2025,1,1)):
            self.assertFalse(three_terms(self.args[0],target,*self.args[2:],[self.u]))
