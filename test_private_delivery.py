"""Synthetic private transport contracts, not live acceptance."""
from datetime import datetime,timedelta,timezone
import json,unittest
from unittest.mock import patch
from monty_operations import selection
from operations.private_delivery import bundle,publish,PrivateDeliveryError,sha,Sink

class PrivateDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,11,27,3,tzinfo=timezone.utc)
        rows=[dict(number=str(n),horse='Synthetic '+str(n),odds=float(n+3),probability=p,bookmaker='TAB') for n,p in [(1,.5),(2,.3),(3,.2)]]
        model=dict(selection(rows,'V6'),status='SCORED',no_bet_reasons=['historical evidence missing'],betting_decision='DATA BLOCKED',prediction_classification='PROVISIONAL',model_version='V6',score_trace={'private_raw_feature':'MUST_NOT_PUBLISH'})
        self.f=dict(schema='fixture',date='2026-11-27',run_id='fixture-1',provider='PuntersEdge',source_mode='LIVE',status='COMPLETED_ASSESSMENTS',models={},blockers=[],captured_at=self.now.isoformat(),valid_until=(self.now+timedelta(seconds=300)).isoformat(),
            races=[dict(meeting='Synthetic',race='1',country='AU',captured_at=self.now.isoformat(),scheduled_start=(self.now+timedelta(hours=1)).isoformat(),models={'V6':model,'V7':dict(model,model_version='V7',prediction_classification='RESEARCH ONLY')})])
    def complete_best_bet_race(self, number, meeting, probabilities, odds):
        from copy import deepcopy
        race = deepcopy(self.f['races'][0])
        race.update(race=str(number), meeting=meeting, price_observed_at=self.now.isoformat(),
                    data_completeness={'active_runners': len(odds)},
                    market_integrity=dict(status='QUARANTINED', warnings=['independent_field_unverified'],
                        oldest_quote_at=self.now.isoformat(), complete_price_vector=True,
                        book_percentage=110.0, market_only_numerical_edge=1/1.1-1))
        runners = [dict(number=str(i), horse='Synthetic '+str(i), probability=p, odds=o,
                        bookmaker='TAB') for i, (p,o) in enumerate(zip(probabilities, odds), 1)]
        for model in race['models'].values():
            model.update(selection(runners, model['model_version']), betting_decision='DATA BLOCKED')
        return race

    def test_daily_selects_across_meetings_and_preserves_progression(self):
        from operations.tickets import combined
        from operations.daily_best_bets import select
        from monty_operations import ticket

        races = [
            self.complete_best_bet_race(1, 'Zulu', [.65,.2,.1,.05], [4,5,6,7]),
            self.complete_best_bet_race(2, 'Alpha', [.55,.25,.1,.1], [3,4,6,7]),
            self.complete_best_bet_race(3, 'Bravo', [.45,.25,.2,.1], [3,3,4,7]),
            self.complete_best_bet_race(4, 'Charlie', [.4,.27,.23,.1], [3,3,3,7]),
            self.complete_best_bet_race(5, 'Bad field', [.68,.12,.1,.1], [3,4,5,7]),
        ]
        races[4]['market_integrity']['warnings'].append('identity_conflict')
        self.f['races'] = races
        view = combined(self.f, self.now, private_daily_ruffies=True)
        self.assertEqual([row['race'] for row in view['daily_best_bets']], ['1','2','3'])
        self.assertEqual([row['assessment_type'] for row in view['daily_best_bets']],
                         ['WIN','QUINELLA BOXED','TRIFECTA BOXED'])
        self.assertEqual({row['meeting'] for row in view['races']}, {'Zulu','Alpha','Bravo'})
        self.assertIn('RELAXED PROVISIONAL', ticket(view,now=self.now))
        self.assertNotIn('Charlie', ticket(view,now=self.now))
        for race in races[:4]:
            race['models']['V6']['best_bets'] = [race['models']['V6']['ranked_runners'][0]]
        choices = list(select(self.f,'V6',self.now).values())
        self.assertEqual(len(choices),3)        # owner 12 Dec: standards no longer all included; top tied groups to >= 3
        self.assertTrue(all(row['qualification']=='STANDARD' for row in choices))
        # Owner 11 Dec: older prices stay selectable (time shown) until the race starts.
        self.assertTrue(select(self.f,'V6',self.now+timedelta(seconds=300)))
        after_start = max(datetime.fromisoformat(r['scheduled_start']) for r in races) + timedelta(minutes=1)
        self.assertFalse(select(self.f,'V6',after_start))
        self.assertEqual(len(select(self.f,'V7',self.now)),3)
        self.assertFalse(races[0]['models']['V6']['betting_authorised'])

    def test_png_is_private_hash_bound_mobile_and_expiry_limited(self):
        from io import BytesIO
        from PIL import Image
        from operations.ticket_png import MASTER_SHA256

        self.f['races'] = [self.complete_best_bet_race(1, 'Fixture', [.5,.3,.2], [2,3,4])]
        files, index = bundle(self.f,self.now)
        png = files[index['tickets']['combined-assessments.png']]
        receipt = json.loads(files[index['receipt_path']])
        self.assertEqual(sha(png), receipt['files']['combined-assessments.png'])
        with Image.open(BytesIO(png)) as image:
            self.assertEqual(image.format, 'PNG')
            self.assertEqual(image.width, 960)
            self.assertEqual(image.info['Monty-master-sha256'], MASTER_SHA256)
            image.verify()
        self.assertEqual(index['png_valid_until'], (self.now + timedelta(seconds=300)).isoformat())
        _, older = bundle(self.f,self.now + timedelta(seconds=300))           # owner 11 Dec: older price still a slip
        self.assertIn('combined-assessments.png', older['tickets'])
        start = max(datetime.fromisoformat(r['scheduled_start']) for r in self.f['races'])
        _, expired = bundle(self.f, start + timedelta(minutes=1))
        self.assertNotIn('combined-assessments.png', expired['tickets'])

    def test_scoped_slip_has_complete_exotic_and_matching_copy(self):
        race = self.complete_best_bet_race(2, 'Fixture', [.5,.3,.15,.05], [2,3,3.5,7])
        race['single_race_assessment'] = True
        self.f['races'] = [race]
        files, index = bundle(self.f, self.now)
        self.assertIn('combined-assessments.png', index['tickets'])
        copy = files[index['tickets']['combined-assessments.txt']].decode()
        self.assertIn('MONTY RACING\nSMART TIPPING SLIP', copy)
        self.assertIn('R2  FF', copy)
        for leg in ('#1 Synthetic 1  $2.00', '#2 Synthetic 2  $3.00',
                    '#3 Synthetic 3  $3.50', '#4 Synthetic 4  $7.00'):
            self.assertIn(leg, copy)
        for diagnostic in ('PuntersEdge', 'DATA BLOCKED', 'TAB', 'V6'):
            self.assertNotIn(diagnostic, copy)
        self.assertIn('research-slip.png', index['tickets'])
        research = files[index['tickets']['research-slip.txt']].decode()
        self.assertIn('Research selections — no approved wagers', research)
        self.assertIn('combined-audit.txt', json.loads(files[index['receipt_path']])['files'])

    def test_private_bundle_receipt_binds_exact_views_and_excludes_raw_features(self):
        self.f['races'][0]['models']['V6']['ranked_runners'][0]['score_trace']={'raw_feature':'MUST_NOT_PUBLISH_ROW'}
        files,index=bundle(self.f,self.now)
        receipt=json.loads(files[index['receipt_path']])
        self.assertEqual(sha(files[index['receipt_path']]),index['receipt_sha256'])
        for name,digest in receipt['files'].items():self.assertEqual(sha(files['runs/2026-11-27/fixture-1/'+name]),digest)
        self.assertNotIn('MUST_NOT_PUBLISH',files[index['forecast_path']].decode())
        self.assertIn('PROVISIONAL',files[index['tickets']['v6-provisional.txt']].decode())
    def test_combined_readback_verifies_and_rechecks_each_race(self):
        from copy import deepcopy
        from operations.client import retrieve_combined_private

        self.f['races'] = [self.complete_best_bet_race(1, 'Synthetic', [.5,.3,.2], [2,3,4])]
        other = deepcopy(self.f['races'][0])
        other.update(meeting='Expired fixture', race='2',
                     price_observed_at=(self.now - timedelta(seconds=280)).isoformat())
        self.f['races'].append(other)
        files, pointer = bundle(self.f, self.now)
        pointer['commit'] = 'a' * 40
        result = dict(private_delivery=pointer, run_id=self.f['run_id'],
                      request_status='COMPLETED', selections_available=True)
        reader = unittest.mock.Mock(side_effect=lambda path, commit: files[path])
        checked = retrieve_combined_private(result, reader=reader,
                                            clock=lambda: self.now + timedelta(seconds=30))
        self.assertEqual(reader.call_args_list, [
            unittest.mock.call(pointer['receipt_path'], 'a' * 40),
            unittest.mock.call(pointer['forecast_path'], 'a' * 40)])
        self.assertIn('Synthetic', checked['combined_ticket'])
        self.assertIn('EXPIRED FIXTURE', checked['combined_ticket'])         # owner 11 Dec: older price kept
        self.assertEqual(checked['fresh_race_assessments'], 2)

        start = max(datetime.fromisoformat(r['scheduled_start']) for r in self.f['races'])
        after = retrieve_combined_private(result, reader=reader,
                                          clock=lambda: start + timedelta(minutes=1))
        self.assertEqual(after['delivery_status'], 'PRIVATE_RESULTS_EXPIRED')
        self.assertNotIn('combined_ticket', after)

        tampered = retrieve_combined_private(result, reader=lambda path, commit: b'corrupt')
        self.assertEqual(tampered['delivery_status'], 'PRIVATE_COMBINED_READ_FAILED')
        self.assertFalse(tampered['selections_available'])
        self.assertNotIn('combined_ticket', tampered)

    def test_expired_bundle_never_renders_current_runner_prices(self):
        files,index=bundle(self.f,self.now+timedelta(seconds=301))
        self.assertNotIn('Synthetic 1',files[index['tickets']['v6-provisional.txt']].decode())
        self.assertNotIn('Synthetic 1',files[index['tickets']['combined-assessments.txt']].decode())
    def test_retried_identical_publish_does_not_rewrite(self):
        files,index=bundle(self.f,self.now)
        sink=unittest.mock.Mock();sink.read.return_value=files[index['receipt_path']]
        self.assertEqual(publish(self.f,sink=sink,now=self.now+timedelta(seconds=1)),index);sink.commit.assert_not_called()
        sink.read.return_value=b'conflicting'
        with self.assertRaisesRegex(PrivateDeliveryError,'conflict'):publish(self.f,sink=sink,now=self.now)

    def test_large_bundle_compacts_without_losing_data_or_breaking_readback(self):
        files, index = bundle(self.f, self.now)
        cap = sum(map(len, files.values())) - 1
        with patch('operations.private_delivery.MAX_DERIVED_BUNDLE_BYTES', cap):
            compact, pointer = bundle(self.f, self.now)
            self.assertLessEqual(sum(map(len, compact.values())), cap)
            receipt = json.loads(compact[pointer['receipt_path']])
            self.assertEqual(pointer['receipt_sha256'], sha(compact[pointer['receipt_path']]))
            for name in ('forecast.json', 'candidate-pool.json'):
                path = index['receipt_path'].removesuffix('receipt.json') + name
                self.assertEqual(json.loads(compact[path]), json.loads(files[path]))
                self.assertEqual(receipt['files'][name], sha(compact[path]))
            self.assertEqual(pointer['forecast_sha256'], receipt['forecast_sha256'])
            sink = unittest.mock.Mock()
            sink.read.return_value = files[index['receipt_path']]
            reused = publish(self.f, sink=sink, now=self.now)
            self.assertEqual(reused['forecast_sha256'], index['forecast_sha256'])
            self.assertEqual(reused['receipt_sha256'], index['receipt_sha256'])
            sink.commit.assert_not_called()
        sink.read.return_value = compact[pointer['receipt_path']]
        self.assertEqual(publish(self.f, sink=sink, now=self.now)['forecast_sha256'], pointer['forecast_sha256'])
        sink.commit.assert_not_called()

    def test_bundle_still_rejects_data_over_the_limit_after_compaction(self):
        with patch('operations.private_delivery.MAX_DERIVED_BUNDLE_BYTES', 1):
            with self.assertRaisesRegex(PrivateDeliveryError, 'private_derived_bundle_bound'):
                bundle(self.f, self.now)

    def test_public_failure_reason_exposes_only_the_allowlisted_bundle_limit(self):
        from operations.evidence.store import public_result
        recorder = unittest.mock.Mock(policy={}, source='PuntersEdge')
        for reason in ('private_derived_bundle_bound', 'synthetic sensitive error detail'):
            with self.subTest(reason=reason), patch.dict('os.environ', {'MONTY_PRIVATE_RESULTS_TOKEN': 'synthetic'}), \
                     patch('operations.private_delivery.publish', side_effect=PrivateDeliveryError(reason)):
                result = public_result(self.f, {}, recorder)
            self.assertEqual(result['private_delivery_error'], 'private_result_publication_failed')
            self.assertEqual(result['races'], [])
            if reason == 'private_derived_bundle_bound':
                self.assertEqual(result['private_delivery_failure_reason'], reason)
            else:
                self.assertNotIn('private_delivery_failure_reason', result)
                self.assertNotIn(reason, json.dumps(result))

    def test_public_sink_rejected_before_any_mutation(self):
        sink=Sink('synthetic-not-secret')
        with patch.object(sink,'api',return_value={'private':False}) as api:
            with self.assertRaisesRegex(PrivateDeliveryError,'private_repository'):sink.commit({'x':b'fixture'})
        self.assertEqual(api.call_count,1)
    def test_foreign_source_rejected(self):
        with self.assertRaises(PrivateDeliveryError):bundle(dict(self.f,provider='Krok'),self.now)
    def test_combined_does_not_duplicate_same_engine_race(self):
        from operations.tickets import combined as combined_ticket
        view=combined_ticket(self.f,self.now)
        self.assertEqual(len(view['races']),1)
        numbers=[r['number'] for r in view['races'][0]['result']['ordered_selections']+view['races'][0]['result']['roughies']]
        self.assertEqual(len(numbers),len(set(numbers)))

