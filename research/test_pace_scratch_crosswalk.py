import unittest
from research.pace_scratch_crosswalk import compare

class ScratchCrosswalkTests(unittest.TestCase):
    def test_only_official_extras(self):
        a={1:'a',2:'b',3:'c'}
        scratches={4:'d',5:'e'}
        self.assertTrue(compare(a,scratches,{**a,4:'d'}))
        self.assertTrue(compare(a,scratches,a))
        self.assertFalse(compare(a,scratches,{**a,6:'f'}))
        self.assertFalse(compare(a,scratches,{**a,4:'wrong'}))
        self.assertFalse(compare(a,scratches,{1:'a',2:'b',4:'d'}))
        self.assertFalse(compare(a,{1:'a'},{**a}))
