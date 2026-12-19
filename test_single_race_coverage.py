"""Hawkesbury R7, 6 Dec 2026 (#582/#583): provider shadow listing removed the whole meeting.

Fixture shape is taken from the retained private quote summary of run 47602016681 (13:12 AEST, 12 minutes
before #582): Hawkesbury R7 was listed twice -- the full board (race_id b28b1363, 03:35Z, nine books) and a
Unibet-only shadow (race_id 90dba313, 06:30Z) with the same saddlecloths and horses. Prices here are
synthetic; no provider calls are made.
"""
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
import unittest

from puntersedge_adapter import Client, fetch_board, merge_provider_duplicates
from operations import transport
from operations.single_race import prepare, RaceUnavailable

DAY = '2026-12-06'
R7 = ['Los Padres', 'Zoutastic', 'Charlina', 'Spare', 'Kosrae', 'No Limits', 'Mudgee Lass', 'Rich Rewards']


class Response(BytesIO):
    status = 200

    def __init__(self, value):
        super().__init__(json.dumps(value).encode())
        self.headers = {'X-Credits-Cost': '1'}


def race(race_id, number, start, names, polled, book='tab'):
    return dict(race_id=race_id, country='AU', category='horse', venue='Hawkesbury', race_number=number,
                start_time=start.isoformat(), race_name='Hawkesbury Race', distance_m=1300, track_condition='Soft 5',
                runners=[dict(number=i, name=n, barrier=i, weight=56,
                              bookmakers=[dict(key=book, win_price=2.0 + i, last_update=polled.isoformat(), age_basis='poll')])
                         for i, n in enumerate(names, 1)])


