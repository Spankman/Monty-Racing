"""Side branch only: which rugby, league and boxing score feeds answer, and one pass of the ticker on public feeds."""
import json, time, urllib.request
def get(u):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'BlinkieKodi/PersonalRSS'}), timeout=12).read(6_000_000))
    except Exception as e: return {'error': getattr(e, 'code', type(e).__name__)}
for s in ('rugby', 'rugby-league', 'boxing', 'mma', 'australian-football'):
    d = get(f'https://site.web.api.espn.com/apis/v2/scoreboard/header?sport={s}&region=au&lang=en'); print('RESULT header', s, d.get('error'), [(l.get('id'), l.get('name'), len(l.get('events', []))) for x in d.get('sports', []) for l in x.get('leagues', [])])
for p in ('rugby/289234', 'rugby/244293', 'rugby/180659', 'rugby/164205', 'rugby/242041', 'rugby/270557', 'rugby/271937', 'rugby-league/3', 'rugby-league/4', 'rugby-league/scoreboard', 'boxing', 'boxing/boxing', 'mma/ufc', 'cricket/8044', 'cricket/8532', 'cricket/21350'):
    d = get(f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard'); print('RESULT board', p, d.get('error'), [(l.get('name')) for l in d.get('leagues', [])], [(e.get('name'), e.get('date')) for e in d.get('events', [])[:3]])
d = get('https://www.abc.net.au/news/topic/boxing'); print('RESULT abcbox', d)
for u in ('https://www.abc.net.au/news/topic/boxing', 'https://www.abc.net.au/news/topic/rockhampton-4700', 'https://www.abc.net.au/news/topic/yeppoon-4703', 'https://www.abc.net.au/news/topic/mount-isa-4825'):
    try:
        import re; b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=12).read().decode('utf8', 'ignore'); print('RESULT', u, re.findall(r'ABC\.ContentId"\s+content="(\d+)"', b)[:2], len(b))
    except Exception as e: print('RESULT', u, getattr(e, 'code', type(e).__name__))
import news_ticker as n
t = [time.time()]; out = []
class Stop:
    def is_set(self): return len(out) > 24
    def wait(self, s): t[0] += s; return self.is_set()
n.run(Stop(), lambda x: out.append((round(t[0] - time.time()), x)), n.fetch, lambda: t[0])
for a, x in out: print('RESULT TICK', a, round(n.width(x)), x.strip())
