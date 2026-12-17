"""Owner simple scorecard, individual race publications and the cached re-settle (synthetic data)."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from operations.race_publications import individual_picks
from operations.scorecard import settle_bet
from operations.scorecard_simple import build, render, summarise


def race(bet='TRIFECTA BOXED', legs=(3, 2, 1), roughies=(), single=True):
    model = dict(status='SCORED', progression_bet_type=bet,
                 ordered_selections=[dict(number=str(n), odds=2.0 + i) for i, n in enumerate(legs)],
                 roughies=[dict(number=str(n), odds=12.0) for n in roughies])
    return dict(meeting='Rosehill', race='4', single_race_assessment=single, models=dict(V6=model, V7=model))


def write(run_dir, v6, v7):
    files = {}
    for name, text in (('combined-assessments.txt', v6), ('research-slip.txt', v7)):
        if text is not None:
            (run_dir / name).write_text(text)
            files[name] = hashlib.sha256(text.encode()).hexdigest()
    return files


SLIP = 'ROSEHILL\nR4  T\n  #3 A  $1.95\n  #2 B  $2.25\n  #1 C  $9.50\n'


class IndividualPublications(unittest.TestCase):
    def picks(self, forecast, v6=SLIP, v7=SLIP, run='47472307802-1-507', hashes=True):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / run
            run_dir.mkdir()
            files = write(run_dir, v6, v7)
            return list(individual_picks(run_dir, forecast, files if hashes else None))

    def test_published_trifecta_and_v7_roughie_only_in_ruffies_block(self):
        forecast = dict(races=[race(roughies=(3, 7))])
        picks = self.picks(forecast, v7=SLIP + '\nRUFFIES\nR4  R  Rosehill\n  #7 D  $12.00\n')
        self.assertEqual([(m, k) for m, k, _ in picks], [('V6', 'best'), ('V7', 'best'), ('V7', 'roughie')])
        self.assertEqual([s['number'] for s in picks[0][2]['selections']], [3, 2, 1])
        self.assertEqual(picks[2][2]['number'], 7)  # #3 is a trifecta leg, not a published roughie

    def test_nothing_published_counts_nothing(self):
        self.assertEqual(self.picks(dict(races=[race()]), v6='No current selections', v7=None), [])
        self.assertEqual(self.picks(dict(races=[race()]), v6='Prices expired — no current selections', v7=None), [])
        self.assertEqual(self.picks(dict(races=[race(single=False)])), [])          # daily bundle race
        self.assertEqual(self.picks(dict(races=[race()]), run='45931603064-1-272'), [])  # staging

    def test_slip_must_show_every_leg_and_match_receipt(self):
        self.assertEqual(self.picks(dict(races=[race()]), v6='R4  T\n #3 A\n #2 B\n', v7=None), [])
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / 'r'
            run_dir.mkdir()
            files = write(run_dir, SLIP, None)
            (run_dir / 'combined-assessments.txt').write_text(SLIP + '#9 tampered')
            self.assertEqual(list(individual_picks(run_dir, dict(races=[race()]), files)), [])

    def test_bb_is_a_best_bet_win(self):
        picks = self.picks(dict(races=[race('BB', (5,))]), v6='R4  BB\n  #5 A  $4.20\n', v7=None)
        self.assertEqual((picks[0][2]['primary_number'], 'assessment_type' in picks[0][2]), (5, False))


class Settlement(unittest.TestCase):
    def test_non_finisher_is_unplaced_not_unknown(self):
        result = dict(status='final', non_finishers=[5],
                      placings=[dict(number=2, position=1, sp=2.15), dict(number=9, position=2)],
                      dividends=dict(exotics=[dict(code='QN', amount=9.0)]))
        self.assertEqual(settle_bet(result, 'QUINELLA BOXED', [2, 5]), ('MISS', 1.0, 0.0))
        self.assertEqual(settle_bet(result, 'WIN', [5]), ('LOSE', 1.0, 0.0))


def row(source, kind, bet, outcome, stake, ret, model='V6', race_no='1', numbers=(1,)):
    return dict(model=model, source=source, kind=kind, bet=bet, outcome=outcome, stake=stake,
                hypothetical_return=ret, meeting='Gosford', race=race_no, numbers=list(numbers))


class SimpleScorecard(unittest.TestCase):
    ROWS = [row('overlay', 'best', 'TRIFECTA BOXED', 'HIT', 6.0, 30.0, race_no='1', numbers=(1, 2, 3)),
            row('overlay', 'best', 'QUINELLA BOXED', 'MISS', 1.0, 0.0, race_no='2', numbers=(1, 2)),
            row('overlay', 'best', 'QUINELLA BOXED', 'VOID', 0.0, 0.0, race_no='3', numbers=(1, 2)),
            row('overlay', 'roughie', 'WIN', 'WIN', 1.0, 12.0, race_no='4'),
            row('overlay', 'roughie', 'WIN', 'UNSETTLED', 0.0, 0.0, race_no='5'),
            row('baseline', 'roughie', 'WIN', 'WIN', 1.0, 50.0, race_no='6'),          # unpublished research
            row('market_favourite', 'best', 'WIN', 'WIN', 1.0, 2.0, race_no='1'),      # benchmark
            row('individual', 'best', 'TRIFECTA BOXED', 'HIT', 6.0, 30.0, race_no='1', numbers=(3, 2, 1)),
            row('individual', 'best', 'QUINELLA BOXED', 'MISS', 1.0, 0.0, race_no='7'),
            row('overlay', 'roughie', 'WIN', 'LOSE', 1.0, 0.0, model='V7', race_no='4')]

    def test_counting_rules(self):
        s = summarise(self.ROWS)
        daily = s['daily']['V6']
        self.assertEqual(daily['rows']['best_bets'], dict(winners=1, settled=2, selections=3, strike_rate=0.5,
                                                          pending=0, dividend_pending=0, refunds=1))
        self.assertEqual(daily['rows']['trifectas']['winners'], 1)      # box = one selection
        self.assertEqual(daily['rows']['roughies']['settled'], 1)       # pending excluded
        self.assertEqual((daily['pending'], daily['refunds']), (1, 1))
        self.assertEqual(daily['exotic'], dict(staked=7.0, returned=30.0, net=23.0, roi=round(23 / 7, 4)))
        self.assertEqual(daily['win'], dict(staked=1.0, returned=12.0, net=11.0, roi=11.0))
        self.assertEqual(s['individual']['V6']['rows']['best_bets']['settled'], 2)
        # The Gosford R1 trifecta is in both lists: kept in each table, counted once overall.
        self.assertEqual(s['consolidated']['V6']['shared_selections'], 1)
        self.assertEqual(s['consolidated']['V6']['total']['staked'], 9.0)
        self.assertEqual(s['daily']['V7']['win']['net'], -1.0)          # engines never combined

    def test_consolidated_counts_new_publications_once_across_tiers_and_dates(self):
        sweet = dict(row('sweet_spot', 'best', 'WIN', 'WIN', 1, 5),
                     confidence_arrow='→', sweet_spot_tier='STANDARD')
        individual = row('individual_win', 'best', 'WIN', 'WIN', 1, 5)
        exotic = row('explicit_exotic', 'best', 'QUINELLA BOXED', 'HIT_NO_DIVIDEND', 1, 0,
                     race_no='2', numbers=(1, 2))
        research = row('baseline', 'best', 'WIN', 'WIN', 1, 100, race_no='3')
        cards = {'2026-12-16': {'rows': [sweet, individual, exotic, research]},
                 '2026-12-17': {'rows': [sweet]}}
        total = build(cards)['periods']['lifetime']['consolidated']['V6']
        self.assertEqual(total['win'], dict(staked=2, returned=10, net=8, roi=4))
        self.assertEqual(total['exotic']['staked'], 0)
        self.assertEqual((total['shared_selections'], total['dividend_pending']), (1, 1))

    def test_hit_awaiting_dividend_is_a_winner_but_not_money(self):
        rows = [row('individual', 'best', 'TRIFECTA BOXED', 'HIT_NO_DIVIDEND', 6.0, 0.0, numbers=(1, 2, 3)),
                row('individual', 'best', 'TRIFECTA BOXED', 'MISS', 6.0, 0.0, race_no='2', numbers=(1, 2, 3))]
        card = summarise(rows)['individual']['V6']
        self.assertEqual((card['rows']['trifectas']['winners'], card['rows']['trifectas']['settled']), (1, 2))
        self.assertEqual((card['dividend_pending'], card['exotic']['staked']), (1, 6.0))
        text = render(build({'2026-12-05': dict(date='2026-12-05', rows=rows)}))
        self.assertIn('Dividend due 1', text)

    def test_build_periods_and_render(self):
        cards = {'2026-12-05': dict(date='2026-12-05', rows=self.ROWS, created_at='2026-12-05T13:00:00+00:00'),
                 '2026-12-07': dict(date='2026-12-07', rows=[self.ROWS[3]], created_at='2026-12-07T13:00:00+00:00')}
        simple = build(cards)
        self.assertIn('weekly/2026-W49', simple['periods'])
        self.assertIn('No scorecard yet for 2026-12-06.', simple['notes'])
        self.assertIn('1 result(s) pending.', simple['notes'])
        text = render(simple, 'lifetime', simple['notes'])
        self.assertLess(text.index('V6 OFFICIAL · Daily'), text.index('V6 OFFICIAL · Individual'))
        self.assertLess(text.index('V6 OFFICIAL · Individual'), text.index('V7 RESEARCH'))
        self.assertEqual(text.count('Trifectas     1/1    100%'), 2)
        self.assertNotIn('baseline', text.lower())
        self.assertNotIn('favourite', text.lower())


class CachedResettle(unittest.TestCase):
    def test_new_scorer_version_resettles_once_from_unchanged_snapshot(self):
        from operations import private_delivery, scorecard
        day = '2026-12-05'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / 'runs' / day / '47472307802-1-507'
            run.mkdir(parents=True)
            forecast = json.dumps(dict(races=[race()])).encode()
            (run / 'forecast.json').write_bytes(forecast)
            files = write(run, SLIP, SLIP)
            (run / 'receipt.json').write_text(json.dumps(dict(
                date=day, run_id=run.name, forecast_sha256=hashlib.sha256(forecast).hexdigest(), files=files)))
            inputs = root / 'inputs'
            inputs.mkdir()
            snapshot = json.dumps(dict(date=day, country='AU', source_reference='fixture', results=[dict(
                country='AU', status='final', venue='Rosehill', race_number=4,
                placings=[dict(number=n, position=p) for p, n in enumerate((3, 2, 1, 4), 1)],
                dividends=dict(exotics=[dict(code='TF', amount=8.4, source='fixture')]))])).encode()
            (inputs / f'{day}.json').write_bytes(snapshot)
            (root / 'scorecards').mkdir()
            old = dict(date=day, rows=[], scorer='monty.scorer.v1',
                       results_snapshot_sha256=hashlib.sha256(snapshot).hexdigest(),
                       receipt_hashes={run.name: hashlib.sha256((run / 'receipt.json').read_bytes()).hexdigest()})
            (root / 'scorecards' / f'{day}.json').write_text(json.dumps(old))
            writes = []

            def commit(files, message):
                writes.append(files)
                for name, body in files.items():
                    (root / name).write_bytes(body)
            sink = mock.Mock()
            sink.return_value.commit.side_effect = commit
            with mock.patch.object(private_delivery, 'Sink', sink), \
                    mock.patch.object(scorecard, 'fetch_results', side_effect=AssertionError('provider called')):
                scorecard.main([tmp, '--cached-results', str(inputs)])
                scorecard.main([tmp, '--cached-results', str(inputs)])
            self.assertEqual(len(writes), 1)
            rows = json.loads(writes[0][f'scorecards/{day}.json'])['rows']
            self.assertEqual(sorted((r['model'], r['source'], r['outcome'], r['stake'], r['hypothetical_return'])
                                    for r in rows),
                             [('V6', 'individual', 'HIT', 6.0, 8.4), ('V7', 'individual', 'HIT', 6.0, 8.4)])
            cumulative = json.loads(writes[0]['scorecards/cumulative.json'])
            self.assertEqual(cumulative['simple']['periods']['lifetime']['individual']['V6']['rows']
                             ['trifectas']['winners'], 1)
            self.assertIn('MONTY SCORECARD', writes[0]['scorecards/latest.md'].decode())


if __name__ == '__main__':
    unittest.main()
