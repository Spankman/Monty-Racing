"""Save timestamped copies of published tip RSS feeds and Betfair's free hub ratings to the private archive.

Owner 14 Dec 2026 22:32 (Y): expert tips as a simple form factor, from sources that need no permission:
publicly published RSS feeds (made for software to read) and Betfair's Data Scientists' ratings, which Betfair
offers as free CSV/JSON downloads with published automation tutorials. Only the feed documents themselves are
fetched, never the linked article pages. Private research copies; not redistributed. Each copy keeps the
fetch time, and every feed item keeps its own pubDate, so a tip only counts if it was published before the race.
"""
import gzip
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

BRANCH = 'expert-research'
AGENT = 'MontyRacing-personal-research/1.0 (non-commercial; RSS reader)'
FEEDS = {
    'justhorseracing': 'https://www.justhorseracing.com.au/feed',
    'justhorseracing-tips': 'https://www.justhorseracing.com.au/category/tips/feed',
    'races-com-au': 'https://races.com.au/feed',
    'tabtouch-blog': 'https://blog.tabtouch.com.au/feed',
    # Owner 14 Dec 22:55: "find more tipsters". Published feeds only; a dead or empty feed is just recorded.
    'tabtouch-races': 'https://blog.tabtouch.com.au/category/races/feed/',
    'gobet-tips': 'https://www.gobet.com.au/horse-racing-tips/feed/',
    'kruzey': 'https://www.kruzey.com.au/feed/',
    'kruzey-tips': 'https://www.kruzey.com.au/horse-racing-tips/feed/',
    'eliteracing': 'https://www.eliteracing.com.au/feed/',
    'horsebetting': 'https://www.horsebetting.com.au/category/news/feed/',
    'ozrace': 'https://www.ozrace.com.au/category/metro/feed/',
    'topracingtips': 'https://www.topracingtips.com.au/feed/',
    'getyourtipsout': 'https://www.getyourtipsout.co.uk/feed/',
    'racingbase': 'https://www.racingbase.com.au/feed/',
    'beforeyoubet': 'https://www.beforeyoubet.com.au/horse-racing-tips/feed/',
    'sportsnews': 'https://www.sportsnews.com.au/category/horse-racing/feed/',   # offered as a free-to-use feed
    'heraldsun': 'https://www.heraldsun.com.au/sport/horse-racing/feed',
    'dailytelegraph': 'https://www.dailytelegraph.com.au/sport/horse-racing/feed',
    'couriermail': 'https://www.couriermail.com.au/sport/horse-racing/feed',
    'adelaidenow': 'https://www.adelaidenow.com.au/sport/horse-racing/feed',
    # Owner 14 Dec 22:58: "see if you can double what we've got".
    'justracing': 'https://www.justracing.com.au/feed',
    'justracing-tips': 'https://www.justracing.com.au/horse-racing/tips/feed',
    'ptptips': 'https://www.ptptips.com.au/feed/',
    'betdeluxe-tips': 'https://tips.betdeluxe.com.au/feed',
    'gobet-blog': 'https://www.gobet.com.au/feed/',
    'topracingtips-feedburner': 'https://feeds.feedburner.com/topracingtips/HSq7j9l5TPx',
    'freehorseracingtipsaustralia': 'https://www.freehorseracingtipsaustralia.com/feed/',
    'thelegup': 'https://thelegupaustralia.com/feed/',
    'winform': 'https://horseracingaustralia.info/feed/',
    'horseracing-com-au': 'https://horseracing.com.au/category/news/feed',
    'palmerbet-blog': 'https://www.palmerbet.com/blog/feed/',
    'bettingsite': 'https://www.bettingsite.com.au/feed/',
    'thegreattipoff': 'https://thegreattipoff.com/feed',
    'racenet': 'https://www.racenet.com.au/feed',
    'punters': 'https://www.punters.com.au/feed/',
    'sportfm': 'https://www.sportfm.com.au/blog-feed.xml',
    '7news': 'https://7news.com.au/sport/horse-racing/feed',
    'thewest': 'https://thewest.com.au/sport/horse-racing/feed',
    'theaustralian': 'https://www.theaustralian.com.au/sport/horse-racing/feed',
    'getyourtipsout-aus': 'https://www.getyourtipsout.co.uk/category/horse-racing-tips/australian-horse-racing-tips/feed/',
    # Owner 14 Dec 23:30: keep going. Standard feed addresses for sites that publish tips but list no feed.
    'beforeyoubet-term': 'https://www.beforeyoubet.com.au/taxonomy/term/4/feed',      # Drupal tips category
    'beforeyoubet-rss': 'https://www.beforeyoubet.com.au/rss.xml',                     # Drupal site feed
    'racingnsw-rss': 'https://www.racingnsw.com.au/rss',                               # John Schell / Neil Evans tips
    'racingnsw-feed': 'https://www.racingnsw.com.au/news/feed',
    'racingnsw-xml': 'https://www.racingnsw.com.au/rss.xml',
    # SEN / RSN carry Racing SA's and Tasracing's official best bets and Racing & Sports' country expert tips.
    'sen-rss': 'https://www.sen.com.au/rss',
    'sen-news-rss': 'https://www.sen.com.au/news/rss.xml',
    'rsn-rss': 'https://rsn.net.au/rss',
    'rsn-news-rss': 'https://rsn.net.au/news/rss.xml',
    # Owner 23 Dec: SEN Expert Racing Tips page (race, number, horse, tipster, price). Terms checked 23 Dec: no
    # robots.txt, T&Cs cover competitions only. Read once per capture; private research; not republished.
    'sen-tips': 'https://www.sen.com.au/tips',
}
CHECKED_PAGES = {'https://www.sen.com.au/tips'}     # pages (not feeds) allowed only after a robots/terms check


