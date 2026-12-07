"""Offline admission and paper execution checks for existing Betfair reads."""
from datetime import datetime, timedelta
from math import isfinite

WINDOWS = (300, 180, 60)
MAX_OBSERVATION_LAG = timedelta(seconds=15)


def clock(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError('Timezone required')
    return stamp


def admit(snapshot, seconds_to_jump):
    """Validate a paired WIN/PLACE snapshot before a registered decision time."""
    if seconds_to_jump not in WINDOWS:
        raise ValueError('Unregistered horizon')
    if not snapshot['race_id']:
        raise ValueError('Missing race identity')
    decision = clock(snapshot['scheduled_start']) - timedelta(seconds=seconds_to_jump)
    win, place = snapshot['win'], snapshot['place']
    for market in (win, place):
        observed = clock(market['observed_at'])
        if not timedelta(0) <= decision - observed <= MAX_OBSERVATION_LAG:
            raise ValueError('Quote outside decision window')
        if market['status'] != 'OPEN' or market['in_play'] is not False:
            raise ValueError('Market unavailable before jump')
        if market['race_id'] != snapshot['race_id']:
            raise ValueError('Market race mismatch')
    if win['market_id'] == place['market_id']:
        raise ValueError('WIN and PLACE require different markets')
    if win['product'] != 'WIN' or place['product'] != 'PLACE':
        raise ValueError('Wrong market product')

    def active(market):
        runners = market['runners']
        ids = [row['selection_id'] for row in runners]
        if not all(ids) or len(set(ids)) != len(ids):
            raise ValueError('Repeated or missing runner ID')
        if any(row['status'] not in ('ACTIVE', 'REMOVED') for row in runners):
            raise ValueError('Unknown runner status')
        rows = {row['selection_id']: float(row['near_bsp']) for row in runners if row['status'] == 'ACTIVE'}
        if any(not isfinite(odds) or odds <= 1 for odds in rows.values()):
            raise ValueError('Invalid projected BSP')
        return rows

    win_prices, place_prices = active(win), active(place)
    paid = place['number_of_winners']
    if win_prices.keys() != place_prices.keys() or not (paid in (2, 3) and paid < len(win_prices) <= 14):
        raise ValueError('Incomplete matched field or unsupported place terms')
    return decision, win_prices, place_prices, paid


def paper_back(levels, stake, minimum_odds):
    """Return VWAP for a fully supported paper stake, else None."""
    if (not isfinite(stake) or stake <= 0 or not isfinite(minimum_odds)
            or minimum_odds <= 1):
        raise ValueError('Invalid paper staking input')
    remaining, return_if_paid = stake, 0
    for odds, size in sorted(levels, reverse=True):
        if not isfinite(odds) or not isfinite(size) or odds <= 1 or size < 0:
            raise ValueError('Invalid offered price or size')
        if odds < minimum_odds:
            break
        fill = min(size, remaining)
        return_if_paid += fill * odds
        remaining -= fill
        if remaining <= 1e-9:
            return return_if_paid / stake
    return None


def net_market_profit(gross, commission):
    """Commission applies to positive combined P/L within one market."""
    if not isfinite(gross) or not 0 <= commission < 1:
        raise ValueError('Invalid market P/L or commission')
    return gross - max(0, gross) * commission
