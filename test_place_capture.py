import unittest
from datetime import datetime, timedelta, timezone
from operations import place_capture as C

T0 = datetime(2026, 12, 9, 4, 0, tzinfo=timezone.utc)


class FakeEx:
    def __init__(self): self.calls = []
    def call(self, method, params):
        self.calls.append(method)
        assert method in ('SportsAPING/v1.0/listMarketCatalogue', 'SportsAPING/v1.0/listMarketBook')
        if method.endswith('listMarketCatalogue'):
            return [dict(marketId=mid, marketName='R1 1200m Mdn', marketStartTime=T0.isoformat().replace('+00:00', 'Z'),
                         event=dict(venue='Doomben'), description=dict(marketType=t)) for mid, t in (('1.1', 'WIN'), ('1.2', 'PLACE'))]
        return [dict(marketId=m, status='OPEN', inplay=False, numberOfWinners=1 if m == '1.1' else 3, isMarketDataDelayed=True,
                     runners=[dict(selectionId=7, status='ACTIVE', sp=dict(nearPrice=3.1, farPrice=2.9),
                                   ex=dict(availableToBack=[dict(price=3.0, size=50)], availableToLay=[dict(price=3.2, size=40)]))])
                for m in params['marketIds']]


class Capture(unittest.TestCase):
    def test_three_offsets_per_market_read_only(self):
        t = [T0 - timedelta(seconds=330)]; stored = []
        ex = FakeEx()
        n = C.run(ex, stored.extend, clock=lambda: t[0], sleep=lambda s: t.__setitem__(0, t[0] + timedelta(seconds=s)),
                  until=T0)
        offsets = sorted({(r['market_id'], r['offset']) for r in stored})
        self.assertEqual(offsets, [('1.1', 60), ('1.1', 180), ('1.1', 300), ('1.2', 60), ('1.2', 180), ('1.2', 300)])
        self.assertEqual(n, 6)
        r = stored[0]['runners'][0]
        self.assertEqual((r['near'], r['far'], r['back'][0]), (3.1, 2.9, (3.0, 50)))
        self.assertTrue(all(c.endswith(('listMarketCatalogue', 'listMarketBook')) for c in ex.calls))

    def test_betting_calls_are_refused(self):
        from operations.betfair_exchange import Exchange
        ex = Exchange.__new__(Exchange)
        with self.assertRaises(ValueError):
            ex.call('SportsAPING/v1.0/placeOrders', {})


class HomeRunnerStore(unittest.TestCase):
    def test_local_batches_are_sealed_and_committed_once(self):
        import tempfile
        from operations.place_capture import local_store, seal
        with tempfile.TemporaryDirectory() as d:
            store = local_store(d, day_fn=lambda: '2026-12-08')
            store([dict(taken_at='2026-12-08T04:00:05+00:00', market_id='1.1')])
            store([])
            committed = []

            class Sink:
                def commit(self, files, message):
                    committed.append(files)
            n = seal(d, Sink(), encrypt=lambda raw: b'CMS' + raw[:4])
        self.assertEqual(n, 1)
        self.assertEqual(list(committed[0]), ['place-capture/2026-12-08/040005.json.gz.cms'])
        self.assertTrue(committed[0]['place-capture/2026-12-08/040005.json.gz.cms'].startswith(b'CMS'))


if __name__ == '__main__':
    unittest.main()
