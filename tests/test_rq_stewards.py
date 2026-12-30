import json
from datetime import date
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from research.rq_stewards import (COVERAGE, QueenslandHTTP, collect, confirm_missing_report, parse_report, robots_allowed)

FIXTURES = Path(__file__).with_name('fixtures')


class QueenslandStewardsTests(unittest.TestCase):
    def test_saved_html_shape_and_mentions(self):
        result = parse_report((FIXTURES / 'rq_stewards.html').read_bytes())
        self.assertEqual(result['header'], dict(track_rating='Good 4', rail='+2m Entire', penetrometer='6.05'))
        self.assertEqual(list(result['races']), [1, 2])
        first, second = result['races'][1]
        self.assertEqual(first['horse'], 'TEST COMET (NZ)')
        self.assertEqual(set(first['mentions']), {'slow_or_awkward_begin', 'wide_without_cover',
                         'over_raced', 'held_up', 'checked_hampered_crowded', 'laid_in_out', 'vet_findings'})
        self.assertEqual(set(second['mentions']), {'late_gear', 'gelding_mention', 'checked_hampered_crowded'})
        self.assertEqual(len(result['races'][2]), 1)

    def test_retained_report_layouts(self):
        variants = {'combined-heading': None, 'metres': None, 'dirt-metres': 'Dirt',
                    'parenthesised-metres': 'Dirt Good', 'parenthesised-m': None}
        for variant, rating in variants.items():
            with self.subTest(variant=variant):
                result = parse_report((FIXTURES / f'rq_stewards_{variant}.html').read_bytes())
                self.assertEqual(result['status'], 'stored')
                self.assertEqual(result['header'].get('track_rating'), rating)
                self.assertEqual(result['races'][1][0]['mentions'], ['held_up'])

    def test_official_empty_and_cancelled_statuses(self):
        for variant, expected in [('abandoned', 'abandoned'), ('postponed', 'abandoned'),
                                  ('empty', 'no_report')]:
            with self.subTest(variant=variant):
                result = parse_report((FIXTURES / f'rq_stewards_{variant}.html').read_bytes())
                self.assertEqual(result['status'], expected)
                self.assertEqual(result['races'], {})
        self.assertEqual(parse_report(b'<h1>Generic error</h1>')['status'], 'parse_no_runner_rows')

    def test_404_needs_same_official_meeting_without_report_link(self):
        meeting = '/racing/full-calendar/thoroughbred/meeting/inni/20260221'
        body = f'<link rel="canonical" href="{meeting}"><p>Thoroughbred race meeting</p>'.encode()
        http = Mock()
        http.get.return_value = (200, body)
        self.assertEqual(confirm_missing_report(http, meeting)[:2], (200, 'no_report'))
        http.get.assert_called_once_with(meeting)
        http.get.return_value = (200, body + b'<a href="stewards-report">Stewards</a>')
        self.assertEqual(confirm_missing_report(http, meeting)[:2], (200, None))
        http.get.return_value = (200, b'<p>Generic landing page</p>')
        self.assertEqual(confirm_missing_report(http, meeting)[:2], ('meeting_unverified', None))
        http.get.return_value = (404, b'')
        self.assertEqual(confirm_missing_report(http, meeting)[:2], (404, None))

    def test_legacy_title_currency_and_runner_delimiters(self):
        legacy = parse_report((FIXTURES / 'rq_stewards_legacy.html').read_bytes())
        self.assertEqual([r['horse'] for r in legacy['races'][1]], ['Synthetic Runner', 'SYNTHETIC TWO'])
        titleless = parse_report((FIXTURES / 'rq_stewards_legacy_commission.html').read_bytes())
        self.assertEqual(titleless['races'][1][0]['mentions'], ['held_up'])
        plain = (FIXTURES / 'rq_stewards_legacy_commission.html').read_bytes()
        self.assertEqual(parse_report(plain.replace(b'QUEENSLAND RACING INTEGRITY COMMISSION', b'Generic'))['status'],
                         'parse_no_runner_rows')

    def test_trial_and_abandoned_not_missing_reports(self):
        from research.rq_stewards import classify_meeting
        path = '/racing/full-calendar/thoroughbred/meeting/fake/20200111'
        for heading, status in [('Synthetic Metropolitan | Barrier Trial', 'trial'),
                                ('Synthetic Turf Club Abandoned', 'abandoned')]:
            body = f'<link rel="canonical" href="{path}"><h1>{heading}</h1>'.encode()
            self.assertEqual(classify_meeting(body, path)[1], status)

    def test_quarter_parse_failure_boundary(self):
        from research.rq_stewards import check_quarter
        start, end = date(2020, 2, 1), date(2020, 4, 30)
        state = {f'2020-02-01/{n}': {'status': 'stored'} for n in range(49)}
        state['2020-02-02/failed'] = {'status': 'parse_no_runner_rows'}
        check_quarter(state, start, end)
        del state['2020-02-01/0']
        with self.assertRaises(SystemExit):
            check_quarter(state, start, end)

    def test_unrelated_abandonment_news_does_not_override_report(self):
        raw = (FIXTURES / 'rq_stewards_unrelated_news.html').read_bytes()
        doc = parse_report(raw)
        self.assertEqual(doc['status'], 'stored')
        self.assertFalse(doc['runner_roster'])
        self.assertEqual([r['incidents'][0]['role'] for r in doc['races'][1]], ['victim', 'cause'])

    def test_meeting_specific_status_and_full_race_list(self):
        from research.rq_stewards import classify_meeting
        path = '/racing/full-calendar/thoroughbred/meeting/fake/20200215'
        page = f'<link rel="canonical" href="{path}"><nav><h1>Meeting abandoned</h1></nav>'
        self.assertEqual(classify_meeting(page.encode(), path)[1], 'no_report')
        page += '<div class="c-race-header__update-time">Meeting postponed due to heavy rain</div>'
        self.assertEqual(classify_meeting(page.encode(), path)[1:],
                         ('abandoned', 'Meeting postponed due to heavy rain'))
        page = f'<link rel="canonical" href="{path}">'
        page += ''.join(f'<a href="{path}/race/{n}">Race {n}</a>' for n in (1, 2))
        page += '<div data-race-number="1" data-race-status="abandoned"></div>'
        self.assertEqual(classify_meeting(page.encode(), path)[1], 'no_report')
        page += '<div data-race-number="2" data-race-status="abandoned"></div>'
        self.assertEqual(classify_meeting(page.encode(), path)[1], 'abandoned')

    def test_attribution_marks_negations_and_distinguishes_vet_evidence(self):
        from research.rq_stewards import incident_evidence
        details = incident_evidence('Was not checked; over-raced. Veterinary examination found no abnormalities. '
                                    'A later veterinary examination found lameness.')
        self.assertTrue(details[0]['negated'])
        self.assertEqual(details[1]['role'], 'own_action')
        self.assertEqual([d['vet_finding'] for d in details[2:]], ['routine', 'adverse'])

    def test_month_stop_counts_unknowns_only_and_keeps_trials_separate(self):
        from research.rq_stewards import check_quarter, coverage
        start, end = date(2020, 2, 1), date(2020, 4, 30)
        state = {f'2020-02-01/{i}': {'status': 'abandoned', 'classification_verified': True}
                 for i in range(17)}
        state['2020-02-01/x'] = {'status': 'stored'}
        state['2020-02-01/y'] = {'status': 'trial', 'classification_verified': True}
        state['2020-02-02/z'] = {'status': 'no_report', 'classification_verified': True}
        state['2020-02-02/unknown'] = {'status': 'report_link_unresolved'}
        check_quarter(state, start, end)
        counts = coverage(state)
        self.assertEqual((counts['confirmed_abandoned'], counts['unverified'], counts['statuses']['trial']),
                         (17, 1, 1))
        state['2020-02-02/z']['classification_verified'] = False
        with self.assertRaisesRegex(SystemExit, 'unverified 2/20 exceeds 5%'):
            check_quarter(state, start, end)

    def test_retry_doomben_preserves_retained_meeting_and_only_fetches_report(self):
        from unittest.mock import call
        http = Mock()
        calendar = b'<a href="/racing/full-calendar/thoroughbred/meeting/doom/20200229">Meeting</a>'
        http.get.side_effect = [(200, calendar), (404, b'')]
        day = date(2020, 2, 29)
        key = '2020-02-29/doom'
        state = {key: {'status': 'report_link_unresolved', 'evidence_path': 'retained'}}
        with patch('operations.acquire_rq_form.months', return_value=[(2020, 2)]):
            collect(day, day, http=http, state=state, save=lambda _: None, limit=3, quarterly=False)
        self.assertEqual(http.get.call_args_list, [
            call('/racing/full-calendar/2020/2'),
            call('/racing/full-calendar/thoroughbred/meeting/doom/20200229/stewards-report'),
        ])
        self.assertEqual(state[key]['status'], 'report_link_unresolved')
        self.assertEqual(state[key]['evidence_path'], 'retained')
        self.assertEqual(state[key]['retry_http_status'], 404)

    def test_robots_precedence_and_fail_closed(self):
        rules = """User-agent: *
Disallow: /
User-agent: MontyRacing-personal-research
Disallow: /racing/*stewards-report$
Allow: /racing/allowed/stewards-report$
"""
        self.assertTrue(robots_allowed(rules, '/racing/allowed/stewards-report'))
        self.assertFalse(robots_allowed(rules, '/racing/blocked/stewards-report'))
        client = QueenslandHTTP()
        client.request = Mock(return_value=(503, b''))
        self.assertEqual(client.get('/racing/allowed/stewards-report')[0], 'robots_unavailable')
        client.request.assert_called_once_with('/robots.txt')

    def test_blocked_path_never_fetched(self):
        client = QueenslandHTTP()
        client.request = Mock(return_value=(200, b'User-agent: *\nDisallow: /racing/'))
        self.assertEqual(client.get('/racing/report')[0], 'robots_skip')
        client.request.assert_called_once_with('/robots.txt')

    def test_resume_uses_private_checkpoint(self):
        http = Mock()
        html = (FIXTURES / 'rq_stewards.html').read_bytes()
        calendar = b'<a href="/racing/full-calendar/thoroughbred/meeting/doom/20260221">Meeting</a>'
        http.get.side_effect = [(200, calendar), (200, html), (200, calendar)]
        start = date(2026, 2, 21)
        state, commits = {}, []
        kwargs = dict(http=http, state=state, save=lambda files: commits.append(dict(files)), limit=3)
        with patch('operations.acquire_rq_form.months', return_value=[(2026, 2)]):
            collect(start, start, **kwargs)
            self.assertEqual(collect(start, start, **kwargs)['reports'], 1)
        self.assertEqual(len(commits), 1)
        self.assertEqual(json.loads(commits[0][COVERAGE])['rows'], 3)
        self.assertIn('stewards/2026-02-21/doom.json', commits[0])
        self.assertTrue(any(path.startswith('raw/rq-stewards/') for path in commits[0]))


