import unittest
from datetime import datetime, timezone

from operations.coverage import merge, observe
from puntersedge_adapter import ProviderError, fetch_board, outside_thoroughbred

DAY = '2026-12-09'
NOW = datetime(2026, 12, 9, 2, tzinfo=timezone.utc)


class Client:
    budget = 10

    def __init__(self, responses):
        self.responses, self.calls, self.usage = responses, [], []

    def get(self, path, *args, **kwargs):
        self.calls.append(path)
        return self.responses[path]


class RacingCodeTests(unittest.TestCase):
    def test_dated_exclusion_does_not_carry_forward(self):
        self.assertTrue(outside_thoroughbred(DAY, 'Q1 Lakeside'))
        self.assertTrue(outside_thoroughbred(DAY, 'Taree'))
        self.assertFalse(outside_thoroughbred('2026-12-10', 'Taree'))

    def test_excluded_target_never_calls_provider(self):
        client = Client({})
        with self.assertRaisesRegex(ProviderError, 'Non-thoroughbred'):
            fetch_board(DAY, None, client=client, venue='Taree')
        self.assertEqual(client.calls, [])

    def test_dated_exclusion_applies_across_provider_feeds(self):
        meeting = {'venue': 'Taree',
                   'races': [{'race_id': 'dog-1', 'race_number': 1}]}
        generic = {'country': 'AU', 'category': 'horse', 'race_id': 'dog-1',
                   'venue': 'Taree', 'race_number': 1, 'start_time': '2026-12-09T02:10:00Z'}
        client = Client({'/v1/usage': {'credits_remaining': 5000},
                         '/v1/racing/events': [generic],
                         '/v1/racing/acceptances': {'date': DAY, 'meetings': [meeting]},
                         '/v1/racing/next-to-go': [generic]})
        payload, _ = fetch_board(DAY, None, client=client, clock=lambda: NOW)
        self.assertEqual(payload['data'], [])
        self.assertEqual(payload['meta']['discovered_races'], [])
        self.assertEqual(payload['meta']['omissions'], [])
        self.assertEqual(payload['meta']['non_thoroughbred_exclusions'][0]['race_id'], 'dog-1')

    def test_register_repair_keeps_thoroughbred_labels_and_history(self):
        register = {'day': DAY, 'races': {
            'taree|1': {'meeting': 'Taree', 'status': 'stale_prices'},
            'q1lakeside|1': {'meeting': 'Q1 Lakeside', 'status': 'assessed'},
            'ascot|1': {'meeting': 'Ascot', 'status': 'assessed', 'labels': ['MAIDEN', '2YO', 'SMALL FIELD (7)']},
        }}
        merge(register, {}, 'retained', {}, NOW)
        self.assertEqual(register['summary']['identified'], 1)
        self.assertEqual(register['summary']['assessed'], 1)
        self.assertEqual(register['summary']['non_thoroughbred_excluded'], 2)
        self.assertEqual(register['races']['ascot|1']['labels'], ['MAIDEN', '2YO', 'SMALL FIELD (7)'])

    def test_exclusion_removes_previously_sticky_assessment(self):
        register = {'day': DAY, 'races': {'shared|1': {'meeting': 'Shared', 'status': 'assessed'}}}
        result = {'provider_acquisition_diagnostics': {'non_thoroughbred_exclusions':
                  [{'meeting': 'Shared', 'race': 1, 'race_id': 'dog-1'}]}}
        merge(register, observe(result, NOW), 'retained', {}, NOW)
        self.assertEqual(register['summary']['identified'], 0)
        self.assertEqual(register['non_thoroughbred_exclusions']['shared|1']['status'], 'assessed')

    def test_recovery_filter_skips_excluded_without_pruning(self):
        from operations.recovery_planner import recovery_entries
        register = {'day': DAY, 'races': {
            'taree|1': {'meeting': 'Taree'}, 'ascot|1': {'meeting': 'Ascot'},
        }}
        self.assertEqual([r['meeting'] for r in recovery_entries(register)], ['Ascot'])
        self.assertEqual(len(register['races']), 2)
