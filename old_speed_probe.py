"""Side branch only: local mastheads' own feeds, and scores for a date range."""
import json, re, time, datetime as dt, urllib.request, news_ticker as n
UA = {'User-Agent': 'Mozilla/5.0 BlinkieKodi/PersonalRSS'}
def raw(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=12).read(3_000_000)
for u in ('https://www.northweststar.com.au/rss.xml', 'https://www.northweststar.com.au/news/rss.xml', 'https://www.northweststar.com.au/news/local-news/rss.xml', 'https://www.northweststar.com.au/', 'https://www.northweststar.com.au/feed/',
          'https://www.4lm.com.au/feed/', 'https://4lm.com.au/feed/', 'https://www.4lm.com.au/', 'https://www.4lm.com.au/news/', 'https://www.4lm.com.au/local-news/', 'https://cqtoday.com.au/feed/', 'https://www.cqtoday.com.au/feed/', 'https://cqtoday.com.au/category/news/feed/',
          'https://www.abc.net.au/news/northwestqld', 'https://www.abc.net.au/northwest', 'https://www.abc.net.au/news/capricornia', 'https://capricorncoastlocal.com.au/feed/'):
    try:
        b = raw(u)
        try: print('RESULT FEED', u, [(round((time.time() - w) / 86400, 1), t) for w, t in n.entries(b, time.time(), 1e9)[:8]])
        except Exception as e:
            t = b.decode('utf8', 'ignore'); print('RESULT PAGE', u, type(e).__name__, len(b), re.findall(r'<title[^>]*>([^<]*)', t)[:1], re.findall(r'href="([^"]*(?:rss|feed)[^"]*)"', t)[:5], re.findall(r'ABC\.ContentId"\s+content="(\d+)"', t)[:2], [re.sub(r'<[^>]+>|\s+', ' ', h).strip()[:90] for h in re.findall(r'<h[23][^>]*>(.*?)</h[23]>', t, re.S)][:10])
    except Exception as e: print('RESULT', u, getattr(e, 'code', type(e).__name__))
now = time.time(); d = lambda k: dt.datetime.fromtimestamp(now + k * 86400, dt.timezone.utc).strftime('%Y%m%d')
for p in ('cricket/8044', 'rugby-league/3', 'australian-football/afl', 'rugby/242041', 'rugby/289234'):
    for q in (f'?dates={d(-1)}-{d(1)}', f'?dates={d(-1)}', '?dates=20260904-20260906'):
        try: e = json.loads(raw(f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard{q}')).get('events', []); print('RESULT', p, q, [(x['name'], x['date'], x.get('status', x['competitions'][0].get('status'))['type'].get('description'), [c.get('score') for c in x['competitions'][0]['competitors']], x['competitions'][0].get('status', {}).get('summary')) for x in e[:3]])
        except Exception as x: print('RESULT', p, q, getattr(x, 'code', type(x).__name__))
for q in ('boxing%20(beats%20OR%20defeats%20OR%20knockout%20OR%20stops%20OR%20decision)%20when:3d', '%22boxing%20results%22%20when:7d', 'site:northweststar.com.au%20when:7d', 'site:abc.net.au%20%22Mount%20Isa%22%20when:14d', '4LM%20%22Mount%20Isa%22%20when:14d', 'site:4lm.com.au%20when:30d', 'site:cqtoday.com.au%20(Yeppoon%20OR%20%22Capricorn%20Coast%22)%20when:14d'):
    try: print('RESULT google', q, [(round((now - w) / 86400, 1), t) for w, t in n.entries(raw(f'https://news.google.com/rss/search?q={q}&hl=en-AU&gl=AU&ceid=AU:en'), now, 30 * 86400)[:12]])
    except Exception as e: print('RESULT google', q, getattr(e, 'code', type(e).__name__))
