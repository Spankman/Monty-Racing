import gzip
import json
import unittest
from datetime import datetime, timezone

from operations import acquire_tip_feeds as feeds


class TipFeeds(unittest.TestCase):
    def test_saves_each_source_with_timestamps_and_skips_failures(self):
        now = datetime(2026, 12, 14, 12, 40, tzinfo=timezone.utc)   # 22:40 Brisbane
        seen = []

        def fetch(url):
            seen.append(url)
            return (404, b'') if 'tabtouch' in url else (200, b'<rss/>')
        files, items = feeds.capture(fetch, now=now, delay=0)
        prefix = 'feeds/2026-12-14/20261214T124000Z/'
        self.assertEqual(gzip.decompress(files[prefix + 'justhorseracing.xml.gz']), b'<rss/>')
        self.assertNotIn(prefix + 'tabtouch-blog.xml.gz', files)
        self.assertIn(prefix + 'betfair-hub-2026-12-14.json.gz', files)
        self.assertIn(prefix + 'betfair-hub-2026-12-15.json.gz', files)
        manifest = json.loads(files[prefix + 'manifest.json'])
        self.assertTrue(all(i['fetched_at'] for i in manifest['items']))
        self.assertEqual({i['name']: i['http'] for i in items}['tabtouch-blog'], 404)

    def test_only_feed_documents_and_betfair_downloads_are_fetched(self):
        urls = feeds.targets(datetime(2026, 12, 14, tzinfo=timezone.utc)).values()
        pages = feeds.CHECKED_PAGES     # owner 23 Dec: named pages whose robots/terms were checked (see #260)
        self.assertTrue(all(u.rstrip('/').endswith(('/feed', '.xml', '/rss')) or 'feedburner.com' in u
                            or 'betfair-data-supplier' in u or u in pages for u in urls))
        self.assertEqual(pages, {'https://www.sen.com.au/tips'})


if __name__ == '__main__':
    unittest.main()


class SenTips(unittest.TestCase):
    """Owner 23 Dec: SEN Expert Racing Tips page (synthetic sample in the page's Next.js payload shape)."""

    def test_each_tipster_is_a_source_and_bad_rows_are_skipped(self):
        import json as _json
        from operations.tip_feeds_parse import sen_tips
        track = dict(trackName='Belmont', date='2026-12-23T00:00:00.000Z', type='Horse', races=[
            dict(raceRound='Race 5', startTime='2026-12-23T06:49:00.000Z', runnerName='3. Example One', tipster='Tip Ster', win=4.8),
            dict(raceRound='Race 5', startTime='2026-12-23T06:49:00.000Z', runnerName='3. Example One', tipster='Other Person', win=4.8),
            dict(raceRound='Race 8', runnerName='no number here', tipster='Tip Ster')])
        dogs = dict(trackName='Angle Park', date='2026-12-23T00:00:00.000Z', type='Greyhound', races=[
            dict(raceRound='Race 1', runnerName='1. Dog', tipster='X')])
        payload = '0:' + _json.dumps(dict(a=dict(track=track), b=dict(track=dogs)))
        page = ('<script>self.__next_f.push([1,' + _json.dumps(payload) + '])</script>').encode()
        rows = sen_tips(page, '2026-12-22T23:00:00+00:00')
        self.assertEqual([(r['meeting'], r['race'], r['number'], r['source']) for r in rows],
                         [('Belmont', 5, 3, 'sen:tip-ster'), ('Belmont', 5, 3, 'sen:other-person')])
        self.assertEqual(rows[0]['date'], '2026-12-23')
        self.assertEqual(rows[0]['published_at'], '2026-12-22T23:00:00+00:00')
