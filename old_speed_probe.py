"""Side branch only: which right-leaning outlets have a working world news feed."""
import time, news_ticker as n
G = 'https://news.google.com/rss/search?q={}%20when:1d&hl=en-AU&gl=AU&ceid=AU:en'
for u in ('https://moxie.foxnews.com/google-publisher/world.xml', 'https://nypost.com/world-news/feed/', 'https://nypost.com/tag/world-news/feed/', 'https://www.telegraph.co.uk/world-news/rss.xml', 'https://www.telegraph.co.uk/rss.xml', 'https://www.gbnews.com/feeds/news/world.rss', 'https://www.gbnews.com/feeds/world.rss',
          'https://www.dailymail.co.uk/news/worldnews/index.rss', 'https://www.washingtontimes.com/rss/headlines/news/world/', 'https://www.skynews.com.au/world-news/rss', 'https://www.theaustralian.com.au/feed', 'https://www.spectator.com.au/feed/', G.format('site:skynews.com.au/world-news'), G.format('site:skynews.com.au%20world'), G.format('site:theaustralian.com.au/world')):
    try: print('RESULT', u, [(round((time.time() - w) / 3600), t) for w, t in n.entries(n.fetch(u), time.time(), 1e7)[:6]])
    except Exception as e: print('RESULT', u, getattr(e, 'code', type(e).__name__))
