"""Abandonment, scratching, dead-heat settlement and official results conversion (synthetic data)."""
import unittest

from operations.official_results import parse_meeting, snapshot
from operations.scorecard import index_results, score, settle_bet
from operations.scorecard_rollup import rollup

ROW = ("<tr class='{cls}'><td><img/></td><td><span class='Finish'>{fin}</span></td><td>{no}</td>"
       "<td class='horse'><a>{horse}</a></td><td>T</td><td>J</td><td>{margin}</td><td>1</td>"
       "<td>56kg</td><td></td><td>{sp}</td></tr>")


def page(*races):
    body = ''
    for number, rows, abandoned in races:
        body += f'<h3>Race {number} - 1:00PM Synthetic Handicap (1200 METRES)</h3><p>Conditions.</p>'
        if abandoned:
            body += 'Race Abandoned.'
            continue
        body += "<table class='race-strip-fields'><tr><th>Finish</th></tr>"
        body += ''.join(ROW.format(**r) for r in rows) + '</table>'
    return ('<html>Race 1 - 1:00PM index ' + body + '</html>').encode()


FINAL = [dict(cls='EvenRow', fin='1', no='4', horse='ALPHA (NZ)', margin='', sp='$5.50'),
         dict(cls='OddRow', fin='2', no='2', horse='BRAVO', margin='0.5L', sp='$3F'),
         dict(cls='EvenRow', fin='3', no='7e', horse='CHARLIE', margin='1L', sp='$9'),
         dict(cls='OddRow Scratched', fin='', no='9', horse='DELTA', margin='', sp='')]


