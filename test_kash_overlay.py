from copy import deepcopy
import unittest

from operations.provisional_intelligence import adjust


class KashTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(number=1, odds=2., probability=.75),
                     dict(number=2, odds=4., probability=.25)]
        self.race = dict(country='AU', captured_at='2026-12-08T00:00:00Z',
                         scheduled_start='2026-12-08T01:00:00Z', betfair_win_market_id='1.234',
                         betfair_selection_ids={'1': '11', '2': '22'})
        self.evidence = dict(verified=True, source='BETFAIR_KASH_PUBLIC', market_id='1.234',
                             source_sha256='a'*64, published_at='2026-12-07T22:00:00Z',
                             observed_at='2026-12-07T23:59:00Z',
                             runners=[dict(selection_id='22', rated_price=2),
                                      dict(selection_id='11', rated_price=4)])
        self.race['pi_kash_evidence'] = self.evidence
        self.config = dict(signals={'kash': dict(enabled=True, weight=.05,
                                               max_age_seconds=86400)})

    def test_exact_pool_grid_and_rollback(self):
        before = deepcopy(self.rows)
        baseline = adjust(self.race, self.rows, dict(signals={}))
        for w in (0, .025, .05, .10):
            self.config['signals']['kash']['weight'] = w
            result = adjust(self.race, self.rows, self.config)
            mass = [.75**(1-w) * (1/3)**w, .25**(1-w) * (2/3)**w]
            self.assertAlmostEqual(result['1']['pi_probability'], mass[0]/sum(mass))
            if not w:
                self.assertEqual(result, baseline)
        self.config['signals']['kash']['enabled'] = False
        self.assertEqual(adjust(self.race, self.rows, self.config), baseline)
        self.assertEqual(self.rows, before)

    def test_any_runner_or_timestamp_failure_neutralizes_whole_race(self):
        baseline = adjust(self.race, self.rows, dict(signals={}))
        for patch in ({'verified': False}, {'market_id': '1.999'},
                      {'observed_at': self.race['captured_at']},
                      {'published_at': '2026-12-06T00:00:00Z'},
                      {'runners': self.evidence['runners'][:1]},
                      {'runners': [dict(selection_id='33', rated_price=2), self.evidence['runners'][1]]}):
            race = dict(self.race, pi_kash_evidence=dict(self.evidence, **patch))
            self.assertEqual(adjust(race, self.rows, self.config), baseline)

    def test_private_capture_encrypts_and_deduplicates(self):
        from datetime import datetime, timezone
        from io import BytesIO
        from unittest.mock import Mock

        from operations.kash_capture import capture

        sink = Mock()
        sink.api.return_value = {'private': True}
        sink.read.return_value = None
        response = BytesIO(b'public fixture')
        response.headers = {}
        get = Mock(return_value=response)
        encrypt = Mock(return_value=b'cipher')
        now = lambda: datetime(2026, 12, 8, tzinfo=timezone.utc)
        url = 'https://www.betfair.com.au/hub/kash/'
        self.assertEqual(capture(url, sink, encrypt, opener=get, now=now), 'ARCHIVED_UNVERIFIED')
        self.assertEqual(sink.commit.call_args.args[0], {'kash-capture/2026-12-08/hub.json.gz.cms': b'cipher'})
        sink.read.return_value = b'cipher'
        self.assertEqual(capture(url, sink, encrypt, opener=get, now=now), 'ALREADY_ARCHIVED')
        sink.api.return_value = {'private': False}
        with self.assertRaisesRegex(ValueError, 'Private archive'):
            capture(url, sink, encrypt, opener=get, now=now)
        self.assertEqual(get.call_count, 1)
