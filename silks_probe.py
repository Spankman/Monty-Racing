"""One-off check (owner Y 1 Jan 2027): does Krok send racing colours? One request. Prints field names and counts, never values."""
import os, re
import krok_client
from datetime import datetime, timedelta, timezone
COLOUR = re.compile(r'\b(red|white|blue|green|black|yellow|gold|purple|pink|orange|navy|maroon|grey|silver)\b', re.I)
day = datetime.now(timezone(timedelta(hours=10))).date().isoformat()
try:
    data = krok_client.get('/api/v1/racing/meetings', {'date': day, 'lite': 0}, os.environ.get('KROK_API_KEY'))
except Exception as exc:
    print('result: error', type(exc).__name__, str(exc)[:80]); raise SystemExit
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
walk.n = 0; walk(data)
print('result: runners', walk.n, '| top-level', sorted(data)); print('silk fields:', found); print('runner fields:', sorted(names))