import test_monty_operations as fixtures
class PrivateClientTests(unittest.TestCase):
    setUp=fixtures.ConnectorClientTests.setUp
    save=fixtures.ConnectorClientTests.save
    def make_private(self):
        import hashlib
        self.save('requests/200.json','private',self.capture)
        f=json.loads(self.files['private/forecast.json']);f['races']=[]
        f.update(delivery_visibility='PRIVATE_RESULTS_AVAILABLE',private_delivery=dict(repository='Spankman/Monty-Private-Archive',ref='monty-operational-private-results',receipt_path='private/receipt.json',receipt_sha256='a'*64,
            race_validity=[dict(meeting='Ballina',race='1',country='AU',captured_at=self.capture.isoformat(),price_observed_at=(self.capture-timedelta(seconds=240)).isoformat(),model_status={'V6':'SCORED','V7':'SCORED'},valid_until=(self.capture+timedelta(seconds=60)).isoformat())]))
        raw=json.dumps(f).encode();digest=hashlib.sha256(raw).hexdigest()
        self.files['private/forecast.json']=raw;self.files['private/receipt.json']['forecast_sha256']=digest
        self.files['requests/200.json']['forecast_sha256']=digest
    def test_C_reads_private_pointer_without_starting_anything(self):
        self.make_private()
        result=self.client.handle('C',request_id=200,now=self.capture+timedelta(seconds=30))
        self.assertEqual(result['delivery_status'],'PRIVATE_RESULTS_AVAILABLE')
        self.assertEqual(result['fresh_race_assessments'],1);self.assertEqual(result['oldest_offer_age_seconds'],270);self.enqueue.assert_not_called()
        self.assertNotIn('ticket',result)
    def test_offer_expiry_wins_over_recent_acquisition(self):
        self.make_private()
        result=self.client.handle('C',request_id=200,now=self.capture+timedelta(seconds=61))
        self.assertEqual(result['delivery_status'],'PRIVATE_RESULTS_EXPIRED')
        self.assertFalse(result['selections_available']);self.enqueue.assert_not_called()

    def test_private_single_never_substitutes_other_fresh_races(self):
        from monty_operations import command
        from operations.client import retrieve
        self.make_private()
        result=retrieve(self.files['requests/200.json'],200,command('RM6 Cairns 4',self.day),self.capture)
        self.assertEqual(result['semantic_outcome'],'REQUEST_SCOPE_NOT_PRESENT')
        self.assertFalse(result['selections_available']);self.enqueue.assert_not_called()

    def test_private_other_model_is_never_substituted_for_failed_engine(self):
        from monty_operations import command
        from operations.client import retrieve
        import hashlib
        self.make_private()
        f=json.loads(self.files['private/forecast.json'])
        f['models']={'V7':{'status':'FAILED'}}
        f['private_delivery']['race_validity'][0]['model_status']['V7']='FAILED'
        raw=json.dumps(f).encode();digest=hashlib.sha256(raw).hexdigest()
        self.files['private/forecast.json']=raw;self.files['private/receipt.json']['forecast_sha256']=digest
        self.files['requests/200.json']['forecast_sha256']=digest
        r=retrieve(self.files['requests/200.json'],200,command('RM7 Ballina 1',self.day),self.capture)
        self.assertEqual(r['semantic_outcome'],'EXECUTION FAILED');self.assertFalse(r['selections_available'])


