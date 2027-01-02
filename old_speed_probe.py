"""Side branch only: which public news, weather and score feeds answer? Prints counts, two titles each and status."""
import json, re, time, urllib.request, xml.etree.ElementTree as ET
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'BlinkieKodi/PersonalRSS'}), timeout=12) as r: return r.status, r.read(4_000_000)
    except Exception as e: return getattr(e, 'code', type(e).__name__), b''
G = 'https://news.google.com/rss/search?q={}&hl=en-AU&gl=AU&ceid=AU:en'
for name, u in dict(
    abc_justin='https://www.abc.net.au/news/feed/51120/rss.xml', abc_top='https://www.abc.net.au/news/feed/10719986/rss.xml', abc_news='https://www.abc.net.au/news/feed/46182/rss.xml', abc_justin2='https://www.abc.net.au/news/feed/10719976/rss.xml', abc_sport='https://www.abc.net.au/news/feed/2942460/rss.xml',
    sbs='https://www.sbs.com.au/news/topic/australia/feed', sbs_latest='https://www.sbs.com.au/news/feed', guardian_sport='https://www.theguardian.com/au/sport/rss', guardian_au='https://www.theguardian.com/australia-news/rss', nine='https://www.9news.com.au/rss',
    bom_qld='http://www.bom.gov.au/fwo/IDZ00056.warnings_qld.xml', bom_land='http://www.bom.gov.au/fwo/IDZ00063.warnings_land_qld.xml', bom_https='https://www.bom.gov.au/fwo/IDZ00056.warnings_qld.xml', qld_cap='https://publiccontent-gis-psba-qld-gov-au.s3.ap-southeast-2.amazonaws.com/content/Feeds/StormFloodCycloneWarnings/StormWarnings_capau.xml',
    g_yeppoon=G.format('Yeppoon%20when:7d'), g_cap=G.format('%22Capricorn%20Coast%22%20when:7d'), g_isa=G.format('%22Mount%20Isa%22%20when:7d'), g_au='https://news.google.com/rss?hl=en-AU&gl=AU&ceid=AU:en').items():
    s, b = get(u); out = ''
    try:
        r = ET.fromstring(b); it = r.findall('.//item') + r.findall('.//{*}entry')
        out = f'{len(it)} items ' + ' || '.join(f"{(i.findtext('{*}title') or '').strip()[:90]} @{i.findtext('{*}pubDate') or i.findtext('{*}updated')}" for i in it[:4])
    except Exception as e: out = type(e).__name__ + ' ' + repr(b[:80])
    print('RESULT', name, s, len(b), out)
E = 'https://site.api.espn.com/apis/site/v2/sports/{}/scoreboard'
for p in ('cricket', 'cricket/8044', 'rugby-league/3', 'australian-football/afl', 'basketball/nbl', 'soccer/aus.1', 'soccer/aus.w.1', 'tennis/atp', 'tennis/wta', 'rugby/242041'):
    s, b = get(E.format(p))
    try:
        d = json.loads(b); ev = d.get('events') or []
        print('RESULT espn', p, s, len(b), len(ev), [(e.get('shortName'), e.get('date'), e['status']['type'].get('state'), e['status']['type'].get('shortDetail'), [(c.get('team', {}).get('abbreviation'), c.get('score')) for c in (e.get('competitions') or [{}])[0].get('competitors', [])][:2]) for e in ev[:4]])
    except Exception as e: print('RESULT espn', p, s, type(e).__name__, b[:120])
s, b = get('https://site.web.api.espn.com/apis/v2/scoreboard/header?sport=cricket&region=au&lang=en'); print('RESULT espn header', s, len(b))
try:
    for sp in json.loads(b)['sports']:
        for l in sp['leagues']: print('RESULT  lg', l.get('id'), l.get('name'), l.get('shortName'), [(e.get('shortName') or e.get('name'), e.get('date'), e.get('status'), e.get('summary'), [(c.get('abbreviation'), c.get('score')) for c in e.get('competitors', [])]) for e in l.get('events', [])[:3]])
except Exception as e: print('RESULT', type(e).__name__)
