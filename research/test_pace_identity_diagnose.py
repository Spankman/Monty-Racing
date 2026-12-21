import unittest
import xml.etree.ElementTree as ET
from research.pace_identity_diagnose import source_name,suffix

class Diagnostics(unittest.TestCase):
    def test_country_and_bib(self):
        h=ET.fromstring('<HorseSummary Bib="7" Name="7. SAMPLE (NZ)"/>')
        self.assertEqual(source_name(h),'sample')
        h=ET.fromstring('<HorseSummary Bib="1" Name="7. SAMPLE (NZ)"/>')
        self.assertEqual(source_name(h),'7. sample')
        self.assertEqual(suffix('Horse (OTHER)'),'horse (other)')
