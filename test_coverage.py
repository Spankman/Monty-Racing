"""Daily coverage register and the RMR recovery command (no network)."""
import json
import unittest
from datetime import datetime, timezone

from monty_operations import command
from operations import coverage
from test_racing_code_inventory import RacingCodeTests  # included in coverage CI


class Sink:
    def __init__(self):
        self.files = {}

    def read(self, path):
        return self.files.get(path)

    def commit(self, files, message=''):
        self.files.update(files)


def result(scored=(), expired=(), omissions=(), discovered=()):
    races = [dict(meeting=m, race=str(r), scheduled_start='2026-12-05T05:00:00Z', models=dict(V6=dict(status='SCORED')))
             for m, r in scored]
    races += [dict(meeting=m, race=str(r), scheduled_start='2026-12-05T05:00:00Z',
                   models=dict(V6=dict(status='BLOCKED', betting_decision='EXPIRED'))) for m, r in expired]
    return dict(races=races, credits=dict(measured_total=7), provider_acquisition_diagnostics=dict(
        omissions=[dict(meeting=m, race=r, reason=why) for m, r, why in omissions],
        discovered_races=[dict(meeting=m, race=r, scheduled_start='2026-12-05T06:00:00Z') for m, r in discovered]))


NOW = datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc)


class Coverage(unittest.TestCase):
    def test_rmr_command(self):
        req = command('RMR', '2026-12-05')
        self.assertEqual((req['command'], req['version'], req['view'], req['meeting']), ('RMR', 'V6', 'provisional', None))
        self.assertEqual(command('run monty recovery', '2026-12-05')['command'], 'RMR')
        from operations.transport import addressed_to_monty, validated_request
        issue = dict(number=1, title='RMR', body='', user=dict(login='Spankman'), created_at='2026-12-04T23:18:19Z')
        self.assertTrue(addressed_to_monty(issue))
        self.assertEqual(validated_request(issue)['command'], 'RMR')

    def test_register_merges_runs_and_keeps_assessed(self):
        sink = Sink()
        first = result(scored=[('Ballarat', 1)], expired=[('Ballarat', 2)],
                       omissions=[('Cooma', 1, 'Dated acceptance absent from priced rolling board'),
                                  ('Rosehill', 3, 'Dated acceptance absent from priced rolling board'),
                                  ('Doomben', 4, 'Price board and acceptance runner identities disagree')],
                       discovered=[('Rosehill', 3)])
        s1 = coverage.update('2026-12-05', first, 'run1', sink=sink, now=NOW)
        self.assertEqual((s1['identified'], s1['assessed'], s1['stale_prices'], s1['not_covered_by_provider'],
                          s1['not_on_price_board'], s1['identity_conflicts']), (4, 1, 1, 0, 1, 1))   # owner 12 Dec: Cooma (no priced race) is non-TAB, not counted
        second = result(scored=[('Ballarat', 2), ('Rosehill', 3)], expired=[('Ballarat', 1)])
        s2 = coverage.update('2026-12-05', second, 'run2', sink=sink, now=NOW)
        self.assertEqual(s2['assessed'], 3)                               # Ballarat R1 stays assessed (sticky)
        reg = json.loads(sink.files['coverage/2026-12-05.json'])
        self.assertEqual(reg['races']['ballarat|1']['latest_capture_status'], 'stale_prices')
        self.assertEqual((s2['attempts'], s2['measured_credits']), (2, 14))
        self.assertIn('Automatic recovery', coverage.plain(s2))

    def test_next_day_races_never_enter_todays_register(self):
        # 10 Dec: Geelong, Doomben, Canberra, Warren, Murwillumbah (11 Dec) were filed under 10 Dec as
        # 'Outside the current AU thoroughbred card', inflating 32 races to 50.
        sink = Sink()
        r = result(scored=[('Kyneton', 1)], omissions=[
            ('Geelong', 1, "Another day's race on the rolling board (not today's card)"),
            ('Doomben', 2, 'Outside the current AU thoroughbred card'),
            ('Bet365 Park Kyneton', 1, 'Dated acceptance absent from priced rolling board')])
        s = coverage.update('2026-12-10', r, 'run1', sink=sink, now=NOW)
        reg = json.loads(sink.files['coverage/2026-12-10.json'])
        self.assertEqual(sorted(reg['races']), ['kyneton|1'])            # no next-day race, no sponsored duplicate
        self.assertEqual(s['identified'], 1)

    def test_existing_register_self_heals(self):
        sink = Sink()
        sink.files['coverage/2026-12-10.json'] = json.dumps(dict(races={
            'geelong|1': dict(meeting='Geelong', race='1', status='other', reason='Outside the current AU thoroughbred card'),
            'kyneton|1': dict(meeting='Kyneton', race='1', status='assessed'),
            'bet365 park kyneton|1': dict(meeting='Bet365 Park Kyneton', race='1', status='not_covered')}, attempts=[]))
        coverage.update('2026-12-10', result(scored=[('Kyneton', 2)]), 'run2', sink=sink, now=NOW)
        reg = json.loads(sink.files['coverage/2026-12-10.json'])
        self.assertEqual(sorted(reg['races']), ['kyneton|1', 'kyneton|2'])

    def test_unassessed_race_closes_after_start(self):
        sink = Sink()
        coverage.update('2026-12-05', result(expired=[('Ballarat', 2)]), 'r', sink=sink, now=NOW)
        late = datetime(2026, 12, 5, 6, 0, tzinfo=timezone.utc)
        s = coverage.update('2026-12-05', result(), 'r2', sink=sink, now=late)
        self.assertEqual(s['closed_unassessed'], 1)

    def test_never_raises(self):
        class Broken(Sink):
            def read(self, path):
                raise OSError('down')
        self.assertEqual(coverage.update('2026-12-05', result(), 'r', sink=Broken())['status'], 'COVERAGE_UNAVAILABLE')



