import io
import json
import unittest
import zipfile
from research.astra_rank_schema import structure,archive


class TagTests(unittest.TestCase):
    def test_values_do_not_matter(self):
        x=b'<Race><Horse id="secret"><Split><Rank>1</Rank><Time>7</Time></Split></Horse></Race>'
        counts=structure(x)
        self.assertEqual(counts,structure(x.replace(b'1',b'99').replace(b'secret',b'other')))
        self.assertEqual(counts['under_section'],1)
        self.assertEqual(counts['sibling_timing'],1)
        self.assertNotIn('secret',json.dumps(counts))

    def test_namespaces(self):
        counts=structure(b'<a:Result xmlns:a="urn:demo"><a:Rank/><a:Rank/></a:Result>')
        self.assertEqual(counts['under_finish'],2)
        self.assertEqual(counts['rank_parents'],1)
        self.assertEqual(counts['under_section'],0)

    def test_entity(self):
        with self.assertRaises(ValueError):
            structure(b'<!DOCTYPE data [<!ENTITY test "hidden">]><data>&test;</data>')

    def test_partial_archive(self):
        f=io.BytesIO()
        with zipfile.ZipFile(f,'w') as z:
            z.writestr('anon.xml','<PrivateKey><Rank>abc</Rank></PrivateKey>')
            z.writestr('bad.xml','<Runner><Rank>2</Rank>')
        counts=archive(f.getvalue())
        self.assertEqual(counts['xml_rejected'],1)
        self.assertEqual(counts['rank_nodes'],1)
        self.assertEqual(counts['path_other'],1)
        self.assertNotIn('private',json.dumps(counts))
