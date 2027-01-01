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
data = fetch(1)
want = ['mornington','burrumbeet','hanging','longford','inverell','port macq','canterbury','murray','gatton','riverton','ellerslie']
for m in data.get('data') or []:
    text = ' '.join(str(v) for v in m.values() if isinstance(v, str)).lower()
    hit = next((w for w in want if w in text), None)
    if not hit: continue
    rs = [r for x in m.get('races') or [] for r in x.get('runners') or []]
    live = [r for r in rs if not r.get('is_scratched')]
    print('result:', hit, '|', m.get('type') or m.get('race_type') or m.get('code') or '', '| runners', len(live), '| colours', sum(bool(r.get('silk_colours')) for r in live), '| readable', sum(bool(COLOUR.search(str(r.get('silk_colours') or ''))) for r in live), '| image', sum(bool(r.get('silk_url')) for r in live), '| tote', sum(bool(r.get('tote_win')) for r in live))
from urllib.parse import urlparse
import collections
print('result: image hosts', collections.Counter(urlparse(r['silk_url']).netloc for m in data['data'] for x in m.get('races') or [] for r in x.get('runners') or [] if r.get('silk_url')))