class NonTabMeetings(unittest.TestCase):
    """Owner 12 Dec: non-TAB meetings are not looked at and not counted."""
    def test_unpriced_meeting_leaves_the_count(self):
        sink = Sink()
        reason = 'Dated acceptance absent from priced rolling board'
        r = result(scored=[('Eagle Farm', 1)],
                   omissions=[('Texas', 1, reason), ('Texas', 2, reason), ('Eagle Farm', 2, reason)])
        s = coverage.update('2026-12-12', r, 'run1', sink=sink, now=NOW)
        reg = json.loads(sink.files['coverage/2026-12-12.json'])
        self.assertEqual(sorted(reg['races']), ['eaglefarm|1', 'eaglefarm|2'])   # a TAB meeting's gap stays visible
        self.assertEqual(reg['non_tab_meetings'], {'Texas': 2})
        self.assertEqual(s['identified'], 2)
        self.assertEqual(s['non_tab_meetings_excluded'], ['Texas'])


if __name__ == '__main__':
    unittest.main()


class ProviderDuplicates(unittest.TestCase):
    def test_identical_duplicate_merged_and_different_kept(self):
        from puntersedge_adapter import merge_provider_duplicates
        runners = [dict(number=i, name=f'Horse {i}') for i in range(1, 6)]
        a = dict(venue='Hawkesbury', race_number=2, start_time='2026-12-06T03:00:00Z', race_id='x', runners=runners, data_age_seconds=40)
        b = dict(a, race_id='y', data_age_seconds=20)
        board, merged = merge_provider_duplicates([a, b])
        self.assertEqual([r['race_id'] for r in board], ['y'])
        self.assertEqual(merged[0]['dropped_race_id'], 'x')
        c = dict(b, runners=runners[:4] + [dict(number=5, name='Other')])
        board, merged = merge_provider_duplicates([a, c])
        self.assertEqual((len(board), merged), (2, []))


