import json
from unittest import TestCase

from operations.publication_scorecard import digest, publication_scorecard


class PublicationTests(TestCase):
    def fixture(self):
        files, anchors = {}, []
        for i, runner, odds, minute in ((1, 1, 4, '03'), (2, 2, 3, '04')):
            run, day, commit = str(i), '2026-12-06', str(i) * 40
            base = f'runs/{day}/{run}/'
            forecast = dict(date=day, run_id=run, valid_until=f'{day}T00:06:00Z',
                            races=[dict(country='AU', meeting='Test', race=1,
                                        captured_at=f'{day}T00:02:00Z',
                                        price_observed_at=f'{day}T00:01:00Z',
                                        scheduled_start=f'{day}T00:10:00Z')])
            forecast_raw = json.dumps(forecast).encode()
            pick = dict(country='AU', meeting='Test', race=1, primary_number=runner,
                        selections=[dict(number=runner, odds=odds, horse='A', bookmaker='TAB')])
            receipt = dict(date=day, run_id=run, forecast_sha256=digest(forecast_raw),
                           daily_best_bet_tracking={'V6': [pick], 'V7': [pick]})
            receipt_raw = json.dumps(receipt).encode()
            files[commit, base + 'forecast.json'] = forecast_raw
            files[commit, base + 'receipt.json'] = receipt_raw
            anchors.append(dict(run=run, date=day, commit=commit, receipt_sha256=digest(receipt_raw),
                                published_at=f'{day}T00:{minute}:00Z'))
        return anchors, files

    def test_first_publication_and_compatible_closing_line(self):
        anchors, files = self.fixture()
        quote = dict(run='1', meeting='Test', race=1, number=1, horse='A', bookmaker='TAB',
                     basis='FINAL_PRE_JUMP_FIXED_WIN', status='VERIFIED_DEDUCTION_ADJUSTED',
                     adjusted_taken=3.6, odds=3.0, observed_at='2026-12-06T00:09:40Z',
                     actual_jump='2026-12-06T00:10:00Z')
        race = dict(meeting='Test', race=1, race_id='race-a', runners=[
            dict(number=1, name='A', scratched=False, books={'tab': dict(
                last_update='2026-12-06T00:01:00Z', stale=False, win_price=4)}),
            dict(number=2, name='B', scratched=False, books={'tab': dict(
                last_update='2026-12-06T00:01:00Z', stale=False, win_price=2)})])
        summary = dict(schema='monty.quote-summary.v2', run_id='1',
                       read_at='2026-12-06T00:02:00Z', races=[race],
                       content_sha256=digest(json.dumps([race], sort_keys=True, separators=(',', ':')).encode()))
        rows, groups = publication_scorecard(reversed(anchors), lambda *k: files[k], [], [quote], [summary])
        self.assertEqual(rows[0]['decision_market']['same_book_favourites'], [2])
        missing, _ = publication_scorecard(anchors, lambda *k: files[k], [], [quote])
        self.assertEqual(missing[0]['closing_line']['status'], 'MISSING_MATCHED_DECISION_QUOTE')
        self.assertEqual([(r['model'], r['run'], r['numbers']) for r in rows],
                         [('V6', '1', [1]), ('V7', '1', [1])])
        self.assertAlmostEqual(groups['V6 | overlay | best | WIN | STANDARD']['closing_line']['mean_clv'], .2)
        rows, _ = publication_scorecard(anchors, lambda *k: files[k], [], [dict(quote, bookmaker='Other')], [summary])
        self.assertEqual(rows[0]['closing_line']['status'], 'MISSING_COMPATIBLE_CLOSE')

    def test_replaced_receipt_is_rejected(self):
        anchors, files = self.fixture()
        files['1' * 40, 'runs/2026-12-06/1/receipt.json'] += b' '
        with self.assertRaisesRegex(ValueError, 'receipt hash'):
            publication_scorecard(anchors, lambda *k: files[k], [])

    def test_expired_publication_is_excluded(self):
        anchors, files = self.fixture()
        anchors[0]['published_at'] = '2026-12-06T00:06:00Z'
        rows, _ = publication_scorecard(anchors, lambda *k: files[k], [])
        self.assertEqual({r['run'] for r in rows}, {'2'})

    def test_github_anchor_binds_public_bytes_and_rejects_edits(self):
        from operations.publication_scorecard import github_publication_anchor

        day, run, ref = '2026-12-06', '123-1-22', 'a' * 40
        private = dict(repository='Spankman/Monty-Private-Archive', commit=ref,
                       receipt_path=f'runs/{day}/{run}/receipt.json', receipt_sha256='b' * 64)
        forecast = json.dumps(dict(date=day, run_id=run, private_delivery=private)).encode()
        body = '\n'.join(['<!-- monty-request:22:terminal -->', f'Run: `{run}`',
                          '**PRIVATE RESULTS AVAILABLE**',
                          f"Private receipt SHA-256: `{private['receipt_sha256']}`",
                          f'Forecast SHA-256: `{digest(forecast)}`'])
        stamp = f'{day}T00:01:00Z'
        comment = dict(id=1, user=dict(login='github-actions[bot]', id=41898282, type='Bot'),
                       body=body, created_at=stamp, updated_at=stamp)
        anchor = github_publication_anchor(comment, 22, day, lambda *_: forecast)
        self.assertEqual(anchor['commit'], ref)
        self.assertEqual(anchor['published_at'], f'{day}T00:01:00+00:00')
        with self.assertRaisesRegex(ValueError, 'Edited'):
            github_publication_anchor(dict(comment, updated_at=f'{day}T00:02:00Z'),
                                      22, day, lambda *_: forecast)
        with self.assertRaisesRegex(ValueError, 'forecast hash'):
            github_publication_anchor(comment, 22, day, lambda *_: forecast + b' ')

    def test_official_settlement_requires_matching_active_runner(self):
        anchors, files = self.fixture()
        result = dict(date='2026-12-06', country='AU', venue='Test', race_number=1,
                      status='final', settlement_verification='OFFICIAL_MATCHED',
                      scratchings_verified=True,
                      placings=[dict(number=1, horse='A', position=1, sp=3)])
        for evidence, outcome in ((result, 'WIN'),
                                  (dict(result, scratchings_verified=False), 'UNSETTLED'),
                                  (dict(result, placings=[dict(number=1, horse='Different', position=1)]),
                                   'UNSETTLED')):
            rows, _ = publication_scorecard(anchors, lambda *k: files[k], [evidence])
            self.assertEqual({row['outcome'] for row in rows}, {outcome})

    def test_missing_evidence_changes_published_cohort_conclusion(self):
        from operations.publication_scorecard import add_missing_evidence_sensitivity

        head = dict(model='V6', source='overlay', kind='best', qualification='STANDARD',
                    bet='WIN', numbers=[1])
        rows = [dict(head, outcome='WIN', hypothetical_return=9, closing_line={'clv': .1})]
        rows += [dict(head, outcome='LOSE', hypothetical_return=0, closing_line={'clv': 0})] * 7
        rows += [dict(head, outcome='UNSETTLED', hypothetical_return=0, closing_line={})] * 2
        name = 'V6 | overlay | best | WIN | STANDARD'
        groups = {name: {}, 'V6 | overlay | best | ALL | ALL': {}}
        add_missing_evidence_sensitivity(rows, groups)
        result = groups[name]['missing_evidence_sensitivity']
        self.assertEqual(result['unresolved_stake'], 2)
        self.assertAlmostEqual(result['settled_only_roi'], .125)
        self.assertAlmostEqual(result['loss_scenario_roi'], -.1)
        self.assertEqual(result['unresolved_return_to_break_even'], 1)
        self.assertEqual(result['beat_close_share_bounds'], [.1, .3])

    def test_missing_exotic_dividend_keeps_full_box_stake_unresolved(self):
        from operations.publication_scorecard import add_missing_evidence_sensitivity

        row = dict(model='V7', source='baseline', kind='best', qualification='RELAXED',
                   bet='TRIFECTA BOXED', numbers=[1, 2, 3], outcome='HIT_NO_DIVIDEND',
                   hypothetical_return=0, closing_line={})
        key = 'V7 | baseline | best | TRIFECTA BOXED | RELAXED'
        groups = {key: {}, 'V7 | baseline | best | ALL | ALL': {}}
        add_missing_evidence_sensitivity([row], groups)
        result = groups[key]['missing_evidence_sensitivity']
        self.assertEqual(result['unresolved_stake'], 6)
        self.assertIsNone(result['settled_only_roi'])
        self.assertEqual(result['loss_scenario_roi'], -1)

    def test_favourite_baseline_requires_unique_favourite_and_identical_field(self):
        from operations.publication_scorecard import favourite_baseline

        decision = dict(same_book_favourites=[1], favourite_probability=.6,
                        active_field=[(1, 'a'), (2, 'b')])
        result = dict(placings=[dict(number=1, horse='A', position=2),
                                dict(number=2, horse='B', position=1)])
        row = favourite_baseline(decision, result)
        self.assertEqual(row['observed_win'], 0)
        self.assertAlmostEqual(row['residual'], -.6)
        self.assertAlmostEqual(row['brier'], .36)
        self.assertEqual(favourite_baseline(dict(decision, same_book_favourites=[1, 2]), result)['status'],
                         'MISSING_UNIQUE_FAVOURITE_OR_RESULT')
        self.assertEqual(favourite_baseline(decision, dict(placings=result['placings'][:1]))['status'],
                         'FIELD_IDENTITY_MISMATCH')

    def test_roughie_cohort_uses_full_field_and_preserves_losers(self):
        from operations.publication_scorecard import decision_quote, favourite_baseline

        stamp = '2026-12-06T00:01:00Z'
        runners = [dict(number=n, name=str(n), scratched=False, books={'tab': dict(
            last_update=stamp, stale=False, win_price=price)})
            for n, price in enumerate([2, 9.99, 10, 20], 1)]
        races = [dict(meeting='Test', race=1, race_id='r', runners=runners)]
        tape = dict(schema='monty.quote-summary.v2', run_id='1', read_at=stamp, races=races,
                    content_sha256=digest(json.dumps(races, sort_keys=True, separators=(',', ':')).encode()))
        row = dict(run='1', meeting='Test', race=1, bet='WIN', numbers=[3])
        pick = dict(number=3, horse='3', bookmaker='TAB', odds=10)
        from operations.publication_scorecard import clock
        decision = decision_quote(row, pick, tape, clock(stamp))
        result = dict(placings=[dict(number=n, horse=str(n), position=p)
                                for n, p in enumerate([2, 3, 1, 4], 1)])
        cohort = favourite_baseline(decision, result)['roughie_cohort']
        self.assertEqual([(x['number'], x['observed_win']) for x in cohort], [(3, 1), (4, 0)])
        self.assertAlmostEqual(cohort[0]['expected_win'], .1 / (.5 + 1/9.99 + .1 + .05))
        self.assertAlmostEqual(cohort[1]['expected_win'], cohort[0]['expected_win'] / 2)