class HawkesburyShadowListing(unittest.TestCase):
    real_start = datetime(2026, 12, 6, 3, 35, tzinfo=timezone.utc)
    shadow_start = datetime(2026, 12, 6, 6, 30, tzinfo=timezone.utc)

    def fetch(self, now, board, events=None):
        calls = []

        def opener(req, timeout):
            path = req.full_url.split('?')[0].rsplit('/', 1)[-1]
            calls.append((path, req.full_url))
            if path == 'usage':
                return Response({'credits_remaining': 5000})
            if path == 'events':
                return Response(events if events is not None else [
                    {k: v for k, v in r.items() if k != 'runners'} for r in board])
            if path == 'next-to-go':
                return Response(board)
            return Response({'date': DAY, 'meetings': []} if path == 'acceptances' else [])
        payload, _ = fetch_board(DAY, 'test-key', scope=dict(meeting='HAWKESBURY', race='7', country='AU'),
                                 clock=lambda: now, client=Client('test-key', opener=opener))
        return payload, calls

    def board(self, now, shadow_names=R7):
        return [race('b28b1363', 7, self.real_start, R7, now),
                race('90dba313', 7, self.shadow_start, shadow_names, now, book='unibet')]

    def test_reproduces_and_recovers_582(self):
        now = datetime(2026, 12, 6, 3, 24, 30, tzinfo=timezone.utc)      # #582 capture time
        payload, calls = self.fetch(now, self.board(now))
        scoped, facts = prepare(payload, DAY, dict(meeting='HAWKESBURY', race='7', country='AU'))
        card = scoped['data'][0]['races'][0]
        self.assertEqual(card['jump_time'], self.real_start.isoformat())            # earlier, real start kept
        self.assertEqual(facts['active_runners'], len(R7))
        merged = payload['meta']['provider_duplicates_merged'][0]
        self.assertEqual((merged['kept_race_id'], merged['dropped_race_id']), ('b28b1363', '90dba313'))
        self.assertEqual(merged['start_time_conflict']['dropped'], self.shadow_start.isoformat())

    def test_targeted_venue_board_even_when_race_listed_twice(self):
        now = datetime(2026, 12, 6, 3, 24, 30, tzinfo=timezone.utc)
        _, calls = self.fetch(now, self.board(now))
        board_url = [u for p, u in calls if p == 'next-to-go'][0]
        self.assertIn('venue=Hawkesbury', board_url)
        self.assertIn('num_races=20', board_url)              # not the 200-race national board

    def test_delayed_start_needs_quotes_after_start(self):
        now = self.real_start + timedelta(minutes=3)            # past the real start, quotes polled now
        board = self.board(now)
        events = [dict(r, market_status='OPEN') for r in board]
        payload, _ = self.fetch(now, board, events=events)
        scoped, _ = prepare(payload, DAY, dict(meeting='HAWKESBURY', race='7', country='AU'))
        card = scoped['data'][0]['races'][0]
        self.assertTrue(card['assessed_after_advertised_start'] and card['market_open_verified'])
        stale = self.real_start - timedelta(minutes=1)          # quotes from before the start: blocked
        payload, _ = self.fetch(now, [race('b28b1363', 7, self.real_start, R7, stale),
                                      race('90dba313', 7, self.shadow_start, R7, stale, book='unibet')])
        with self.assertRaises(RaceUnavailable):
            prepare(payload, DAY, dict(meeting='HAWKESBURY', race='7', country='AU'))

    def test_unrecoverable_conflict_is_named_not_meeting_absent(self):
        now = datetime(2026, 12, 6, 3, 24, 30, tzinfo=timezone.utc)
        different = R7[:3] + ['Someone Else'] + R7[4:]
        payload, _ = self.fetch(now, self.board(now, shadow_names=different))
        with self.assertRaises(RaceUnavailable) as caught:
            prepare(payload, DAY, dict(meeting='HAWKESBURY', race='7', country='AU'))
        self.assertEqual((caught.exception.outcome, caught.exception.code),
                         ('DATA BLOCKED', 'provider_duplicate_race_identity'))

    def test_missing_meeting(self):
        now = datetime(2026, 12, 6, 3, 24, 30, tzinfo=timezone.utc)
        other = race('w1', 7, self.real_start, R7, now)
        other['venue'] = 'Werribee'
        payload, _ = self.fetch(now, [other])
        with self.assertRaises(RaceUnavailable) as caught:
            prepare(payload, DAY, dict(meeting='HAWKESBURY', race='7', country='AU'))
        self.assertEqual(caught.exception.code, 'meeting_absent_from_provider_snapshot')

    def test_identical_start_duplicates_still_merge(self):
        now = datetime(2026, 12, 6, 3, 0, tzinfo=timezone.utc)
        a = race('x', 2, self.real_start, R7, now)
        b = dict(race('y', 2, self.real_start, R7, now), data_age_seconds=5)
        board, merged = merge_provider_duplicates([a, b])
        self.assertEqual([r['race_id'] for r in board], ['y'])
        self.assertNotIn('start_time_conflict', merged[0])


class NoRepeatedSpend(unittest.TestCase):
    def blocked(self, codes):
        return dict(captured_at='2026-12-06T03:24:39+00:00', request={'command': 'RM6 HAWKESBURY 7'},
                    blocker_codes=codes)

    def test_structural_block_gets_no_fresh_capture(self):
        retry = dict(requested_at='2026-12-06T03:25:57Z')            # #583
        self.assertFalse(transport.fresh_retry_allowed(self.blocked(['meeting_absent_from_provider_snapshot']), retry))
        self.assertFalse(transport.fresh_retry_allowed(self.blocked(['provider_duplicate_race_identity']), retry))

    def test_price_staleness_still_gets_one_fresh_capture(self):
        retry = dict(requested_at='2026-12-06T03:25:57Z')
        self.assertTrue(transport.fresh_retry_allowed(self.blocked(['provider_tab_observation_expired']), retry))
        self.assertTrue(transport.fresh_retry_allowed(self.blocked([]), retry))

    def test_blocker_codes_parsed_from_forecast_text(self):
        self.assertEqual(transport.blocker_codes(['RACE NOT FOUND — meeting_absent_from_provider_snapshot']),
                         ['meeting_absent_from_provider_snapshot'])


if __name__ == '__main__':
    unittest.main()

