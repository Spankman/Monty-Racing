"""Read-only Betfair connection check: login, then list today's AU thoroughbred WIN markets by venue."""
import collections
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from operations.betfair_exchange import Exchange

creds = [os.environ.get(k, '').strip() for k in ('BETFAIR_APP_KEY', 'BETFAIR_USERNAME', 'BETFAIR_PASSWORD')]
import urllib.request, json
try:
    with urllib.request.urlopen('https://ipinfo.io/json', timeout=5) as r:
        print('runner location:', json.loads(r.read()).get('country'))
except Exception:
    pass
print('secrets present:', {k: bool(v) for k, v in zip(('app_key', 'username', 'password'), creds)})
if not all(creds):
    sys.exit('Betfair secrets missing')
try:
    ex = Exchange(*creds)
except Exception as error:
    sys.exit(f'login failed: {str(error)[:120]}')
print('login: SUCCESS')
markets, books = ex.win_markets()
venues = collections.Counter(m['event'].get('venue') or m['event']['name'] for m in markets)
priced = sum(1 for b in books.values() if any(r.get('ex', {}).get('availableToBack') for r in b.get('runners', [])))
print(f'WIN markets: {len(markets)}; with back prices: {priced}')
for venue, n in sorted(venues.items()):
    print(f'  {venue}: {n}')
for want in ('Cooma', 'Cowra', 'Innisfail', 'Roma', 'Balnarring', 'Bundaberg', 'Newcastle'):
    print(f'{want}:', 'YES' if any(want.lower() in v.lower() for v in venues) else 'no')
