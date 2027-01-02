"""Side branch only: which right-leaning Australian outlets have a working news feed."""
import time, urllib.request, news_ticker as n
G = 'https://news.google.com/rss/search?q={}%20when:1d&hl=en-AU&gl=AU&ceid=AU:en'
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 BlinkieKodi/PersonalRSS'}), timeout=12).read(3_000_000)
for u in ('https://www.2gb.com/feed/', 'https://www.2gb.com/news/feed/', 'https://www.2gb.com/category/news/feed/', 'https://www.4bc.com.au/feed/', 'https://www.4bc.com.au/news/feed/', 'https://www.skynews.com.au/rss', 'https://www.skynews.com.au/feed', 'https://www.news.com.au/content-feeds/latest-news-national/', 'https://www.dailytelegraph.com.au/news/national/rss', 'https://www.couriermail.com.au/news/queensland/rss', 'https://www.couriermail.com.au/rss', 'https://www.dailymail.co.uk/auhome/index.rss', 'https://www.dailymail.co.uk/news/australia/index.rss',
          G.format('site:2gb.com'), G.format('site:4bc.com.au'), G.format('site:skynews.com.au'), G.format('source:%22Sky%20News%20Australia%22'), G.format('%22Sky%20News%20Australia%22'), G.format('site:theaustralian.com.au/nation'), G.format('site:couriermail.com.au/news/queensland')):
    try: print('RESULT', u, [(round((time.time() - w) / 3600), t) for w, t in n.entries(get(u), time.time(), 1e7)[:7]])
    except Exception as e: print('RESULT', u, getattr(e, 'code', type(e).__name__))
