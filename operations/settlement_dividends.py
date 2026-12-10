"""Opt-in Plus settlement dividend reader with a bounded paid request budget."""
from datetime import datetime, timezone

from puntersedge_adapter import ProviderError

END = datetime(2027, 1, 1, tzinfo=timezone.utc)
COST = 2
MAX_CREDITS = 12
RESERVE = 12000
MARKETS = '/v1/racing/markets'


def fetch_pending(client, rows, ids, now, *, credit_cap=0):
    """Return race-keyed private evidence for review, with no automatic settlement.

    ids must be an independently verified date/meeting/race -> provider ID map.
    Missing or mismatched evidence is never converted into a dividend.
    """
    if type(credit_cap) is not int or not 0 <= credit_cap <= MAX_CREDITS:
        raise ValueError('Invalid settlement credit cap')
    if now.utcoffset() is None or now >= END or credit_cap < COST:
        return {}
    keys = sorted({(r['date'], r['meeting'], str(r['race'])) for r in rows
                   if r.get('outcome') in ('UNSETTLED', 'HIT_NO_DIVIDEND')
                   and 'BOX' in r.get('bet', '')})
    targets = {ids[key]: key for key in keys if ids.get(key)}
    if not targets:
        return {}
    account = client.get('/v1/usage', command='SETTLEMENT_DIVIDENDS')
    balance = account.get('credits_remaining')
    if (str(account.get('plan', '')).casefold() != 'plus' or type(balance) is not int
            or balance - credit_cap < RESERVE):
        return {}
    evidence = {}
    for race_id, key in list(targets.items())[:credit_cap // COST]:
        response = client.get(MARKETS, {'race_id': race_id}, command='SETTLEMENT_DIVIDENDS')
        if not isinstance(response, dict) or response.get('race_id') != race_id:
            raise ProviderError('Dividend race identity unverified')
        evidence[key] = response
    return evidence
