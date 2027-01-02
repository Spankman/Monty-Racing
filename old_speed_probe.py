"""Side branch only: shape of public score feeds. Prints a few fields."""
import json, urllib.request
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'BlinkieKodi/PersonalRSS'}), timeout=12).read(4_000_000))
d = get('https://site.web.api.espn.com/apis/v2/scoreboard/header?sport=cricket&region=au&lang=en')
n = 0
for l in d['sports'][0]['leagues']:
    for e in l['events'][:2]:
        n += 1
        if n < 7: print('RESULT', l['name'], json.dumps({k: e.get(k) for k in ('name', 'shortName', 'date', 'status', 'summary', 'fullStatus', 'note', 'location')})[:600], json.dumps([{k: c.get(k) for k in ('displayName', 'abbreviation', 'name', 'score', 'winner')} for c in e['competitors']]))
for p in ('soccer/aus.1', 'basketball/nbl', 'cricket/8044'):
    for e in get(f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard')['events'][:2]:
        c = e['competitions'][0]; print('RESULT', p, e['name'], e['date'], json.dumps(e['status'])[:400], json.dumps([(x['team'].get('displayName'), x['team'].get('shortDisplayName'), x.get('score'), x.get('homeAway')) for x in c['competitors']]), str(c.get('status', {}).get('summary')))
w = get('https://api.open-meteo.com/v1/forecast?latitude=-23.13&longitude=150.74&current=temperature_2m,apparent_temperature,wind_speed_10m,wind_gusts_10m,weather_code&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,uv_index_max&timezone=Australia%2FBrisbane&forecast_days=2'); print('RESULT', json.dumps(w)[:900])