class OfficialSettlement(unittest.TestCase):
    def test_parse_final_scratched_and_abandoned(self):
        races = parse_meeting(page((1, FINAL, False), (2, [], True)).decode())
        self.assertTrue(races[2]['abandoned'])
        runners = races[1]['runners']
        self.assertEqual([(r['number'], r['finish'], r['sp']) for r in runners if not r['scratched']],
                         [(4, '1', 5.5), (2, '2', 3.0), (7, '3', 9.0)])
        self.assertEqual([r['number'] for r in runners if r['scratched']], [9])

    def test_snapshot_settles_through_existing_scorer(self):
        snap = snapshot('2026-12-05', [('Gosford', 'https://example.invalid/r', page((1, FINAL, False), (2, [], True)))])
        self.assertEqual((snap['date'], snap['country'], snap['truncated']), ('2026-12-05', 'AU', False))
        self.assertEqual(len(snap['sources'][0]['sha256']), 64)
        races = index_results(snap['results'])
        first, abandoned = races[('GOSFORD', '1')], races[('GOSFORD', '2')]
        self.assertEqual(settle_bet(first, 'WIN', [4]), ('WIN', 1.0, 5.5))   # official SP fallback
        self.assertEqual(settle_bet(first, 'WIN', [9]), ('VOID', 0.0, 0.0))  # scratched: refund
        self.assertEqual(settle_bet(first, 'QUINELLA BOXED', [4, 2])[0], 'HIT_NO_DIVIDEND')
        self.assertEqual(settle_bet(first, 'QUINELLA BOXED', [4, 7]), ('MISS', 1.0, 0.0))
        self.assertEqual(settle_bet(abandoned, 'TRIFECTA BOXED', [1, 2, 3]), ('VOID', 0.0, 0.0))

    def test_supplied_dividend_must_name_source(self):
        with self.assertRaises(ValueError):
            snapshot('2026-12-05', [('Gosford', 'u', page((1, FINAL, False)))],
                     {('Gosford', 1): [dict(code='QN', amount=7.0)]})
        snap = snapshot('2026-12-05', [('Gosford', 'u', page((1, FINAL, False)))],
                        {('Gosford', 1): [dict(code='QN', amount=7.0, source='named')]})
        self.assertEqual(settle_bet(index_results(snap['results'])[('GOSFORD', '1')], 'QUINELLA BOXED', [2, 4]),
                         ('HIT', 1.0, 7.0))

    def test_scratched_box_leg_refunds_only_affected_combinations(self):
        race = dict(status='final', scratched=[9], placings=[dict(number=4, position=1), dict(number=2, position=2),
                                                             dict(number=7, position=3)],
                    dividends=dict(exotics=[dict(code='QN', amount=6.0)]))
        self.assertEqual(settle_bet(race, 'QUINELLA BOXED', [4, 2, 9]), ('HIT', 1.0, 6.0))
        self.assertEqual(settle_bet(race, 'TRIFECTA BOXED', [4, 2, 9]), ('VOID', 0.0, 0.0))

    def test_dead_heat_for_first_halves_the_dividend(self):
        race = dict(status='final', placings=[dict(number=4, position=1, sp=2.6), dict(number=8, position=1, sp=2.7),
                                              dict(number=1, position=3)])
        self.assertEqual(settle_bet(race, 'WIN', [4]), ('WIN', 1.0, 1.3))
        self.assertEqual(settle_bet(race, 'WIN', [1]), ('LOSE', 1.0, 0.0))

    def test_void_is_resolved_but_excluded_from_strike_and_stake(self):
        base = dict(model='V6', source='overlay', kind='roughie', bet='WIN', odds=12, qualification='STANDARD',
                    meeting='A', race='1')
        rows = [dict(base, outcome='LOSE', stake=1, hypothetical_return=0, scheduled_start='2026-12-05T01:00Z'),
                dict(base, outcome='VOID', stake=0, hypothetical_return=0, scheduled_start='2026-12-05T02:00Z'),
                dict(base, outcome='LOSE', stake=1, hypothetical_return=0, scheduled_start='2026-12-05T03:00Z'),
                dict(base, outcome='WIN', stake=1, hypothetical_return=12, scheduled_start='2026-12-05T04:00Z'),
                dict(base, outcome='LOSE', stake=1, hypothetical_return=0, scheduled_start='2026-12-05T05:00Z')]
        group = rollup({'2026-12-05': dict(date='2026-12-05', rows=list(reversed(rows)))})['groups'][
            'lifetime | V6 | overlay | roughie | WIN | STANDARD']
        self.assertEqual((group['settled'], group['void'], group['unresolved'], group['stake']), (4, 1, 0, 4))
        self.assertEqual((group['longest_losing_streak'], group['max_drawdown']), (2, 2.0))
        self.assertEqual(group['average_winning_return'], 12)

    def test_receipt_rows_supersede_engine_less_legacy_rows(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest import mock
        from operations import private_delivery, scorecard
        pick = dict(meeting='Gosford', race='1', number='4', qualification='STANDARD')
        receipt = dict(schema='monty.private-delivery-receipt.v1', date='2026-12-05', run_id='r1',
                       daily_roughie_tracking=dict(V6=[pick], V7=[pick]))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / 'runs' / '2026-12-05' / 'r1'
            run.mkdir(parents=True)
            forecast = json.dumps(dict(races=[])).encode()
            (run / 'forecast.json').write_bytes(forecast)
            import hashlib
            receipt['forecast_sha256'] = hashlib.sha256(forecast).hexdigest()
            (run / 'receipt.json').write_text(json.dumps(receipt))
            legacy = dict(run='r1', source='overlay', kind='roughie', meeting='Gosford', race='1', bet='WIN',
                          numbers=[4], qualification='STANDARD', odds=None, outcome='UNSETTLED', stake=0,
                          hypothetical_return=0)
            (root / 'scorecards').mkdir()
            (root / 'scorecards' / '2026-12-05.json').write_text(json.dumps(dict(date='2026-12-05', rows=[legacy])))
            inputs = root / 'inputs'
            inputs.mkdir()
            (inputs / '2026-12-05.json').write_text(json.dumps(
                snapshot('2026-12-05', [('Gosford', 'u', page((1, FINAL, False)))])))
            written = {}
            sink = mock.Mock()
            sink.return_value.commit.side_effect = lambda files, message: written.update(files)
            with mock.patch.object(private_delivery, 'Sink', sink):
                scorecard.main([tmp, '--rescore', '2026-12-05', '--cached-results', str(inputs)])
            rows = json.loads(written['scorecards/2026-12-05.json'])['rows']
        self.assertEqual(sorted((r['model'], r['outcome'], r['hypothetical_return']) for r in rows),
                         [('V6', 'WIN', 5.5), ('V7', 'WIN', 5.5)])

    def test_late_cached_run_corrects_settled_days_in_one_invocation(self):
        import hashlib
        import json
        import tempfile
        from pathlib import Path
        from unittest import mock
        from operations import private_delivery, scorecard
        scratched = [dict(cls='EvenRow', fin='1', no='4', horse='ALPHA', margin='', sp='$5.50'),
                     dict(cls='OddRow', fin='2', no='2', horse='BRAVO', margin='1L', sp='$3'),
                     dict(cls='EvenRow Scratched', fin='', no='9', horse='DELTA', margin='', sp='')]
        with tempfile.TemporaryDirectory() as tmp:
            root, inputs = Path(tmp), Path(tmp) / 'inputs'
            (root / 'scorecards').mkdir()
            inputs.mkdir()
            for day in ('2026-12-01', '2026-12-02'):
                run = root / 'runs' / day / 'r1'
                run.mkdir(parents=True)
                forecast = b'{"races":[]}'
                (run / 'forecast.json').write_bytes(forecast)
                pick = dict(meeting='Gosford', race='1', number='9', qualification='RELAXED')
                (run / 'receipt.json').write_text(json.dumps(dict(
                    date=day, run_id='r1', forecast_sha256=hashlib.sha256(forecast).hexdigest(),
                    daily_roughie_tracking=dict(V6=[pick]))))
                legacy = dict(run='r1', model='V6', source='overlay', kind='roughie', meeting='Gosford', race='1',
                              bet='WIN', numbers=[9], qualification='RELAXED', odds=12, outcome='LOSE', stake=1.0,
                              hypothetical_return=0.0)
                (root / 'scorecards' / f'{day}.json').write_text(json.dumps(dict(date=day, rows=[legacy])))
                (inputs / f'{day}.json').write_text(json.dumps(
                    snapshot(day, [('Gosford', 'u', page((1, scratched, False)))])))
            written = []
            sink = mock.Mock()
            sink.return_value.commit.side_effect = lambda files, message: written.append(files)
            with mock.patch.object(private_delivery, 'Sink', sink), \
                    mock.patch.object(scorecard, 'fetch_results', side_effect=AssertionError('provider called')):
                scorecard.main([tmp, '--cached-results', str(inputs)])
                self.assertEqual(len(written), 2)  # both settled days corrected in one free run
                for files in written:
                    for name, body in files.items():
                        (root / name).parent.mkdir(parents=True, exist_ok=True)
                        (root / name).write_bytes(body)
                    day = next(n for n in files if n.startswith('scorecards/') and n.endswith('.json') and n[-15:-5].startswith('2026'))
                    self.assertEqual(json.loads(files[day])['rows'][0]['outcome'], 'VOID')
                scorecard.main([tmp, '--cached-results', str(inputs)])
                self.assertEqual(len(written), 2)  # unchanged snapshots: no further write


if __name__ == '__main__':
    unittest.main()
