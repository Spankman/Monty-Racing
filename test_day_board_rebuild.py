"""Owner 12 Dec: a deferred RMA rebuilds the day board from retained forecasts with the current rules."""
import hashlib
import json
import unittest


class FakeSink:
    def __init__(self, files):
        self.files, self.commits = dict(files), []

    def api(self, path, optional=False):
        day = path.split('runs/')[1].split('?')[0]
        names = sorted({p.split('/')[2] for p in self.files if p.startswith(f'runs/{day}/')})
        return [dict(name=n, type='dir') for n in names]

    def read(self, path):
        return self.files.get(path)

    def commit(self, files, **kw):
        self.files.update(files)
        self.commits.append(sorted(files))
        return 'abc123'


class Rebuild(unittest.TestCase):
    def test_rebuild_recomputes_pools_and_updates_latest_pointer(self):
        from test_private_delivery import PrivateDeliveryTests
        from operations.day_board_rebuild import rebuild, links
        t = PrivateDeliveryTests('setUp'); t.setUp()
        f = dict(t.f, races=[t.complete_best_bet_race(n, m, (.5, .3, .2), (2.5, 4.0, 6.0))
                             for n, m in ((1, 'Alpha'), (2, 'Bravo'), (3, 'Charlie'))])
        day = f['date']
        f['run_id'] = 'run1'
        forecast_raw = json.dumps(f).encode()
        receipt = dict(daily_selection_rule='best_bet_race_precedence.v1', captured_at=f['captured_at'],
                       forecast_sha256=hashlib.sha256(forecast_raw).hexdigest())
        sink = FakeSink({f'runs/{day}/run1/receipt.json': json.dumps(receipt).encode(),
                         f'runs/{day}/run1/forecast.json': forecast_raw,
                         f'runs/{day}/single/receipt.json': json.dumps({}).encode(),
                         f'daily/{day}/latest.json': json.dumps(dict(run_id='run1', tickets={})).encode()})
        s = rebuild(day, sink=sink, now=t.now)
        self.assertEqual(s['runs'], 1)
        self.assertGreaterEqual(s['best_bets'], 1)
        latest = json.loads(sink.files[f'daily/{day}/latest.json'])
        self.assertEqual(latest['day_board']['status'], 'REBUILT_FROM_RETAINED_FORECASTS')
        self.assertTrue(latest['tickets']['day-board.png'].startswith(f'runs/{day}/rebuild-'))
        self.assertIn(s['path'] + 'day-board.png', sink.files)
        board = json.loads(sink.files[s['path'] + 'day-board.json'])
        self.assertEqual(board['selection_rule'], 'national_tied_groups.v1')
        self.assertIn('rebuilt now', links(s))
        self.assertIn(s['path'] + 'sweet-spot.png', sink.files)
        self.assertIn(b'SWEET SPOT', sink.files[s['path'] + 'sweet-spot.txt'])
        sink.files[f'runs/{day}/run1/forecast.json'] += b' '
        self.assertIsNone(rebuild(day, sink=sink, now=t.now))
        self.assertEqual(len(sink.commits), 1)


if __name__ == '__main__':
    unittest.main()