class SponsoredMeetings(unittest.TestCase):
    def setUp(self):
        from puntersedge_adapter import resolve_sponsored_meetings
        self.resolve = resolve_sponsored_meetings
        self.board = [dict(venue='Newcastle', venue_id='nsw-newc-01', race_number=1, race_id='n1',
                           runners=[dict(number=i, name=f'Horse {i}') for i in range(1, 9)])]

    def decl(self, names):
        return {('beaumont newcastle', '1'): ('Beaumont Newcastle', dict(
            race_number=1, runners=[dict(number=i, runner_name=n) for i, n in enumerate(names, 1)]))}

    def test_verified_alias_rekeys(self):
        out, _, aliases = self.resolve(self.decl([f'HORSE {i} (NZ)' for i in range(1, 9)]), {}, self.board)
        self.assertIn(('nsw-newc-01', '1'), out)          # keyed like the board race (venue id)
        self.assertNotIn(('beaumont newcastle', '1'), out)
        self.assertTrue(aliases[0]['verified'])

    def test_runner_disagreement_stays_separate(self):
        names = [f'Horse {i}' for i in range(1, 9)]
        names[2] = 'Somebody Else'
        out, _, aliases = self.resolve(self.decl(names), {}, self.board)
        self.assertIn(('beaumont newcastle', '1'), out)
        self.assertFalse(aliases[0]['verified'])

    def test_scratchings_on_board_still_verify(self):
        self.board[0]['runners'] = self.board[0]['runners'][:7]          # one late scratching removed from board
        names = [f'Horse {i}' for i in range(1, 9)] + ['Emergency 9', 'Emergency 10']
        out, _, aliases = self.resolve(self.decl(names), {}, self.board)
        self.assertTrue(aliases[0]['verified'])

    def test_course_name_alias_cannon_park_is_cairns(self):
        # 8 Dec: acceptances said "Ladbrokes Cannon Park"; the board priced the same races as "Cairns".
        board = [dict(venue='Cairns', venue_id='qld-cair-01', race_number=1, race_id='c1',
                      runners=[dict(number=i, name=f'Horse {i}') for i in range(1, 9)])]
        decl = {('ladbrokes cannon park', '1'): ('Ladbrokes Cannon Park', dict(
            race_number=1, runners=[dict(number=i, runner_name=f'Horse {i}') for i in range(1, 9)]))}
        out, _, aliases = self.resolve(decl, {}, board)
        self.assertIn(('qld-cair-01', '1'), out)
        self.assertTrue(aliases[0]['verified'])
        decl[('ladbrokes cannon park', '1')][1]['runners'][0]['runner_name'] = 'Imposter'
        out, _, aliases = self.resolve(decl, {}, board)
        self.assertFalse(aliases[0]['verified'])          # course alias never merges without runner agreement

    def test_name_must_end_with_venue(self):
        decl = {('newcastle beaumont', '1'): ('Newcastle Beaumont', dict(race_number=1, runners=[]))}
        out, _, aliases = self.resolve(decl, {}, self.board)
        self.assertEqual((list(out), aliases), ([('newcastle beaumont', '1')], []))

    def test_register_drops_verified_duplicate(self):
        sink = Sink()
        coverage.update('2026-12-05', result(omissions=[('Beaumont Newcastle', 1, 'Dated acceptance absent from priced rolling board')]),
                        'a', sink=sink, now=NOW)
        r = result(scored=[('Newcastle', 1)])
        r['provider_acquisition_diagnostics']['sponsored_meeting_aliases'] = [
            dict(sponsored='Beaumont Newcastle', canonical='newcastle', race='1', verified=True, matching_runners=8, declared_runners=8)]
        s = coverage.update('2026-12-05', r, 'b', sink=sink, now=NOW)
        self.assertEqual((s['identified'], s['sponsored_duplicates_removed'], s['not_covered_by_provider']), (1, 1, 0))