BETFAIR_HUB = ('https://betfair-data-supplier-prod.herokuapp.com/api/widgets/kash-ratings-model/datasets'
               '?date={date}&presenter=RatingsPresenter&json=true')


def get(url):
    request = urllib.request.Request(url, headers={'User-Agent': AGENT,
                                                   'Accept': 'application/rss+xml, application/xml, application/json, */*'})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, b''
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, b''


def targets(now):
    """Every feed, plus Betfair ratings for today and tomorrow (Brisbane dates)."""
    local = now.astimezone(ZoneInfo('Australia/Brisbane')).date()
    out = dict(FEEDS)
    for day in (local, local + timedelta(days=1)):
        out[f'betfair-hub-{day}'] = BETFAIR_HUB.format(date=day)
    return out


def capture(fetch=get, now=None, delay=2.0):
    now = now or datetime.now(timezone.utc)
    stamp = now.strftime('%Y%m%dT%H%M%SZ')
    prefix = f'feeds/{now:%Y-%m-%d}/{stamp}/'
    files, items = {}, []
    for index, (name, url) in enumerate(targets(now).items()):
        if index:
            time.sleep(delay)
        code, body = fetch(url)
        fetched = datetime.now(timezone.utc)
        if code == 200 and body:
            files[prefix + name + ('.json.gz' if name.startswith('betfair') else '.xml.gz')] = gzip.compress(body, mtime=0)
        items.append(dict(name=name, url=url, http=code, bytes=len(body),
                          sha256=hashlib.sha256(body).hexdigest(), fetched_at=fetched.isoformat()))
    try:   # owner 14 Dec: one row per tip, ready to count (never blocks the raw capture)
        from operations.tip_feeds_parse import article_candidates, dedupe, parse_capture
        raw = {name[len(prefix):]: blob for name, blob in files.items()}
        files[prefix + 'tips.json'] = json.dumps(dict(schema='monty.tip-rows.v1', captured_at=now.isoformat(),
                                                      rows=dedupe(parse_capture(raw, now.isoformat())),
                                                      article_candidates=article_candidates(raw, now.isoformat(),
                                                          {i['name']: i['fetched_at'] for i in items})),
                                                 indent=1).encode()
    except Exception as error:
        items.append(dict(name='parse', error=type(error).__name__))
    files[prefix + 'manifest.json'] = json.dumps(dict(
        schema='monty.tip-feeds-capture.v1', captured_at=now.isoformat(),
        basis='Published RSS feeds, Betfair hub free ratings and terms-checked tip pages (CHECKED_PAGES); private research.',
        items=items), indent=1).encode()
    return files, items


def main():
    files, items = capture()
    import operations.acquire_rq_form as rq
    rq.BRANCH = BRANCH
    rq.commit(files, 'Tip feeds capture [skip ci]', os.environ['MONTY_PRIVATE_RESULTS_TOKEN'])
    print(json.dumps(dict(sources=len(items), saved=len(files) - 1,
                          status={i['name']: i['http'] for i in items})))
    return 0


if __name__ == '__main__':
    sys.exit(main())
