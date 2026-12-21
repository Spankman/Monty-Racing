import unittest
from datetime import date
from research.pace_position_nearby import nearby_history
from research.pace_roster_probe import xml, positive_id, canonical


class NearbyTests(unittest.TestCase):
    def test_distance_tolerance(self):
        prior=[(date(2022,12,30),100,0.2),(date(2022,12,31),250,0.8)]
        self.assertEqual(nearby_history(prior,200,50),(0.8,1))
        p,n=nearby_history(prior,200,100)
        self.assertEqual(n,2)
        self.assertAlmostEqual(p,0.6)

    def test_roster_response_guard(self):
        self.assertIsNone(xml(b'<!DOCTYPE x><Horses/>','Horses'))
        self.assertIsNone(xml(b'<Results/>','Horses'))
        root=xml(b'<string>&lt;Horses&gt;&lt;Horse Id="42"/&gt;&lt;/Horses&gt;</string>','Horses')
        self.assertEqual(positive_id(root.find('Horse')),'42')
        self.assertEqual(canonical('Sunshine_Coast'),'sunshine coast')