class RepositoryRootRouteTests(unittest.TestCase):
    def test_writer_checks_canonical_repository_root_without_trailing_slash(self):
        import subprocess
        sink=Sink('synthetic-not-a-real-token')
        def call(args,**kwargs):
            self.assertEqual(args[2],'repos/Spankman/Monty-Private-Archive')
            return subprocess.CompletedProcess(args,0,stdout='{"private":true}',stderr='')
        with patch('operations.private_delivery.subprocess.run',side_effect=call):
            self.assertTrue(sink.api('')['private'])
    def test_probe_uses_same_supported_repository_root_route(self):
        from io import BytesIO
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import operations.private_transport_probe as probe
        requests=[];written=[]
        def open_request(request,timeout):
            requests.append(request.full_url)
            if len(requests)==1:
                self.assertEqual(request.full_url,'https://api.github.com/repos/Spankman/Monty-Private-Archive')
                value={'private':True}
            elif len(requests)==2:value={'object':{'sha':'a'*40}}
            elif len(requests)==3:
                import base64
                written.append(base64.b64decode(json.loads(request.data)['content']))
                value={'commit':{'sha':'b'*40}}
            else:
                import base64
                value={'content':base64.b64encode(written[0]).decode()}
            return BytesIO(json.dumps(value).encode())
        with TemporaryDirectory() as tmp, patch.dict('os.environ',{'PRIVATE_RESULTS_TOKEN':'synthetic','GITHUB_SHA':'fixture','GITHUB_RUN_ID':'fixture'}), patch.object(probe,'Path',side_effect=lambda name:Path(tmp)/name), patch.object(probe,'build_opener') as opener, patch('builtins.print'):
            opener.return_value.open.side_effect=open_request
            self.assertEqual(probe.main()['status'],'PRIVATE_WRITE_VERIFIED')
        self.assertEqual(len(requests),4)



