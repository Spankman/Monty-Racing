"""Synthetic transport/data contracts; live receipts are separate evidence."""
from copy import deepcopy
from datetime import datetime,timezone,timedelta
from io import BytesIO
from urllib.error import HTTPError
from tempfile import TemporaryDirectory
from pathlib import Path
import json,unittest

from puntersedge_adapter import Client,ProviderError,canonical_race,safe_usage
from operations.market_integrity import quote_evidence,analyze
import krok_adapter


class Response(BytesIO):
    status=200
    def __init__(self,value):super().__init__(json.dumps(value).encode());self.headers={'X-Credits-Cost':'2'}


class ProviderTests(unittest.TestCase):
    def test_misclassified_harness_venue_is_quarantined_before_model_inputs(self):
        for venue in ['Globe Derby', '  GLOBE   DERBY PARK ', 'Albion Park', '  ALBION   PARK ']:
            with self.subTest(venue=venue), self.assertRaisesRegex(ProviderError,'discipline'):
                canonical_race(dict(self.race,venue=venue),day='2026-11-25')

    def setUp(self):
        self.now=datetime(2026,11,25,8,tzinfo=timezone.utc)
        self.race=dict(race_id='fixture',country='AU',category='horse',venue='Fixture',race_number=1,
            start_time=(self.now+timedelta(hours=1)).isoformat(),race_name='Benchmark 60',distance_m=1200,
            track_condition='Good 4',scratchings=[dict(number=4,name='Withdrawn')],
            runners=[dict(number=i,name='Fixture '+str(i),barrier=i,weight=56,
                bookmakers=[dict(key='tab',win_price=p,last_update=self.now.isoformat(),age_basis='poll')]) for i,p in [(1,3.),(2,4.),(3,6.)]])

    def scoped_fetch(self, start_offset, **event_fields):
        """Single-race fetch with the race's advertised start at now+start_offset (no pre-jump freeze)."""
        from puntersedge_adapter import fetch_board
        calls = []
        start = (self.now + start_offset).isoformat()
        event = dict(self.race, start_time=start, **event_fields)
        board = dict(self.race, start_time=start)

        def open(req, timeout):
            path = req.full_url.split('?')[0].rsplit('/', 1)[-1]
            calls.append((path, req.full_url))
            if path == 'usage':
                return Response({'credits_remaining': 1000})
            if path == 'events':
                return Response([event])
            if path == 'next-to-go':
                return Response([board])
            return Response([])
        scope = {'meeting': 'Fixture', 'race': '1', 'country': 'AU'}
        payload, _ = fetch_board('2026-11-25', 'test-key', scope=scope, clock=lambda: self.now,
                                 client=Client('test-key', opener=open))
        return payload, [c[0] for c in calls], calls

    def test_venue_recovery_buys_a_venue_filtered_board_and_scores_all_its_races(self):
        # 8 Dec P0: the national board was stale inside the live window; a venue board was fresh.
        from puntersedge_adapter import fetch_board
        calls = []
        r1 = dict(self.race); r2 = dict(self.race, race_id='fixture-2', race_number=2)
        other = dict(self.race, race_id='other-1', venue='Elsewhere')

        def open(req, timeout):
            path = req.full_url.split('?')[0].rsplit('/', 1)[-1]
            calls.append((path, req.full_url))
            if path == 'usage':
                return Response({'credits_remaining': 1000})
            if path == 'events':
                return Response([r1, r2, other])
            if path == 'next-to-go':
                return Response([r1, r2])
            return Response([])
        payload, _ = fetch_board('2026-11-25', 'test-key', venue='fixture', clock=lambda: self.now,
                                 client=Client('test-key', opener=open))
        board_url = [u for p, u in calls if p == 'next-to-go'][0]
        self.assertIn('venue=Fixture', board_url)
        self.assertIn('num_races=20', board_url)
        self.assertEqual(payload['meta']['eligible_races'], 2)
        absent = [o for o in payload['meta']['omissions'] if 'absent' in o.get('reason', '')]
        self.assertEqual(absent, [])                       # other venues are not reported missing

    def test_unknown_recovery_venue_buys_nothing(self):
        from puntersedge_adapter import fetch_board
        paths = []

        def open(req, timeout):
            path = req.full_url.split('?')[0].rsplit('/', 1)[-1]
            paths.append(path)
            return Response({'credits_remaining': 1000} if path == 'usage' else [self.race] if path == 'events' else [])
        with self.assertRaises(ProviderError):
            fetch_board('2026-11-25', 'test-key', venue='Nowhere', clock=lambda: self.now, client=Client('test-key', opener=open))
        self.assertNotIn('next-to-go', paths)

    def test_tab_incomplete_field_uses_first_complete_named_book(self):
        # 9 Dec Taree: TAB absent for part of the field. One other named book, never best-of-book.
        from puntersedge_adapter import canonical_race, BOOK_ORDER, ProviderError
        import copy
        race = copy.deepcopy(self.race)
        for r in race['runners']:
            tab = [q for q in r['bookmakers'] if q.get('key') == 'tab'][0]
            r['bookmakers'].append(dict(tab, key='sportsbet', win_price=tab['win_price'] + 0.1))
        race['runners'][0]['bookmakers'] = [q for q in race['runners'][0]['bookmakers'] if q['key'] != 'tab']
        with self.assertRaises(ProviderError):
            canonical_race(race, day='2026-11-25', book='tab')
        books = []
        for book in BOOK_ORDER:
            try:
                out = canonical_race(race, day='2026-11-25', book=book); books.append(book); break
            except ProviderError:
                continue
        self.assertEqual(books, ['sportsbet'])
        runners = out['data'][0]['races'][0]['runners']
        self.assertEqual({r['fixed_win_bookmaker'] for r in runners if not r['is_scratched']}, {'Sportsbet'})

    def test_no_pre_jump_freeze_before_advertised_start(self):
        payload, paths, calls = self.scoped_fetch(timedelta(seconds=30))
        self.assertIn('next-to-go', paths)                      # 30 s out: still assessed
        self.assertIn('include_jumped=true', [u for p, u in calls if p == 'events'][0])
        race = payload['data'][0]['races'][0]
        self.assertFalse(race['assessed_after_advertised_start'])

    def test_delayed_start_with_verified_open_market_is_assessed(self):
        payload, paths, _ = self.scoped_fetch(-timedelta(minutes=3), market_status='OPEN', awaiting_result=True)
        self.assertIn('next-to-go', paths)
        race = payload['data'][0]['races'][0]
        self.assertTrue(race['market_open_verified'] and race['assessed_after_advertised_start'])
        self.assertEqual(race['live_status']['state'], 'OPEN')

    def test_after_start_unverified_or_closed_blocks_without_priced_calls(self):
        from operations.single_race import prepare, RaceUnavailable
        scope = {'meeting': 'Fixture', 'race': '1', 'country': 'AU'}
        for fields, expected in [(dict(awaiting_result=True, market_status='SUSPENDED'), ('RACE ALREADY JUMPED', 'provider_market_closed_or_in_play')),
                                 (dict(awaiting_result=True, market_status='OPEN', market_closed_at='2026-11-25T07:59:00Z'),
                                  ('RACE ALREADY JUMPED', 'provider_market_closed_or_in_play'))]:
            with self.subTest(fields=fields):
                payload, paths, _ = self.scoped_fetch(-timedelta(minutes=2), **fields)
                self.assertEqual(paths, ['usage', 'events'])   # nothing priced is bought
                with self.assertRaises(RaceUnavailable) as caught:
                    prepare(payload, '2026-11-25', scope)
                self.assertEqual((caught.exception.outcome, caught.exception.code), expected)

    def test_delayed_start_quote_polls_alone_do_not_verify_market(self):
        from operations.single_race import prepare, RaceUnavailable
        payload, paths, _ = self.scoped_fetch(-timedelta(minutes=2), awaiting_result=True)
        with self.assertRaisesRegex(RaceUnavailable, 'live_status_unverified_after_advertised_start'):
            prepare(payload, '2026-11-25', {'meeting':'Fixture', 'race':'1', 'country':'AU'})

    def exact_fetch(self, mutate=lambda raw:None, events=None):
        from puntersedge_adapter import fetch_board
        calls = []
        start = (self.now-timedelta(seconds=45)).isoformat()
        race = dict(self.race, start_time=start)
        declaration = dict(race_id='fixture', race_number=1, runners=[dict(number=r['number'], runner_name=r['name'], emergency=False, scratched=False) for r in race['runners']] + [dict(number=4, runner_name='Withdrawn', emergency=False, scratched=True)])
        raw = dict(race={k:race[k] for k in ('race_id','country','category','venue','race_number','start_time','race_name','distance_m','track_condition')},
            markets=[dict(market='win',bookmakers=[dict(key='tab',runners_quoted=len(race['runners']),runners=[dict(number=r['number'],name=r['name'],price=r['bookmakers'][0]['win_price']) for r in race['runners']])])],
            quote_detail=[dict(bookmaker='tab',number=r['number'],name=r['name'],seen_at=self.now.isoformat()) for r in race['runners']],
            scratchings=race['scratchings'], exotics=None)
        raw['race'].update(source='live', status='upcoming')
        mutate(raw)
        def open(req, timeout):
            path=req.full_url.split('?')[0].rsplit('/',1)[-1];calls.append(path)
            values={'usage':{'credits_remaining':1000},'events':events or [],'acceptances':{'date':'2026-11-25','meetings':[dict(venue='Fixture',venue_id='fixture-slug',races=[declaration])]},'markets':raw}
            return Response(values[path])
        payload,_=fetch_board('2026-11-25','test-key',scope={'meeting':'Fixture','race':'1','country':'AU'},clock=lambda:self.now,client=Client('test-key',opener=open))
        return payload,calls

    def test_delayed_race_absent_from_events_uses_one_exact_live_market(self):
        payload,calls=self.exact_fetch()
        self.assertEqual(calls,['usage','events','acceptances','markets'])
        race=payload['data'][0]['races'][0]
        self.assertTrue(race['market_open_verified'] and race['assessed_after_advertised_start'])
        self.assertEqual(race['live_status']['source'],'PuntersEdge exact live WIN market')

    def test_exact_market_rejects_closes_dividends_identity_stale_and_missing_runner(self):
        for mutate in [lambda r:r['race'].update(source='closes'),lambda r:r['race'].pop('source'),
                       lambda r:r['race'].update(status='jumped'),lambda r:r['race'].pop('status'),
                       lambda r:r['markets'][0].update(source='closes'),
                       lambda r:r['markets'][0].update(suspect=[dict(bookmaker='tab',number=1)]),
                       lambda r:r.update(exotics={}),
                       lambda r:r['race'].update(race_number=2),lambda r:r['race'].update(market_closed_at=self.now.isoformat()),
                       lambda r:r['quote_detail'][0].update(seen_at=(self.now-timedelta(minutes=2)).isoformat()),
                       lambda r:r['markets'][0]['bookmakers'][0]['runners'].pop(),
                       lambda r:r['markets'][0]['bookmakers'][0]['runners'][0].update(name='Wrong horse')]:
            with self.subTest(mutate=mutate):
                payload,calls=self.exact_fetch(mutate)
                self.assertEqual(payload['data'],[])
                self.assertEqual(calls.count('markets'),1)
                self.assertNotIn('next-to-go',calls)

    def test_delayed_start_with_quotes_from_before_start_is_blocked(self):
        from operations.single_race import prepare, RaceUnavailable
        old = (self.now - timedelta(minutes=3)).isoformat()
        for runner in self.race['runners']:
            runner['bookmakers'][0]['last_update'] = old
        payload, paths, _ = self.scoped_fetch(-timedelta(minutes=2), awaiting_result=True)
        with self.assertRaises(RaceUnavailable) as caught:
            prepare(payload, '2026-11-25', {'meeting': 'Fixture', 'race': '1', 'country': 'AU'})
        self.assertIn(caught.exception.code, ('live_status_unverified_after_advertised_start', 'provider_tab_observation_expired'))

    def test_closed_before_start_blocks(self):
        payload, paths, _ = self.scoped_fetch(timedelta(minutes=5), market_status='CLOSED')
        self.assertEqual(paths, ['usage', 'events'])

    def test_scoped_accepted_board_omission_preserves_freeze_reason(self):
        from operations.single_race import prepare, RaceUnavailable

        payload = dict(success=True, data=[dict(venue='Fixture', date='2026-11-25',
            country='AU', type='T', races=[{'number':2}])], meta=dict(provider='PuntersEdge',
            omissions=[dict(meeting='Fixture', race=1, reason='Race inside pre-jump freeze')]))
        scope = {'meeting':'Fixture','race':'1','country':'AU'}
        with self.assertRaisesRegex(RaceUnavailable, 'provider_pre_jump_freeze'):
            prepare(payload, '2026-11-25', scope)
        payload['meta']['omissions'][0]['reason'] = 'Discovered event absent from priced rolling board'
        with self.assertRaises(RaceUnavailable) as caught:
            prepare(payload, '2026-11-25', scope)
        self.assertEqual((caught.exception.outcome, caught.exception.code),
                         ('FIELD UNAVAILABLE', 'provider_discovered_race_unpriced'))

    def test_auth_header_only_and_safe_usage_output(self):
        captured=[]
        def open(req,timeout):captured.append(req);return Response({'plan':'free'})
        c=Client('synthetic-key-not-real',opener=open)
        c.get('/v1/usage');self.assertEqual(captured[0].get_header('X-api-key'),'synthetic-key-not-real')
        self.assertNotIn('synthetic-key-not-real',captured[0].full_url)
        self.assertNotIn('synthetic-key-not-real',json.dumps(c.usage)+json.dumps(c.responses))
        self.assertEqual(safe_usage(dict(plan='free',email='private',upgrade='private',credits_limit=1500)),{'plan':'free','credits_limit':1500})

    def test_no_billing_or_key_routes_and_C_never_calls(self):
        calls=[];c=Client('fixture',opener=lambda *a,**k:calls.append(a))
        for route in ('/v1/account','/v1/keys/reveal','/v1/billing/upgrade-link'):
            with self.assertRaises(ProviderError):c.get(route)
        with self.assertRaises(ProviderError):c.get('/v1/racing/events',command='C')
        self.assertFalse(calls)

    def test_bounded_retry_and_no_retry_of_forbidden_or_quota(self):
        calls=[];sleeps=[]
        def open(req,timeout):
            calls.append(req)
            if len(calls)==1:raise HTTPError(req.full_url,429,'private error',{'Retry-After':'1'},None)
            return Response([])
        c=Client('fixture',opener=open,sleeper=sleeps.append);c.get('/v1/racing/events')
        self.assertEqual(len(calls),2);self.assertEqual(sleeps,[1.])
        for status in (401,402,403,302):
            calls.clear()
            def fail(req,timeout):calls.append(req);raise HTTPError(req.full_url,status,'private error',{},None)
            with self.assertRaisesRegex(ProviderError,str(status)):Client('fixture',opener=fail).get('/v1/racing/events')
            self.assertEqual(len(calls),1)

    def test_budget_prevents_extra_requests(self):
        c=Client('fixture',budget=0,opener=lambda *a,**k:self.fail('Network must not run'))
        with self.assertRaisesRegex(ProviderError,'budget'):c.get('/v1/racing/events')
        c=Client('fixture',budget=2,opener=lambda *a,**k:Response([]))
        c.get('/v1/racing/next-to-go',{'num_races':20});self.assertEqual(c.reserved,2)
        with self.assertRaisesRegex(ProviderError,'budget'):c.get('/v1/racing/next-to-go',{'num_races':20})

    def test_single_book_fields_keep_existing_features_and_scratchings(self):
        p=canonical_race(self.race,day='2026-11-25')
        snapshot,_=krok_adapter.normalize(p,'2026-11-25')
        self.assertEqual(len(snapshot['runners']),3)
        self.assertEqual(snapshot['runners'][0]['odds'],3.)
        self.assertEqual(snapshot['runners'][0]['outside_barrier'],0)
        self.assertAlmostEqual(snapshot['runners'][0]['barrier_x_distance'],.4)
        self.assertEqual(snapshot['runners'][0]['going_good'],1.)
        self.assertEqual(len(p['data'][0]['races'][0]['runners']),4)
        q=quote_evidence(p['data'][0]['races'][0]['runners'][0])
        self.assertEqual(q['quote_timestamps'],[self.now.isoformat()]);self.assertIn('PUNTERSEDGE',q['quote_time_basis'])
        self.assertFalse(p['meta']['independent_verification']);self.assertFalse(p['meta']['historical_features_joined'])

    def test_push_or_price_change_time_is_never_a_poll_observation(self):
        for basis in ('push_receipt','price_change',None):
            r=deepcopy(self.race);r['runners'][0]['bookmakers'][0]['age_basis']=basis
            p=canonical_race(r,day='2026-11-25');q=quote_evidence(p['data'][0]['races'][0]['runners'][0])
            self.assertEqual(q['quote_timestamps'],[])

    def test_no_mixed_books_or_partial_field_substitution(self):
        for mutation in ('missing','duplicate','foreign','date','scratching','closed','inplay'):
            r=deepcopy(self.race)
            if mutation=='missing':r['runners'][0]['bookmakers'][0]['key']='sportsbet'
            if mutation=='duplicate':r['runners'].append(deepcopy(r['runners'][0]))
            if mutation=='foreign':r['country']=None
            if mutation=='date':r['start_time']='2026-11-24T09:00:00Z'
            if mutation=='scratching':r['scratchings'][0]['number']=1
            if mutation=='closed':r['status']='abandoned'
            if mutation=='inplay':r['inplay_at']=self.now.isoformat()
            with self.subTest(mutation=mutation),self.assertRaises(ProviderError):canonical_race(r,day='2026-11-25')

    def test_stale_poll_stays_quarantined_without_changing_model_input(self):
        r=deepcopy(self.race)
        for runner in r['runners']:runner['bookmakers'][0]['last_update']=(self.now-timedelta(seconds=300)).isoformat()
        p=canonical_race(r,day='2026-11-25');quotes=[quote_evidence(x) for x in p['data'][0]['races'][0]['runners'] if not x['is_scratched']]
        audit=analyze(quotes,expected_active=3,captured_at=self.now.isoformat(),now=self.now)
        self.assertIn('stale_price',audit['warnings']);self.assertFalse(audit['actionable_value_allowed'])

    def test_acceptance_conflicts_do_not_become_verified_fields(self):
        acceptance=[dict(number=r['number'],name=r['name'],scratched=False) for r in self.race['runners']]+[dict(number=4,name='Withdrawn',scratched=True)]
        canonical_race(self.race,day='2026-11-25',acceptance=acceptance)
        acceptance[-1]['scratched']=False
        with self.assertRaisesRegex(ProviderError,'Acceptance'):canonical_race(self.race,day='2026-11-25',acceptance=acceptance)

    def test_dated_reconciliation_rejects_undeclared_active_runner(self):
        from puntersedge_adapter import reconcile_field

        card = {'runners': [
            {'number': 1, 'name': 'Declared', 'is_scratched': False},
            {'number': 2, 'name': 'Unexpected', 'is_scratched': False},
        ]}
        declaration = {'runners': [
            {'number': 1, 'runner_name': 'Declared', 'scratched': False, 'emergency': False},
        ]}
        with self.assertRaisesRegex(ProviderError, 'Active TAB runner absent'):
            reconcile_field(card, declaration)

        card['runners'][1]['is_scratched'] = True
        reconcile_field(card, declaration)

    def test_benchmark_requires_matched_explicit_pre_capture_classes(self):
        from puntersedge_adapter import reconcile_field

        for label, as_of, expected in (
            ('BenchMark 60', self.now.isoformat(), 60.0),
            ('BM58', self.now.isoformat(), None),
            ('BM60', (self.now + timedelta(seconds=1)).isoformat(), None),
            ('BM60', '2026-11-25T00:00:00', None),
            ('Class 2', self.now.isoformat(), None),
        ):
            with self.subTest(label=label, as_of=as_of):
                payload = canonical_race(self.race, day='2026-11-25')
                card = payload['data'][0]['races'][0]
                card['race_class'] = 'BM60'
                declaration = dict(race_class=label, acceptance_as_of=as_of, runners=[
                    dict(number=row['number'], runner_name=row['name'], scratched=row['is_scratched'])
                    for row in card['runners']
                ])
                reconcile_field(card, declaration, captured_at=self.now)
                normalized, _ = krok_adapter.normalize(payload, '2026-11-25')
                self.assertTrue(all(row.get('benchmark_class') == expected for row in normalized['runners']))

    def test_partial_results_null_field_is_not_an_execution_failure_or_full_result(self):
        from operations.audit.puntersedge_probe import result_inventory
        result=result_inventory([dict(status='partial',runners=None),dict(status='final',runners=[{'number':1}])])
        self.assertEqual(result['full_runner_rows'],1);self.assertEqual(result['unavailable_runner_lists'],1)
        self.assertFalse(result['independent_official_settlement'])

    def test_cross_provider_book_aliases_and_observation_clocks_are_explicit(self):
        from operations.audit.puntersedge_probe import observe,compare
        pe=dict(runners=[dict(number=1,name='Fixture',bookmakers=[dict(key='pointsbetau',win_price=3.,age_basis='poll',last_update='2026-11-25T08:00:00Z')])])
        krok=dict(runners=[dict(number=1,name='Fixture',is_scratched=False,odds=[dict(bookmaker='PointsBet',win=3.,captured_at='2026-11-25T08:00:00+00:00')])])
        a,_,_=observe(pe,'PuntersEdge');b,_,_=observe(krok,'Krok');result=compare(a,b,self.now)
        self.assertEqual(result['exact_runner_name_number_book_matches'],1)
        self.assertEqual(result['exact_observation_time_matches'],1)
        self.assertFalse(result['independence_established'])


if __name__=='__main__':unittest.main()

