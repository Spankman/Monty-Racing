import unittest
from research.pace_fields_pdf_probe import blocks,exact_name_prefix

class PdfFieldsTests(unittest.TestCase):
    def test_complete_sequence_and_bibs(self):
        text='\n'.join(f'{i} SAMPLE RACE\n1000 metres $50000 11:38AM\n01 Alpha(Trainer)\n02 Bravo (NZ)(Trainer)\n10 Charlie(Trainer)' for i in range(1,10))
        items=blocks(text)
        self.assertEqual(len(items),9)
        self.assertEqual(set(items[1]),{1,2,10})
        self.assertTrue(exact_name_prefix(items[1][2],'bravo'))
        self.assertFalse(exact_name_prefix(items[1][2],'brav'))
        self.assertEqual(blocks(text.replace('9 SAMPLE RACE','8 SAMPLE RACE')), {})