if __name__ == '__main__':
    unittest.main()


class ColonLayoutAndInspectionAbandonment2021(unittest.TestCase):
    """29 Dec: four 2021 parse failures. Synthetic samples only (invented horses, no source text)."""

    @staticmethod
    def page(body):
        return ('<html><body><nav>Racing Calendar</nav><div class="cke_editable">'
                + ''.join(f'<p>{line}</p>' for line in body) + '</div></body></html>').encode()

    def test_colon_runner_lines_parse(self):
        raw = self.page([
            'QUEENSLAND RACING INTEGRITY COMMISSION', 'STEWARDS REPORT', 'SAMPLE RACE CLUB', '1st MARCH 2021',
            'WEATHER – Fine TRACK RATING – Good 4 RAIL – True', 'OFFICIALS', 'Chairman of Stewards – A. Person',
            'GENERAL', 'Nil',
            'Race 1: SAMPLE MAIDEN PLATE (1000 metres)',
            'ALPHA STAR: Slow to begin.', 'MAN, OH MAN: Raced wide throughout.',
            'Race 2: SAMPLE HANDICAP 1200 metres',
            'BETA’S DREAM: Began awkwardly and as a result was slow into stride.',
            'then hung out in the straight.', 'GAMMA ROCKET: Checked near the 600 metres.'])
        report = parse_report(raw)
        self.assertEqual(report['status'], 'stored')
        self.assertEqual([r['horse'] for r in report['races'][1]], ['ALPHA STAR', 'MAN, OH MAN'])
        self.assertEqual([r['horse'] for r in report['races'][2]], ['BETA’S DREAM', 'GAMMA ROCKET'])
        self.assertIn('hung out', report['races'][2][0]['comment'])
        self.assertIn('slow_or_awkward_begin', report['races'][2][0]['mentions'])
        self.assertIn('checked_hampered_crowded', report['races'][2][1]['mentions'])

    def test_colon_fallback_needs_two_races_and_skips_labels(self):
        raw = self.page(['QUEENSLAND RACING INTEGRITY COMMISSION', 'STEWARDS REPORT',
                         'Race 1: SAMPLE PLATE (1000 metres)', 'GENERAL: Nil.', 'ALPHA STAR: Slow to begin.'])
        self.assertEqual(parse_report(raw)['status'], 'parse_no_runner_rows')

    def test_pre_meeting_track_inspection_is_abandoned(self):
        raw = self.page(['QUEENSLAND RACING INTEGRITY COMMISSION', 'STEWARDS REPORT', 'SAMPLE TURF CLUB',
                         'SATURDAY 20 MARCH 2021', 'GENERAL',
                         'Following a track inspection at 6:30am today, Stewards deemed the track to be unsuitable '
                         'for racing due to heavy rain overnight.', 'Published subject to correction upon revision.'])
        report = parse_report(raw)
        self.assertEqual(report['status'], 'abandoned')
        self.assertIn('unsuitable for racing', report['status_reason'])


