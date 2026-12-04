import unittest
from unittest.mock import patch

from operations import acquire_expert_pages as ex


class ExpertPages(unittest.TestCase):
    def test_index_and_course_pages_saved_with_manifest(self):
        index = b'<a href="/betting-tips/Horse_Racing/AUS/Randwick/2">R</a><a href="/betting-tips/Horse_Racing/UK/Ascot/2">A</a><a href="https://www.olbg.com/betting-tips/Horse_Racing/AUS/Eagle_Farm/2">E</a>'
        calls = []
        def fetch(url):
            calls.append(url)
            return (200, index) if url == ex.INDEX else (200, b'<html>tips</html>')
        with patch.object(ex.time, 'sleep'):
            files, items = ex.capture(fetch=fetch)
        self.assertEqual(len(calls), 3)                     # index + Randwick + Eagle Farm (absolute link), no UK
        self.assertEqual(sum(n.endswith('.html.gz') for n in files), 3)
        self.assertTrue(any(n.endswith('manifest.json') for n in files))


if __name__ == '__main__':
    unittest.main()
