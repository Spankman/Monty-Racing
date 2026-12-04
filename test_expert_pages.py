import unittest
from unittest.mock import patch

from operations import acquire_expert_pages as ex


class ExpertPages(unittest.TestCase):
    def test_index_and_course_pages_saved_with_manifest(self):
        index = b'<a href="/betting-tips/Horse_Racing/AUS/Randwick/2">R</a><a href="/betting-tips/Horse_Racing/UK/Ascot/2">A</a>'
        calls = []
        def fetch(url):
            calls.append(url)
            return (200, index) if url == ex.INDEX else (200, b'<html>tips</html>')
        with patch.object(ex.time, 'sleep'):
            files, items = ex.capture(fetch=fetch)
        self.assertEqual(len(calls), 2)                     # index + Randwick only (no UK)
        self.assertEqual(sum(n.endswith('.html.gz') for n in files), 2)
        self.assertTrue(any(n.endswith('manifest.json') for n in files))


if __name__ == '__main__':
    unittest.main()