class MoreLayouts2021To2022(unittest.TestCase):
    """29 Dec round 2: six failures, Nov 2021–Jan 2022 gate. Synthetic samples only (invented horses)."""

    page = staticmethod(ColonLayoutAndInspectionAbandonment2021.page)
    HEAD = ['QUEENSLAND RACING INTEGRITY COMMISSION', 'STEWARDS REPORT', 'SAMPLE TURF CLUB', '2nd NOVEMBER 2021']

    def test_comma_runner_lines_with_comment_on_next_line(self):
        report = parse_report(self.page(self.HEAD + [
            'GENERAL', 'Race 1, Stewards permitted a rider change.',
            'Race 1: SAMPLE MAIDEN PLATE (1000 METRES)', 'ALPHA STAR, raced wide throughout.', 'BETA BOY,',
            'Stood flat footed and missed the start.',
            'Race 2: SAMPLE HANDICAP (1200 METRES)', 'GAMMA,slow into stride.']))
        self.assertEqual(report['status'], 'stored')
        self.assertEqual([r['horse'] for r in report['races'][1]], ['ALPHA STAR', 'BETA BOY'])
        self.assertIn('missed the start', report['races'][1][1]['comment'])
        self.assertEqual(report['races'][2][0]['horse'], 'GAMMA')

    def test_title_case_colon_names(self):
        report = parse_report(self.page(self.HEAD + [
            'Race 1: Sample Class B handicap 850M', 'God of Thunder: Raced wide throughout.', 'Fav’s Pick: Slow to begin.',
            'Race 2: Sample Maiden Plate 1000M', 'Luv A Sample: Was slow away.']))
        self.assertEqual([r['horse'] for r in report['races'][1]], ['God of Thunder', 'Fav’s Pick'])

    def test_split_race_heading_is_joined(self):
        report = parse_report(self.page(self.HEAD + [
            'Race 1: SAMPLE CUP QTIS 2-Y-O', 'Handicap 1200 metres', 'ALPHA – Hampered on jumping away.',
            'Race 2: SAMPLE PLATE 1000 metres', 'BETA – Raced wide.']))
        self.assertEqual(sorted(report['races']), [1, 2])
        self.assertEqual(report['races'][1][0]['horse'], 'ALPHA')

    def test_untitled_body_on_commission_page_and_junk_rows(self):
        raw = ('<html><body><p>Amended at the discretion of the Queensland Racing Integrity Commission (QRIC).</p>'
               '<div class="cke_editable">' + ''.join(f'<p>{l}</p>' for l in [
                   'SAMPLE PARK – SATURDAY 15 JANUARY 2022', 'Race 1: SAMPLE MAIDEN PLATE 1200 metres',
                   '1st- 9cents the win 8cents the place', 'ALPHA – Slow to begin.',
                   'Race 2: SAMPLE OPEN 1800 metres', 'Win Bets – BETA', 'GAMMA – Checked near the 900m.'])
               + '</div></body></html>').encode()
        report = parse_report(raw)
        self.assertEqual(report['status'], 'stored')
        self.assertEqual([r['horse'] for r in report['races'][1]], ['ALPHA'])
        self.assertEqual([r['horse'] for r in report['races'][2]], ['GAMMA'])


class LargeStateFile(unittest.TestCase):
    """30 Dec: state over 1 MB comes back from the contents API without content; read the blob by SHA."""

    def test_falls_back_to_blob(self):
        import base64, json, types
        from unittest.mock import patch
        from research import rq_stewards as rq
        body = base64.b64encode(json.dumps({'k': 1}).encode()).decode()

        def fake(args, **kw):
            if args[2].endswith('Monty-Private-Archive'):
                return types.SimpleNamespace(returncode=0, stdout='true\n', stderr='')
            if '/contents/' in args[2]:
                return types.SimpleNamespace(returncode=0, stdout='\tcafe\n', stderr='')
            self.assertTrue(args[2].endswith('/git/blobs/cafe'))
            return types.SimpleNamespace(returncode=0, stdout=body + '\n', stderr='')
        with patch.object(rq.subprocess, 'run', fake):
            self.assertEqual(rq.state_from_archive('token'), {'k': 1})
