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


def rss(title, pub, body):
    return (f'<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><item><title>{title}</title>'
            f'<pubDate>{pub}</pubDate><content:encoded><![CDATA[{body}]]></content:encoded></item></channel></rss>').encode()


class MoreTipsters(unittest.TestCase):
    def test_getyourtipsout_weekday_and_runner_lines(self):
        raw = rss('Thursday’s Australian Horse Racing Tips', 'Wed, 09 Dec 2026 18:59:37 +0000',
                  '<p>Kyneton Tips</p><p>6 Satoshi Race 8 07:30 Kyneton 7/1</p><p>4 Mayfair Race 4 04:44 Sunshine 7/4</p>')
        rows = tp.getyourtipsout(raw, 'x')
        self.assertEqual([(r['date'], r['meeting'], r['race'], r['number']) for r in rows],
                         [('2026-12-10', 'Kyneton', 8, 6), ('2026-12-10', 'Sunshine Coast', 4, 4)])

    def test_winform_dated_lines(self):
        raw = rss('SOME FOR TODAY', 'Thu, 03 Dec 2026 23:18:18 +0000',
                  '4/12/2026 2:28: Gatton 1 7 Montagnola HRCS 4/12/2026 6:45: Cranbourne 2 2 Ciphered BP1')
        self.assertEqual([(r['date'], r['meeting'], r['race'], r['number']) for r in tp.winform(raw, 'x')],
                         [('2026-12-04', 'Gatton', 1, 7), ('2026-12-04', 'Cranbourne', 2, 2)])

    def test_betdeluxe_title_date_aliases_and_doubled_names(self):
        raw = rss('Saturday Best Tips &amp; Previews, December 12th', 'Thu, 10 Dec 2026 22:11:00 +0000',
                  'Bet Now: The Ingham Pakenham Race 8 #2 General Salute General Salute comes in. '
                  'Rosehill Gardens Race 8 #1 Ladies Pro Ladies Pro. Sunshine Coast Race 3 #4 Quick One')
        rows = tp.betdeluxe(raw, 'x')
        self.assertEqual([(r['date'], r['meeting'], r['race'], r['number']) for r in rows],
                         [('2026-12-12', 'Pakenham', 8, 2), ('2026-12-12', 'Rosehill', 8, 1),
                          ('2026-12-12', 'Sunshine Coast', 3, 4)])
        self.assertEqual(rows[1]['horse'], 'Ladies Pro')


class OfficialAndBYB(unittest.TestCase):
    def test_racingnsw_top_pick_per_race_and_weekday_date(self):
        raw = rss("John Schell's Selections For Scone Races (Tuesday)", 'Mon, 14 Dec 2026 06:00:58 +0000',
                  'Tips by John Schell Race 1 - 1:50PM EMIRATES PARK BM58 (1700M) 6. PEPPERINA ($3.50 favourite on TAB) hit '
                  'the line. 4. Pappiana ($5.50) also. How to play it: Pepperina to WIN Race 2 - 2:25PM MAIDEN (1200M) '
                  '4. FLAUNTER ($4.20) has had five starts. 2. Zecchini ($3.20 fav). BEST BETS RACE 1 - 6. PEPPERINA ($3.50)')
        rows = tp.racingnsw(raw, 'x')
        self.assertEqual([(r['source'], r['date'], r['meeting'], r['race'], r['number']) for r in rows],
                         [('racingnsw:john-schell', '2026-12-15', 'Scone', 1, 6),
                          ('racingnsw:john-schell', '2026-12-15', 'Scone', 2, 4)])

    def test_racingnsw_news_items_ignored(self):
        raw = rss('Armidale Races Today - Postponed', 'Sun, 13 Dec 2026 22:15:25 +0000', 'Race 1 - 1:50PM 3. NOPE ($2)')
        self.assertEqual(tp.racingnsw(raw, 'x'), [])

    def test_beforeyoubet_table_rows_with_header_word(self):
        raw = rss('Horse Racing Tips: Wednesday December 9th 2026', 'Tue, 08 Dec 2026 05:03:51 +0000',
                  'Race Best Bet Odds Ipswich R5 (6) Ancestral – Win $3.80 (1.5u) Sandown-Lakeside R3 (4) Dubai Affair – Win $2.30')
        self.assertEqual([(r['date'], r['meeting'], r['race'], r['number']) for r in tp.beforeyoubet(raw, 'x')],
                         [('2026-12-09', 'Ipswich', 5, 6), ('2026-12-09', 'Sandown', 3, 4)])


class ArticleFeedTests(unittest.TestCase):
    def test_explicit_pick_requires_active_matching_name_number_and_clock(self):
        published = 'Tue, 22 Dec 2026 05:25:13 +0000'
        body = '<h3>Race 2</h3><p>Other Example ran well.</p><p>Suggested Bet – Synthetic Runner WIN</p>'
        rows = tp.parse_article_feed(rss('Paper Tipster’s Wednesday Sample Hill Preview', published, body),
                                     'tabtouch', '2026-12-23T00:00:00+00:00')
        self.assertEqual(len(rows), 1)
        runners = [dict(number=4, horse='Synthetic Runner'), dict(number=7, horse='Other Example')]
        race = dict(meeting='Sample Hill', race='2', scheduled_start='2026-12-23T03:00:00+00:00',
                    models={'V6': {'ranked_runners': runners}})
        forecast = dict(date='2026-12-23', captured_at='2026-12-23T01:00:00+00:00', races=[race])
        self.assertEqual(tp.bind_article_rows(rows, forecast)[0]['number'], 4)
        self.assertEqual(tp.bind_article_rows([dict(rows[0], number=7)], forecast), [])
        self.assertEqual(tp.bind_article_rows([dict(rows[0], captured_at=forecast['captured_at'])], forecast), [])
        runners[0]['scratched'] = True
        self.assertEqual(tp.bind_article_rows(rows, forecast), [])
        self.assertEqual(tp.parse_article_feed(rss('Paper Tipster’s Wednesday Sample Hill Preview',
                                                    published, body.split('<p>Suggested')[0]),
                                              'tabtouch', '2026-12-23T00:00:00+00:00'), [])
