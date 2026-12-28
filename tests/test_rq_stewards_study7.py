from datetime import date
import gzip
from hashlib import sha256
from unittest import TestCase
from unittest.mock import Mock, patch

from research import rq_stewards as rq
from research import rq_stewards_study7 as study


class Study7Backfill(TestCase):
    def test_all_dates_bounded_and_previous_months_kept(self):
        months = study.scoped_months()
        self.assertEqual((months[0], months[-1], len(months)), ('2020-05', '2023-12', 44))
        windows = [(a, b) for a, b in rq.quarter_windows() if a >= study.FIRST]
        self.assertEqual(len(windows), 15)
        self.assertEqual(windows[-1][1], study.LAST)
        http = Mock()
        inventory = {m: [m + '-01/test'] for m in months}
        study.discover(http, inventory)
        http.get.assert_not_called()
        inventory['2023-12'] = ['2024-01-01/test']
        with self.assertRaisesRegex(ValueError, 'escaped'):
            study.discover(http, inventory)

    def test_resume_chunk_uses_retained_reports_and_skips_accepted(self):
        start, end = date(2020, 5, 1), date(2020, 5, 31)
        keys = ['2020-05-01/' + code for code in ('aa', 'bb', 'cc')]
        state = {keys[0]: {'status': 'stored'}}
        mock = Mock()
        mock.get.return_value = (200, b'synthetic')
        doc = dict(races={'1': [dict(mentions=[])]}, header={})
        requested = set()
        saves = Mock()
        with patch.object(rq, 'parse_report', side_effect=lambda _: {**doc}):
            with self.assertRaises(rq.ReportLimit):
                rq.collect(start, end, http=mock, state=state, save=saves, limit=1,
                           inventories={'2020-05': keys}, attempted_keys=requested,
                           retained=lambda key, _: b'existing' if key == keys[1] else None)
            rq.collect(start, end, http=mock, state=state, save=saves, limit=1,
                       inventories={'2020-05': keys}, attempted_keys=requested)
        self.assertEqual(mock.get.call_count, 1)
        self.assertIn('/cc/', mock.get.call_args.args[0])
        self.assertEqual(sum(row['status'] == 'stored' for row in state.values()), 3)

    def test_raw_replay_requires_exact_hash_and_key(self):
        raw = b'synthetic'
        key = '2020-05-01/test'
        path = f'raw/rq-stewards/{key}-{sha256(raw).hexdigest()}.html.gz'
        entry = dict(status='parse_no_runner_rows', evidence_path=path)
        reader = Mock(return_value=gzip.compress(raw))
        replay = study.retained_reader(reader)
        self.assertIsNone(replay('2021-05-01/test', entry))
        reader.assert_not_called()
        self.assertEqual(replay(key, entry), raw)
        reader.return_value = gzip.compress(b'bad digest')
        with self.assertRaisesRegex(RuntimeError, 'hash mismatch'):
            replay(key, entry)

    def test_counts_unknown_denominator_and_unresolved_parse_failure(self):
        keys = ['2023-12-01/' + code for code in ('aa', 'bb', 'cc', 'dd')]
        state = dict(zip(keys, [dict(status='stored'), dict(status='no_report', classification_verified=True),
                               dict(status='parse_no_runner_rows'), dict(status='no_report')]))
        totals = study.coverage(state, {'2023-12': keys}, False)['2023']
        self.assertEqual((totals['expected'], totals['discovered'], totals['no_report'],
                          totals['parse_failures'], totals['still_missing']), (None, 4, 1, 1, 2))

    def test_multi_window_stops_after_existing_acceptance_gate(self):
        from datetime import timedelta
        state = {}
        for offset in range(262):
            day = (date(2020, 1, 1) + timedelta(days=offset % 121)).isoformat()
            state[f'{day}/{offset:03}'] = {'status': 'stored'}
        jan_keys = sorted(k for k in state if k.startswith('2020-01-'))
        for k in jan_keys[44:]:
            del state[k]
        for k in jan_keys[35:39]:
            state[k] = {'status': 'abandoned'}
        for k in jan_keys[39:44]:
            state[k] = {'status': 'trial'}
        spring_keys = sorted(k for k in state if k[:10] >= '2020-02-01')
        if len(spring_keys) < 218:
            state.update({f'2020-03-01/synthetic{i}': {'status': 'stored'} for i in range(218 - len(spring_keys))})
        else:
            for k in spring_keys[218:]:
                del state[k]
        inventories = {m: [m + '-01/test'] for m in study.scoped_months()}
        save, notice, http = Mock(), Mock(), Mock(robots_sha256='test')
        with patch.object(rq, 'collect') as collect, patch.object(rq, 'check_quarter', side_effect=[
                None, SystemExit('test parser gate')]):
            with self.assertRaisesRegex(SystemExit, 'test parser gate'):
                study.run(state=state, inventories=inventories, get_receipt=lambda a, _: (
                    dict(accepted=True, coverage={'meetings': 218}) if a < study.FIRST else {}),
                    read=Mock(), save=save, http=http, limit=180, reset_robots=Mock(), announce=notice)
        self.assertEqual([call.args[0] for call in collect.call_args_list],
                         [date(2020, 5, 1), date(2020, 8, 1)])
        self.assertIn('1/15', notice.call_args.args[0])

    def test_synthetic_2020_layouts_and_official_postponement(self):
        from pathlib import Path
        fixtures = Path(__file__).with_name('fixtures')
        for kind in ('structures', 'caps'):
            raw = (fixtures / f'rq_stewards_historical_{kind}.html').read_bytes()
            rows = rq.parse_report(raw)['races']
            self.assertEqual([r['horse'] for group in rows.values() for r in group], ['TEST BIRD', 'TEST FISH'])
            self.assertIn('slow_or_awkward_begin', rows[1][0]['mentions'])
        raw = (fixtures / 'rq_stewards_historical_postponement.html').read_bytes()
        self.assertEqual(rq.parse_report(raw)['status'], 'abandoned')

    def test_gate_diagnostic_reports_window_rates_and_cap(self):
        start, end = date(2020, 8, 1), date(2020, 10, 31)
        keys = [f'2020-08-01/{i}' for i in range(25)]
        state = {key: dict(status='stored') for key in keys[:23]}
        state[keys[23]] = dict(status='parse_no_runner_rows')
        with self.assertRaisesRegex(SystemExit, r'2020-08-01 to 2020-10-31.*4.17%.*cap 2%.*8.00%.*cap 5%'):
            rq.check_quarter(state, start, end, expected=keys)
