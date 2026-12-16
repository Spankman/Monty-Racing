import gzip
import unittest
from datetime import date

from research import rq_sectionals as rs

INDEX = '''<a href="/RacingFile.ashx?path=/Sectional/20231008_Ipswich_T.csv">csv</a>
<a href="/RacingFile.ashx?path=/Sectional/20231008_Ipswich_T.zip">zip</a>
<a href="/RacingFile.ashx?path=/Sectional/20231008_Ipswich_T.pdf">pdf</a>
<a href="/RacingFile.ashx?path=/Sectional/20221105_Doomben_T.pdf">pdf</a>
<a href="/RacingFile.ashx?path=/Sectional/20241008_IPS_G.pdf">greyhounds</a>
<a href="/RacingFile.ashx?path=/ThoroughbredPositionMap/20250301_Eagle_Farm_T_PM.pdf">map</a>
<a href="/RacingFile.ashx?path=/Sectional/20250301_Eagle_Farm_T.csv">csv</a>'''


class FakeHTTP:
    def __init__(self, robots='User-agent: *\nDisallow: /secret/\n', fail=()):
        self.robots, self.fail, self.calls = robots, set(fail), []

    def get(self, path):
        self.calls.append(path)
        if path == rs.INDEX:
            return 200, INDEX.encode()
        if any(f in path for f in self.fail):
            return 404, b''
        return 200, b'data:' + path.encode()


class Sectionals(unittest.TestCase):
    def test_index_links_thoroughbreds_only(self):
        links = rs.index_links(INDEX)
        self.assertEqual(set(links), {('2023-10-08', 'Ipswich'), ('2022-11-05', 'Doomben'), ('2025-03-01', 'Eagle_Farm')})
        self.assertEqual(set(links[('2023-10-08', 'Ipswich')]), {'csv', 'zip', 'pdf'})
        self.assertIn('map', links[('2025-03-01', 'Eagle_Farm')])

    def test_wanted_prefers_csv_zip_then_pdf(self):
        self.assertEqual(rs.wanted({'csv': 1, 'zip': 1, 'pdf': 1}), ['csv', 'zip'])
        self.assertEqual(rs.wanted({'pdf': 1}), ['pdf'])
        self.assertEqual(rs.wanted({'csv': 1, 'map': 1}), ['csv', 'map'])

    def test_collect_range_state_and_resume(self):
        saved, state = [], {}
        cov = rs.collect(date(2023, 1, 1), date(2025, 12, 31), http=FakeHTTP(), state=state,
                         save=saved.append, limit=50)
        self.assertEqual(cov['meetings'], 2)               # Doomben 2022 is outside the range
        self.assertEqual(state['2023-10-08/Ipswich']['status'], 'stored')
        self.assertEqual(set(state['2023-10-08/Ipswich']['files']), {'csv', 'zip'})
        names = {n for files in saved for n in files}
        self.assertIn('raw/rq-sectionals/2025-03-01/Eagle_Farm_PM.pdf.gz', names)
        raw = [f for files in saved for n, f in files.items() if n.endswith('Ipswich.csv.gz')][0]
        self.assertTrue(gzip.decompress(raw).startswith(b'data:'))
        http = FakeHTTP()
        rs.collect(date(2023, 1, 1), date(2025, 12, 31), http=http, state=state, save=saved.append, limit=50)
        self.assertEqual(http.calls, [rs.INDEX])           # nothing fetched twice

    def test_limit_and_failures(self):
        state = {}
        rs.collect(date(2022, 1, 1), date(2025, 12, 31), http=FakeHTTP(fail=('Eagle_Farm_T.csv',)), state=state,
                   save=lambda f: None, limit=50)
        self.assertEqual(state['2025-03-01/Eagle_Farm']['status'], 'partial')
        state = {}
        rs.collect(date(2022, 1, 1), date(2025, 12, 31), http=FakeHTTP(), state=state, save=lambda f: None, limit=1)
        self.assertEqual(sum(len(v['files']) for k, v in state.items() if not k.startswith('_')), 1)

    def test_robots_decisions(self):
        self.assertTrue(rs.robots_allowed('User-agent: *\nDisallow: /secret/\n', '/RacingFile.ashx?path=/Sectional/x.csv'))
        self.assertFalse(rs.robots_allowed('User-agent: *\nDisallow: /RacingFile.ashx\n', '/RacingFile.ashx?path=/Sectional/x.csv'))


if __name__ == '__main__':
    unittest.main()
