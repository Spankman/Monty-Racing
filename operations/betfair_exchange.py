"""Read-only Betfair Exchange prices for the exchange-vs-bookmaker signal.

Owner's own Betfair account and app key (personal use; the delayed key is free
and cannot bet). This module only logs in and reads WIN market catalogue and
best available back/lay prices for today's Australian thoroughbred races. It
never calls any betting operation.

Research basis (research/p1_market_movement.py, #463): when the exchange rates
a runner at least 25% below the bookmakers (normalised shares), it won 0.53x
bookmaker-expected (2,550 QLD test runners; ROI -69% at SP).

enrich(snapshot, day) matches each Monty runner to the exchange by meeting,
race number and saddlecloth (name cross-checked) and sets:
  row['_bf_back'], row['_bf_lay']   best available prices (delayed key: up to ~3 min old)
  row['pi_exchange_discount']       1.0 when exchange share <= bookmaker share / 1.25, else 0.0
Races that don't match exactly stay neutral. Opt-in: MONTY_BETFAIR=on plus
BETFAIR_APP_KEY, BETFAIR_USERNAME, BETFAIR_PASSWORD. Never raises.
"""
import json
import math
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

LOGIN_URL = 'https://identitysso.betfair.com.au/api/login'
API_URL = 'https://api.betfair.com/exchange/betting/json-rpc/v1'
READ_ONLY = {'SportsAPING/v1.0/listMarketCatalogue', 'SportsAPING/v1.0/listMarketBook'}
DISCOUNT = 1.25


def _post(url, data, headers, opener=urllib.request.urlopen):
    req = urllib.request.Request(url, data=data, headers={'User-Agent': 'Monty/1.0', **headers}, method='POST')
    with opener(req, timeout=45) as response:
        return json.loads(response.read(5_000_001))


class Exchange:
    def __init__(self, app_key, username, password, *, post=None):
        self.app_key, self.post = app_key, post or _post
        body = urllib.parse.urlencode(dict(username=username, password=password)).encode()
        out = self.post(LOGIN_URL, body, {'X-Application': app_key, 'Accept': 'application/json',
                                     'Content-Type': 'application/x-www-form-urlencoded'})
        if out.get('status') != 'SUCCESS' or not out.get('token'):
            raise RuntimeError('Betfair login failed: ' + str(out.get('error') or out.get('status')))
        self.token = out['token']

    def call(self, method, params):
        if method not in READ_ONLY:
            raise ValueError('Read-only Betfair access: ' + method)
        payload = json.dumps(dict(jsonrpc='2.0', method=method, params=params, id=1)).encode()
        out = self.post(API_URL, payload, {'X-Application': self.app_key, 'X-Authentication': self.token,
                                           'Content-Type': 'application/json', 'Accept': 'application/json'})
        if 'error' in out:
            raise RuntimeError('Betfair API error: ' + json.dumps(out['error'])[:200])
        return out['result']

    def win_markets(self, now=None):
        now = now or datetime.now(timezone.utc)
        markets = self.call('SportsAPING/v1.0/listMarketCatalogue', dict(
            filter=dict(eventTypeIds=['7'], marketCountries=['AU'], marketTypeCodes=['WIN'],
                        marketStartTime={'from': now.strftime('%Y-%m-%dT%H:%M:%SZ'),
                                         'to': (now + timedelta(hours=16)).strftime('%Y-%m-%dT%H:%M:%SZ')}),
            marketProjection=['EVENT', 'MARKET_START_TIME', 'RUNNER_DESCRIPTION'], maxResults=200))
        books = {}
        ids = [m['marketId'] for m in markets]
        for i in range(0, len(ids), 30):
            for book in self.call('SportsAPING/v1.0/listMarketBook', dict(
                    marketIds=ids[i:i + 30], priceProjection=dict(priceData=['EX_BEST_OFFERS']))):
                books[book['marketId']] = book
        return markets, books


RACE_NO = re.compile(r'^R(\d+)\b')
RUNNER = re.compile(r'^(\d+)\.\s*(.+)$')


def index(markets, books):
    """{(venue_key, race): {number: (name, back, lay)}} for open markets."""
    from puntersedge_adapter import identity_name
    out = {}
    for m in markets:
        race = RACE_NO.match(m.get('marketName') or '')
        venue = (m.get('event') or {}).get('venue') or ''
        book = books.get(m['marketId'])
        if not race or not venue or not book or book.get('status') != 'OPEN':
            continue
        prices = {r['selectionId']: r for r in book.get('runners', [])}
        field = {}
        for r in m.get('runners', []):
            name = RUNNER.match(r.get('runnerName') or '')
            p = prices.get(r['selectionId']) or {}
            if not name or p.get('status') != 'ACTIVE':
                continue
            ex = p.get('ex') or {}
            back = (ex.get('availableToBack') or [{}])[0].get('price')
            lay = (ex.get('availableToLay') or [{}])[0].get('price')
            field[name.group(1)] = (identity_name(name.group(2)), back, lay)
        out[(identity_name(venue), race.group(1))] = field
    return out


def compare(snapshot, exchange_index):
    """Set exchange prices and the discount flag on rows of races that match exactly."""
    from puntersedge_adapter import identity_name
    groups = {}
    for row in snapshot.get('runners', []):
        groups.setdefault((identity_name(row.get('meeting', '')), str(row.get('race'))), []).append(row)
    matched = flagged = 0
    for key, rows in groups.items():
        field = exchange_index.get(key)
        if not field:
            continue
        pairs = []
        for row in rows:
            ex = field.get(str(row.get('number')))
            if not ex or ex[0] != identity_name(row.get('horse', '')):
                pairs = None
                break
            back, lay = ex[1], ex[2]
            mid = math.sqrt(back * lay) if back and lay and lay / back <= 1.5 else back
            odds = row.get('odds')
            if not (mid and mid > 1 and isinstance(odds, (int, float)) and odds > 1):
                pairs = None
                break
            pairs.append((row, back, lay, mid, odds))
        if not pairs or len(pairs) != len(field):
            continue  # every exchange runner must match a Monty runner, or the race stays neutral
        ex_book = sum(1 / p[3] for p in pairs)
        bk_book = sum(1 / p[4] for p in pairs)
        for row, back, lay, mid, odds in pairs:
            row['_bf_back'], row['_bf_lay'] = back, lay
            discount = (1 / mid / ex_book) <= (1 / odds / bk_book) / DISCOUNT
            row['pi_exchange_discount'] = float(discount)
            flagged += discount
        matched += 1
    return dict(races_matched=matched, runners_flagged=flagged)


def enrich(snapshot, day, *, exchange=None, now=None):
    audit = dict(status='DISABLED')
    if os.environ.get('MONTY_BETFAIR', '').lower() != 'on' and exchange is None:
        return audit
    try:
        if exchange is None:
            creds = [os.environ.get(k, '').strip() for k in ('BETFAIR_APP_KEY', 'BETFAIR_USERNAME', 'BETFAIR_PASSWORD')]
            if not all(creds):
                return dict(status='NOT_CONFIGURED')  # no login attempt (failed logins are rate-limited)
            exchange = Exchange(*creds)
        markets, books = exchange.win_markets(now)
        audit = dict(status='COMPARED', markets=len(markets), **compare(snapshot, index(markets, books)))
    except Exception as error:  # Never block selections; never echo credentials.
        audit = dict(status='BETFAIR_UNAVAILABLE', reason=type(error).__name__)
    return audit
