"""One-off check (owner Y 1 Jan 2027): does Krok send racing colours? One request. Prints field names and counts, never values."""
import os, re
import krok_client
from datetime import datetime, timedelta, timezone
COLOUR = re.compile(r'\b(red|white|blue|green|black|yellow|gold|purple|pink|orange|navy|maroon|grey|silver)\b', re.I)
day = datetime.now(timezone(timedelta(hours=10))).date().isoformat()
import json, sys, urllib.request
def fetch(lite):
    url = f'https://krokodds.com.au/api/v1/racing/meetings?date={day}&lite={lite}'
    req = urllib.request.Request(url, headers={'X-API-Key': os.environ['KROK_API_KEY'], 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=90) as r: raw = r.read(300_000_000)
    print('result: lite', lite, 'MB', round(len(raw) / 1e6, 1)); return json.loads(raw)
found, names = {}, set()
def walk(o, p='', track=''):
    if isinstance(o, dict):
        track = str(o.get('track') or o.get('venue') or o.get('meeting') or o.get('name') or track) if 'runners' not in p else track
        if p.endswith('runners[]'): names.update(o); walk.n += 1
        for k, v in o.items(): walk(v, f'{p}.{k}', track)
    elif isinstance(o, list):
        for v in o: walk(v, p + '[]', track)
    else:
        s = str(o or '')
        if re.search(r'silk|colou?r', p, re.I) or (s.count(',') and len(COLOUR.findall(s)) > 1 and len(s) < 160):
            f = found.setdefault(p, dict(seen=0, filled=0, url=0, words=0)); f['seen'] += 1; f['filled'] += bool(s); f['url'] += s.startswith('http'); f['words'] += bool(COLOUR.search(s))
for lite in (1, 0):
    found.clear(); names.clear(); walk.n = 0
    try: walk(fetch(lite))
    except Exception as exc: print('result: error', type(exc).__name__, str(exc)[:80]); break
    print('result: runners', walk.n); print('silk fields:', found); print('runner fields:', sorted(names))
    if any(f['filled'] for k, f in found.items() if re.search('silk|colours', k, re.I)): break
