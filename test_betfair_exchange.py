"""Read-only Betfair exchange reader (no network)."""
import json
import os
import unittest
from unittest.mock import patch

from operations import betfair_exchange as bx


def market(mid, venue, name, runners):
    return dict(marketId=mid, marketName=name, event=dict(venue=venue),
                runners=[dict(selectionId=i, runnerName=f'{n}. {h}') for i, (n, h) in enumerate(runners, 1)])


def book(mid, prices):
    return dict(marketId=mid, status='OPEN', runners=[
        dict(selectionId=i, status='ACTIVE', ex=dict(availableToBack=[dict(price=b)], availableToLay=[dict(price=l)]))
        for i, (b, l) in enumerate(prices, 1)])


class FakePost:
    def __init__(self):
        self.calls = []

    def __call__(self, url, data, headers):
        self.calls.append((url, data, headers))
        if 'login' in url:
            return dict(status='SUCCESS', token='T')
        method = json.loads(data)['method']
        if method.endswith('listMarketCatalogue'):
            return dict(result=[market('1.1', 'Eagle Farm', 'R3 1200m Hcap', [(1, 'Alpha'), (2, 'Beta (NZ)'), (3, 'Gamma')])])
        return dict(result=[book('1.1', [(2.0, 2.04), (3.0, 3.1), (21.0, 23.0)])])


def snap(odds3):
    return dict(runners=[dict(meeting='Eagle Farm', race='3', number=str(n), horse=h, odds=o)
                         for n, h, o in ((1, 'Alpha', 2.1), (2, 'Beta', 3.2), (3, 'Gamma', odds3))])


class Exchange(unittest.TestCase):
    def test_flags_runner_exchange_rates_far_below_bookmakers(self):
        ex = bx.Exchange('KEY', 'user', 'pw', post=FakePost())
        s = snap(9.0)                       # bookmakers $9, exchange ~$22: exchange rates it far lower
        audit = bx.enrich(s, '2026-12-05', exchange=ex)
        self.assertEqual((audit['races_matched'], audit['runners_flagged']), (1, 1))
        self.assertEqual([r['pi_exchange_discount'] for r in s['runners']], [0.0, 0.0, 1.0])
        self.assertEqual(s['runners'][2]['_bf_back'], 21.0)

    def test_agreeing_prices_not_flagged_and_mismatch_stays_neutral(self):
        ex = bx.Exchange('KEY', 'user', 'pw', post=FakePost())
        s = snap(21.0)
        bx.enrich(s, '2026-12-05', exchange=ex)
        self.assertEqual(s['runners'][2]['pi_exchange_discount'], 0.0)
        s = snap(21.0)
        s['runners'][1]['horse'] = 'Someone Else'
        self.assertEqual(bx.enrich(s, '2026-12-05', exchange=ex)['races_matched'], 0)
        self.assertNotIn('pi_exchange_discount', s['runners'][0])

    def test_read_only_and_credentials_not_echoed(self):
        post = FakePost()
        ex = bx.Exchange('KEY', 'user', 'secret-pw', post=post)
        with self.assertRaises(ValueError):
            ex.call('SportsAPING/v1.0/placeOrders', {})
        failing = lambda *a: dict(status='FAIL', error='INVALID_USERNAME_OR_PASSWORD')
        with patch.dict(os.environ, {'MONTY_BETFAIR': 'on', 'BETFAIR_APP_KEY': 'K', 'BETFAIR_USERNAME': 'u',
                                     'BETFAIR_PASSWORD': 'secret-pw'}), patch.object(bx, '_post', failing):
            audit = bx.enrich(snap(9.0), '2026-12-05')
        self.assertEqual(audit['status'], 'BETFAIR_UNAVAILABLE')
        self.assertNotIn('secret-pw', json.dumps(audit))

    def test_missing_secrets_make_no_login_attempt(self):
        calls = []
        with patch.dict(os.environ, {'MONTY_BETFAIR': 'on', 'BETFAIR_APP_KEY': 'K', 'BETFAIR_USERNAME': '',
                                     'BETFAIR_PASSWORD': ''}), patch.object(bx, '_post', lambda *a: calls.append(a)):
            self.assertEqual(bx.enrich(snap(9.0), '2026-12-05')['status'], 'NOT_CONFIGURED')
        self.assertEqual(calls, [])

    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(bx.enrich(snap(9.0), '2026-12-05')['status'], 'DISABLED')


if __name__ == '__main__':
    unittest.main()
