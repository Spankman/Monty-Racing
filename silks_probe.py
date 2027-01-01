"""One-off check (owner Y 1 Jan 2027): does FormFav send racing colours? Prints field names and counts only, never values."""
import re
from datetime import datetime, timedelta, timezone
from formfav_client import Client, FormFavError

COLOUR = re.compile(r'\b(red|white|blue|green|black|yellow|gold|purple|pink|orange|navy|maroon|grey|silver)\b', re.I)
client = Client()
day = datetime.now(timezone(timedelta(hours=10))).date().isoformat()
base = {'date': day, 'race_code': 'gallops', 'timezone': 'Australia/Brisbane'}
meetings = [m for m in client.get('/form/meetings', base).get('meetings', []) if m.get('country') in ('au', 'nz')]
print('meetings', len(meetings))


def leaves(obj, path=''):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from leaves(v, f'{path}.{k}')
    elif isinstance(obj, list):
        for v in obj:
            yield from leaves(v, path + '[]')
    else:
        yield path, obj


names = set()
for m in meetings[:14]:
    race = m['races'][0]
    params = dict(base, track=m['slug'], race=race.get('raceNumber') or race.get('number') or 1, country=m['country'])
    try:
        card = client.get('/form', params)
    except FormFavError as exc:
        print(m['slug'], m.get('state'), 'error', str(exc)[:60])
        continue
    runners = card.get('runners') or []
    found = {}
    for r in runners:
        names.update(r)
        for path, v in leaves(r):
            s = str(v or '')
            if re.search(r'silk|colou?r', path, re.I) or (s.count(',') and COLOUR.search(s) and len(s) < 160):
                f = found.setdefault(path, dict(filled=0, url=0, words=0))
                f['filled'] += bool(s); f['url'] += s.startswith('http'); f['words'] += bool(COLOUR.search(s))
    print(m['slug'], m.get('state'), 'runners', len(runners), found)
print('runner fields:', sorted(names))
