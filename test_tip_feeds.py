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
