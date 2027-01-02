"""Side branch only: ABC local and boxing feeds, and one round of the ticker on public feeds."""
import time, news_ticker as n
for name, i in (('boxing', 2724), ('rockhampton', 15910), ('yeppoon', 18678), ('mount isa', 15188)):
    for u in (f'https://www.abc.net.au/news/feed/{i}/rss.xml',):
        try: print('RESULT', name, [(round((time.time() - w) / 86400, 1), t) for w, t in n.entries(n.fetch(u), time.time(), 1e9)[:5]])
        except Exception as e: print('RESULT', name, getattr(e, 'code', type(e).__name__))
for q in ('boxing%20Australia%20fight', '%22Nikita%20Tszyu%22%20OR%20%22Tim%20Tszyu%22%20OR%20%22Jai%20Opetaia%22'):
    try: print('RESULT google', q, [t for w, t in n.entries(n.fetch(f'https://news.google.com/rss/search?q={q}%20when:7d&hl=en-AU&gl=AU&ceid=AU:en'), time.time(), 7 * 86400)[:6]])
    except Exception as e: print('RESULT google', type(e).__name__)
f = n.Feeds()
for tag, c, items in n.sections(f): print('RESULT', tag, items())
