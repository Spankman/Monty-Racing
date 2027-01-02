"""Side branch only: free ASX price feeds and entertainment news feeds."""
import json, time, urllib.request, news_ticker as n
def get(u, ua='BlinkieKodi/PersonalRSS'): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': ua}), timeout=12).read(3_000_000)
for s in ('%5EAXJO', '%5EAORD', 'AUDUSD=X', 'GC=F', 'BHP.AX', 'CBA.AX'):
    for ua in ('BlinkieKodi/PersonalRSS', 'Mozilla/5.0'):
        try:
            d = json.loads(get(f'https://query1.finance.yahoo.com/v8/finance/chart/{s}?range=5d&interval=1d', ua))['chart']['result'][0]; m = d['meta']
            print('RESULT', s, ua[:8], {k: m.get(k) for k in ('regularMarketPrice', 'chartPreviousClose', 'previousClose', 'regularMarketTime', 'currency', 'exchangeTimezoneName', 'marketState')}, d.get('timestamp'), d['indicators']['quote'][0].get('close'), (m.get('currentTradingPeriod') or {}).get('regular')); break
        except Exception as e: print('RESULT', s, ua[:8], getattr(e, 'code', type(e).__name__))
G = 'https://news.google.com/rss/search?q={}%20when:{}&hl=en-AU&gl=AU&ceid=AU:en'
for u in ('https://moxie.foxnews.com/google-publisher/entertainment.xml', 'https://www.gbnews.com/feeds/celebrity.rss', 'https://www.news.com.au/content-feeds/latest-news-entertainment/', 'https://www.dailymail.co.uk/tvshowbiz/index.rss', 'https://nypost.com/entertainment/feed/', 'https://tvtonight.com.au/feed', 'https://news.google.com/rss/headlines/section/topic/ENTERTAINMENT?hl=en-AU&gl=AU&ceid=AU:en', G.format('site:news.com.au/entertainment', '2d'),
          'https://www.marketindex.com.au/rss/asx200', 'https://www.abc.net.au/news/feed/51892/rss.xml', 'https://www.fool.com.au/feed/', G.format('%22ASX%20200%22', '3d'), G.format('site:theaustralian.com.au/business%20ASX', '4d')):
    try: print('RESULT', u, [(round((time.time() - w) / 3600), t) for w, t in n.entries(get(u), time.time(), 1e7)[:7]])
    except Exception as e: print('RESULT', u, getattr(e, 'code', type(e).__name__))