class SingleRacePrefersFresh(unittest.TestCase):
    """Owner 11 Dec 11:18: single race prefers the latest prices; if unavailable, the best we have, labelled."""
    def test_single_race_slip_labels_an_older_price(self):
        from datetime import datetime, timedelta, timezone
        from operations.ticket_png import slip
        now = datetime(2026, 12, 11, 2, 0, tzinfo=timezone.utc)
        race = dict(meeting='Doomben', race='5', country='AU', single_race_assessment=True,
                    captured_at=(now - timedelta(minutes=6)).isoformat(), price_observed_at=(now - timedelta(minutes=6)).isoformat(),
                    scheduled_start=(now + timedelta(hours=1)).isoformat(),
                    result=dict(ordered_selections=[dict(number='1', horse='A', odds=2.0)], progression_bet_type='WIN'))
        daily = dict(race, single_race_assessment=False, meeting='Eagle Farm')
        sections = slip(dict(races=[race, daily], date='2026-12-11'), now)
        text = repr(sections)
        self.assertIn('Doomben', text)
        self.assertIn('older price 11:54', text)               # 01:54 UTC = 11:54 Brisbane
        self.assertIn('Eagle Farm', text)
        fresh = dict(race, captured_at=now.isoformat(), price_observed_at=now.isoformat())
        self.assertNotIn('older price', repr(slip(dict(races=[fresh], date='2026-12-11'), now)))
