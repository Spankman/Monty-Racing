import gzip
import json
import unittest

from operations import tip_feeds_parse as tp

JHR = b'''<rss><channel>
<item><title>Terang Horse Racing Tips and Best Bets &#8211; Tuesday 15/12/2026</title>
<pubDate>Mon, 14 Dec 2026 07:04:41 +0000</pubDate>
<description>&lt;p&gt;Race One: 8 Victorious Dream Race Two: 11 Orchid Sky Race Three: 14 Victimised BEST BET: Race Three Number 14 Victimised NEXT BEST:... &lt;a&gt;Read More&lt;/a&gt;</description></item>
<item><title>Nowra Cup day Horse Racing Tips and Best Bets &#8211; Nowra races Sunday 13/12/2026</title>
<pubDate>Sat, 12 Dec 2026 07:00:00 +0000</pubDate><description>Race One: 3 Alpha Race Two: 5 Beta...</description></item>
<item><title>Hong Kong International Raceday Horse Racing Tips and Best Bets &#8211; Sha Tin races Sunday 13/12/2026</title>
<pubDate>Sat, 12 Dec 2026 07:00:00 +0000</pubDate><description>Race One: 1 Foreign</description></item>
<item><title>Trainer news</title><pubDate>Sat, 12 Dec 2026 07:00:00 +0000</pubDate><description>Race One: 9 Nope</description></item>
</channel></rss>'''
BETFAIR = json.dumps({'meetings': [{'name': 'ORANGE', 'races': [{'number': 1, 'runners': [
    {'name': '1. Call The Option', 'ratedPrice': 2.17}, {'name': '2. Comradeship', 'ratedPrice': 2.97}]}]}]}).encode()


class Parse(unittest.TestCase):
    def rows(self):
        return tp.parse_capture({'justhorseracing.xml.gz': gzip.compress(JHR), 'justhorseracing-tips.xml.gz': gzip.compress(JHR),
                                 'betfair-hub-2026-12-14.json.gz': gzip.compress(BETFAIR)}, '2026-12-14T00:00:00+00:00')

    def test_jhr_one_tip_per_race_with_publication_time(self):
        jhr = [r for r in tp.dedupe(self.rows()) if r['source'] == 'justhorseracing']
        self.assertEqual([(r['meeting'], r['date'], r['race'], r['number'], r['horse']) for r in jhr if r['meeting'] == 'Terang'],
                         [('Terang', '2026-12-15', 1, 8, 'Victorious Dream'), ('Terang', '2026-12-15', 2, 11, 'Orchid Sky'),
                          ('Terang', '2026-12-15', 3, 14, 'Victimised')])
        self.assertEqual({r['meeting'] for r in jhr}, {'Terang', 'Nowra'})   # Hong Kong and news items ignored
        self.assertTrue(all(r['published_at'].startswith('2026-12-1') for r in jhr))

    def test_betfair_top_rated_runner_is_its_tip(self):
        bf = [r for r in self.rows() if r['source'] == 'betfair-hub']
        self.assertEqual([(r['meeting'], r['race'], r['number']) for r in bf], [('Orange', 1, 1)])

    def test_counts_and_late_tips_dropped(self):
        rows = self.rows()
        self.assertEqual(dict(tp.counts(rows)[('2026-12-15', 'Terang', 1)]), {8: 1})   # duplicate feeds counted once
        late = {('2026-12-15', 'terang', 1): '2026-12-14T07:00:00+00:00'}           # published 07:04, race at 07:00
        self.assertNotIn(('2026-12-15', 'Terang', 1), tp.counts(rows, late))
        out = tp.blend_rows(rows, {('2026-12-15', 'terang', 2): '2026-12-15T03:00:00+00:00'})
        self.assertEqual(out, [dict(meeting='Terang', race='2', number='11', expert_score=1.0, source='justhorseracing',
                                    captured_at='2026-12-14T07:04:41+00:00', race_off_at='2026-12-15T03:00:00+00:00')])


if __name__ == '__main__':
    unittest.main()
