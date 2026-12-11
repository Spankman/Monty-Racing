from datetime import datetime, timezone
import json
from unittest import TestCase
from unittest.mock import Mock, patch

from operations import deferred_board
from operations.private_delivery import encoded, sha


class DeferredBoardTests(TestCase):
    day = '2026-12-12'
    now = datetime(2026, 12, 11, 23, 25, tzinfo=timezone.utc)
    run_id = 'retained'
    record = 'replays/2026-12-12/695/index.json'

    def fixture(self):
        prefix = f'runs/{self.day}/{self.run_id}/'
        forecast = dict(schema='monty.operations.v1', date=self.day, run_id=self.run_id,
                        status='COMPLETED', request_scope={})
        raw = encoded(forecast)
        receipt = dict(schema='monty.private-delivery-receipt.v1', date=self.day, run_id=self.run_id,
                       status='COMPLETED', captured_at='2026-12-11T23:02:25Z',
                       daily_selection_rule='best_bet_race_precedence.v1',
                       forecast_sha256=sha(raw), files={'forecast.json': sha(raw)})
        data = {prefix+'forecast.json': raw, prefix+'receipt.json': encoded(receipt),
                prefix+'candidate-pool.json': b'{"roughies":[]}'}
        sink = Mock(read=data.get)
        sink.api.side_effect = lambda path, **kwargs: [{'type':'dir','name':self.run_id}] if path else {'private':True}
        sink.commit.side_effect = lambda files, **kwargs: data.update(files)
        return sink, data, forecast

    def test_rebuilds_from_forecast_and_reuses_verified_replay(self):
        sink, data, forecast = self.fixture()
        with (patch.object(deferred_board.day_board, 'pool_document', return_value={'new': True}) as current,
              patch.object(deferred_board.day_board, 'board', return_value={'best_bets':[], 'roughies':[{}]}) as board,
              patch.object(deferred_board.day_board, 'view', return_value={}),
              patch.object(deferred_board.day_board, 'combined', return_value={'best_bets':[], 'roughies':[{}]}),
              patch('operations.ticket_png.render_png', return_value=b'PNG'),
              patch('operations.ticket_png.render_text', return_value='replay')):
            first = deferred_board.publish(self.day, '695', self.now, sink)
            self.assertEqual(deferred_board.publish(self.day, '695', self.now, sink), first)
            current.assert_called_once_with(forecast, self.now)
            self.assertEqual(board.call_args.args[0][0]['pool'], {'new': True})
            self.assertEqual(sink.commit.call_count, 1)
            self.assertEqual(first['source_runs'], [self.run_id])
            self.assertIn(self.record, data)
            self.assertFalse(any('latest.json' in p for p in data))
        data['replays/2026-12-12/695/day-board.png'] = b'tamper'
        with self.assertRaises(ValueError):
            deferred_board.publish(self.day, '695', self.now, sink)

    def test_mismatched_original_never_publishes(self):
        sink, data, _ = self.fixture()
        data[f'runs/{self.day}/{self.run_id}/forecast.json'] = b'{}'
        with self.assertRaises(ValueError):
            deferred_board.publish(self.day, '695', self.now, sink)
        sink.commit.assert_not_called()

    def test_forecast_is_not_reused_on_wrong_day(self):
        sink, _, _ = self.fixture()
        with self.assertRaises(ValueError):
            deferred_board.publish('2026-12-11', '695', self.now, sink)
        sink.api.assert_not_called()
