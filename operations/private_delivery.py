"""Owner-private derived forecast delivery using the existing private Git repo.

No raw provider responses, keys or historical inputs. Public Git receives only
receipt pointers. Personal PE licence §§3.4/8.1/8.4; never public-price display.
Git provides tamper evidence, not WORM or guaranteed deletion of past commits.
"""
import base64,hashlib,json,os,random,re,time
from pathlib import Path
import subprocess

REPO='Spankman/Monty-Private-Archive'
BRANCH='monty-operational-private-results'
PERMISSION='https://puntersedge.online/terms'
TERMS_SHA='0933f504bd267d2e4309dc0a6eb36ef1c84614143b66927aebd499ac5618a2c9'
MAX_DERIVED_BUNDLE_BYTES = 10_000_000

class PrivateDeliveryError(RuntimeError):pass

def _intelligence_stamp():
    from operations.provisional_intelligence import active_config, stamp
    config = active_config()
    return stamp(config) if config else dict(enabled=False, label='BASELINE — overlay disabled')


def encoded(value, *, compact=False):
    return (json.dumps(value, sort_keys=True, indent=None if compact else 2,
                       separators=(',', ':') if compact else None, allow_nan=False) + '\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()

class RefConflict(PrivateDeliveryError):
    """The private branch moved under a commit (another Monty run wrote first)."""


class Sink:
    def __init__(self,token=None,branch=None):
        self.branch=branch or BRANCH
        self.token=token or os.getenv('MONTY_PRIVATE_RESULTS_TOKEN','')
        if not self.token:raise PrivateDeliveryError('private_writer_credential_absent')
    def api(self,path,method='GET',body=None,optional=False):
        env=dict(os.environ,GH_TOKEN=self.token)
        endpoint='repos/'+REPO+('/'+path if path else '')
        args=['gh','api',endpoint,'--method',method]
        if body is not None:args+=['--input','-']
        r=subprocess.run(args,input=json.dumps(body) if body is not None else None,text=True,capture_output=True,timeout=20,env=env)
        if r.returncode:
            if optional and 'HTTP 404' in r.stderr:return None
            raise PrivateDeliveryError('private_github_write_or_access_failed')
        return json.loads(r.stdout)
    def read(self,path,*,ref=None):
        item=self.api('contents/'+path+'?ref='+(ref or self.branch),optional=True)
        if item is None:return None
        if not item.get('content'):
            item=self.api('git/blobs/'+item['sha'])
        return base64.b64decode(item['content'])
    def commit(self,files,deletions=(),message='Private Monty derived forecasts [skip ci]',retries=5, *, create_only=(), ledger_overwrite=False):
        """Commit on top of the current branch head. Concurrent writers (single-race lane, day lane,
        planner) can move the head between read and update: then rebuild the same files on the new
        head and try again. Files here are whole replacements, so callers that read-modify-write a
        shared file pass retries=0 and redo their own read on RefConflict."""
        repo=self.api('')
        if repo.get('private') is not True:raise PrivateDeliveryError('private_repository_required')
        tree=[]
        for name,raw in files.items():
            blob=self.api('git/blobs','POST',dict(content=base64.b64encode(raw).decode(),encoding='base64'))
            tree.append(dict(path=name,mode='100644',type='blob',sha=blob['sha']))
        # A null SHA removes a path from the new tree (expired evidence pruning).
        tree.extend(dict(path=name,mode='100644',type='blob',sha=None) for name in deletions)
        for attempt in range(retries+1):
            head=self.api('git/ref/heads/'+self.branch)['object']['sha']
            if any(self.api('contents/'+name+'?ref='+head, optional=True) is not None
                   for name in create_only):
                raise RefConflict('private_create_only_path_exists')
            parent=self.api('git/commits/'+head)
            # A concurrent board publisher may have committed the first selections after
            # our initial read. Check against the exact parent on each attempt.
            # Owner 14 Dec: the slip delivered to the owner (manual run) is the one scored, so slip_runs
            # may replace a ledger the automatic 08:10 board wrote first (ledger_overwrite=True).
            entries = [entry for entry in tree if ledger_overwrite or not (
                entry['sha'] and entry['path'].startswith(('sweet-spot/', 'daily-roughies/'))
                and self.api(f"contents/{entry['path']}?ref={head}", optional=True))]
            made_tree=self.api('git/trees','POST',dict(base_tree=parent['tree']['sha'],tree=entries))
            made=self.api('git/commits','POST',dict(message=message,tree=made_tree['sha'],parents=[head]))
            try:
                self.api('git/refs/heads/'+self.branch,'PATCH',dict(sha=made['sha'],force=False))
                return made['sha']
            except PrivateDeliveryError:
                if self.api('git/ref/heads/'+self.branch)['object']['sha'] == head:
                    raise                      # not a race: a real write failure
                if attempt == retries:
                    raise RefConflict('private_branch_moved')
                time.sleep(0.5 + random.random())

def race_expiry(race):
    """Latest moment a race's assessment may still show: its advertised start, or for a race verified
    open after a delayed start, capture + POST_START_SECONDS (no pre-jump freeze)."""
    from datetime import timedelta
    from monty_operations import POST_START_SECONDS, timestamp
    start = timestamp(race['scheduled_start'])
    if race.get('market_open_verified') and timestamp(race['captured_at']) >= start:
        return timestamp(race['captured_at']) + timedelta(seconds=POST_START_SECONDS)
    return start


def derived_forecast(forecast):
    """Exclude original feature matrices/contributions; retain own ranked outputs."""
    allowed={'status','official_classification','prediction_classification','betting_decision','assessment_level',
        'model_version','model_commit','ordered_selections','ranked_runners','progression_bet_type','recommended_bet_type',
        'best_bets','best_chance','roughies','no_bet_reasons','betting_authorised','decision_at','bookmaker',
        'quote_capture_at','quoted_at','market_integrity','ruffies_to_watch','value_selection','most_likely',
        'provisional_classification','feature_evidence','input_evidence','model_inference','v7_form_ledger','v7_human_astra','v7_stewards_s3'}
    value={k:forecast[k] for k in ('schema','date','timezone','run_id','generated_at','receipt','source_mode','status',
        'provider','provider_fallback','captured_at','valid_until','provider_snapshot_sha256','models','blockers','coverage','request_scope','rq_form_enrichment','pe_form_enrichment','betfair_history_enrichment','connections_enrichment','price_movement','betfair_exchange','v6_feature_presence') if k in forecast}
    value['races']=[]
    for race in forecast.get('races',[]):
        row={k:v for k,v in race.items() if k in ('meeting','race','country','captured_at','scheduled_start','scratchings',
            'market_open_verified','live_status','assessed_after_advertised_start',
            'market_integrity','price_observed_at','single_race_assessment','independent_verification','scratching_status','data_completeness','shared_model_input_sha256',
            'provider_race_class','provider_distance_m','pi_runner_inputs','early_indicative')}
        row['models']={version:{k:v for k,v in model.items() if k in allowed} for version,model in race['models'].items()}
        value['races'].append(row)
    def scrub(value):
        if isinstance(value,dict):return {k:scrub(v) for k,v in value.items() if k not in ('score_trace','original_features','transformed_features','feature_values','raw_provider_response')}
        if isinstance(value,list):return [scrub(v) for v in value]
        return value
    return scrub(value)

def bundle(forecast,now=None):
    from monty_operations import projection,ticket,utcnow
    from operations.render import render
    from operations.tickets import combined as combined_ticket
    from operations.ticket_png import render_html, render_png, render_text, slip
    now=now or utcnow()
    krok_fallback=forecast.get('provider')=='Krok' and (forecast.get('provider_fallback') or {}).get('outcome')=='USED'
    if forecast.get('source_mode')!='LIVE' or not (forecast.get('provider')=='PuntersEdge' or krok_fallback):
        raise PrivateDeliveryError('personal_puntersedge_delivery_scope_required')
    run=str(forecast['run_id']);day=forecast['date']
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',run) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day):
        raise PrivateDeliveryError('invalid_private_run_identity')
    data=derived_forecast(forecast);files={'forecast.json':encoded(data)}
    # A single-race request never builds whole-day outputs, even when its race was not scored.
    scoped = any(r.get('single_race_assessment') for r in data['races']) or bool((data.get('request_scope') or {}).get('meeting'))
    from operations.win_strategy import active
    scope = data.get('request_scope') or {}
    options = {}
    if scoped and active(day):
        options['headline'] = 'REQUESTED EXOTICS' if scope.get('exotics_requested') else 'SINGLE RACE SELECTION'
    tracking = {}
    best_bet_tracking = {}
    baseline_tracking = {}
    for version,mode in [('V6','official'),('V6','provisional'),('V7','shadow'),('V7','provisional')]:
        view=projection(data,dict(version=version,view=mode,private_daily_ruffies=not scoped),now)
        if 'daily_ruffies' in view:
            tracking[version] = view['daily_ruffies']
            best_bet_tracking[version] = view['daily_best_bets']
            baseline_tracking[version] = dict(daily_best_bets=view['daily_best_bets_baseline'],
                                              daily_ruffies=view['daily_ruffies_baseline'])
        base=version.lower()+'-'+mode
        files[base+'.txt']=ticket(view,now=now).encode();files[base+'.html']=render(view,now=now).encode()
    combined = (projection(data, dict(version='V6', view='provisional'), now)
                if scoped else combined_ticket(data, now, private_daily_ruffies=True))
    files['combined-audit.txt']=ticket(combined,now=now).encode()
    files['combined-assessments.txt']=render_text(combined,now, **options).encode()
    files['combined-assessments.html']=render_html(combined,now, **options).encode()
    decisions=sorted({r['models']['V6'].get('betting_decision','DATA BLOCKED') for r in data['races']})
    files['combined-qualified.txt']=('MONTY — COMBINED DAILY TICKET\nNo qualified wagers published. Betting status: '+', '.join(decisions)+'\nSee separate provisional/research assessments and missing-evidence reasons.\nIN MONTY WE TRUST.\n').encode()
    png_status = 'NOT_APPLICABLE'
    if slip(combined, now)[2]:
        try:
            files['combined-assessments.png'] = render_png(combined, now, **options)
            png_status = 'AVAILABLE'
        except (ImportError, OSError, ValueError):
            png_status = 'RENDER_FAILED'
    if scoped:
        research = projection(data, dict(version='V7', view='shadow'), now)
        if slip(research, now)[2]:
            files['research-slip.txt'] = render_text(research, now, **options).encode()
            try:
                files['research-slip.png'] = render_png(research, now, **options)
            except (ImportError, OSError, ValueError):
                pass
    receipt=dict(schema='monty.private-delivery-receipt.v1',run_id=run,date=day,provider='PuntersEdge',
        captured_at=data.get('captured_at'),valid_until=data.get('valid_until'),status=data['status'],
        forecast_sha256=sha(files['forecast.json']),provider_snapshot_sha256=data.get('provider_snapshot_sha256'),models=data['models'],
        permission_reference=PERMISSION,reviewed_terms_sha256=TERMS_SHA,personal_owner_only=True,raw_provider_responses_retained=False,feature_matrices_retained=False,contains_attributed_prices=True,
        daily_roughie_tracking=tracking, daily_best_bet_tracking=best_bet_tracking, baseline_selection_tracking=baseline_tracking,
        provisional_intelligence=_intelligence_stamp(), png_delivery_status=png_status, files={name:sha(raw) for name,raw in files.items()})
    if active(day):
        receipt['publication_at'] = now.isoformat()
        receipt['publication_policy'] = 'sweet_spot_roughies_win.v1'
    pool = None
    if not scoped:
        receipt['daily_selection_rule'] = 'best_bet_race_precedence.v1'
        from operations.day_board import pool_document
        pool = pool_document(data, now)
        files['candidate-pool.json'] = encoded(pool)
        receipt['files']['candidate-pool.json'] = sha(files['candidate-pool.json'])
        weighting = pool.get('engines', {}).get('V7', {}).get('daily_weighting')
        if weighting is not None:
            receipt['v7_daily_weighting'] = weighting
    files['receipt.json']=encoded(receipt)
    if sum(map(len, files.values())) > MAX_DERIVED_BUNDLE_BYTES:
        # Fit large cards within the existing limit without discarding ranked runners.
        files['forecast.json'] = encoded(data, compact=True)
        receipt['forecast_sha256'] = receipt['files']['forecast.json'] = sha(files['forecast.json'])
        if pool is not None:
            files['candidate-pool.json'] = encoded(pool, compact=True)
            receipt['files']['candidate-pool.json'] = sha(files['candidate-pool.json'])
        files['receipt.json'] = encoded(receipt)
        if sum(map(len, files.values())) > MAX_DERIVED_BUNDLE_BYTES:
            raise PrivateDeliveryError('private_derived_bundle_bound')
    prefix='runs/'+day+'/'+run+'/'
    from monty_operations import timestamp,MAX_AGE_SECONDS
    from datetime import timedelta
    validity=[dict(meeting=r['meeting'],race=str(r['race']),country=r['country'],captured_at=r['captured_at'],price_observed_at=r.get('price_observed_at'),model_status={v:m['status'] for v,m in r['models'].items()},valid_until=min(timestamp(r['captured_at'])+timedelta(seconds=MAX_AGE_SECONDS),timestamp(r.get('price_observed_at') or r['captured_at'])+timedelta(seconds=MAX_AGE_SECONDS),race_expiry(r)).isoformat()) for r in data['races'] if any(m.get('status')=='SCORED' for m in r['models'].values())]
    if scoped and len(data['races']) == len(validity) == 1:
        validity[0]['scheduled_start'] = data['races'][0]['scheduled_start']
    displayed = {(r['country'], r['meeting'].casefold(), str(r['race'])) for r in combined['races']}
    displayed.update((r['country'], r['meeting'].casefold(), str(r['race']))
                     for r in combined.get('daily_ruffies', []))
    limits = [timestamp(r['valid_until']) for r in validity
              if (r['country'], r['meeting'].casefold(), str(r['race'])) in displayed]
    limits.extend(timestamp(r['price_valid_until']) for r in combined.get('daily_ruffies', []))
    if scoped and 'research-slip.png' in files:
        limits.extend(timestamp(r['valid_until']) for r in validity)
    png_valid_until = min(limits).isoformat() if limits and (
        png_status == 'AVAILABLE' or 'research-slip.png' in files) else None
    index=dict(race_validity=validity,schema='monty.private-result-index.v1',repository=REPO,ref=BRANCH,run_id=run,date=day,
        status=data['status'],provider='PuntersEdge',captured_at=data.get('captured_at'),valid_until=data.get('valid_until'),
        forecast_path=prefix+'forecast.json',forecast_sha256=receipt['forecast_sha256'],
        receipt_path=prefix+'receipt.json',receipt_sha256=sha(files['receipt.json']),
        png_delivery_status=png_status, png_valid_until=png_valid_until,
        exotics_requested=bool((data.get('request_scope') or {}).get('exotics_requested')),
        tickets={name:prefix+name for name in files if (name.endswith('.txt') and name != 'combined-audit.txt') or name in ('combined-assessments.html','combined-assessments.png','research-slip.png')})
    return {prefix+name:raw for name,raw in files.items()},index

def day_board(forecast, files, index, sink, now):
    """Add today's day board (both engines, full candidate pools, globally reranked). Whole-day runs only.
    Never blocks delivery."""
    receipt = json.loads(files[index['receipt_path']])
    if receipt.get('daily_selection_rule') != 'best_bet_race_precedence.v1':
        return
    try:
        from operations import day_board as board_mod
        from operations.ticket_png import render_png, render_text
        from monty_operations import utcnow
        now = now or utcnow()
        day = forecast['date']
        prefix = 'runs/' + day + '/' + index['run_id'] + '/'
        pool = json.loads(files[prefix + 'candidate-pool.json'])
        runs = board_mod.gather(sink, day, (index['run_id'], receipt, pool, forecast.get('races', [])), branch=BRANCH, now=now)
        from operations.sweet_fallback import protections
        from operations.v7_form_ledger import enabled as v7_form_enabled
        if not v7_form_enabled():
            runs = board_mod.without_form_runs(runs)
        protected = protections(sink, day)
        boards = {v: board_mod.board(runs, now, v, current_run=index['run_id'], sweet_protected=protected)
                  for v in board_mod.ENGINES}
        merged, view, render_options = board_mod.publication(day, boards, runs)
        board_mod.preserve_at_exclusions(day, boards, runs, now, merged, current_run=index['run_id'], sweet_protected=protected)
        from operations.black_book_slip import attach
        attach(sink, day, runs, now, merged, view)
        from operations import best_exotics
        best_exotics.attach(day, runs, now, merged, view)   # owner 15 Dec 19:04
        from operations import silks
        silks.prepare(day, sink, silks.needed(view.get('sweet_spot'), view.get('daily_ruffies'), view.get('best_exotics')))
        files[prefix + 'day-board.json'] = encoded(dict(schema='monty.day-board.v2', runs=[r['run_id'] for r in runs],
                                                        engines=boards, combined=merged))
        files[prefix + 'day-board-audit.txt'] = board_mod.audit(boards).encode()
        files[prefix + 'day-board.txt'] = render_text(view, now, historical=True, **render_options).encode()
        files[prefix + 'day-board.png'] = render_png(view, now, historical=True, **render_options)
        for name, blob in board_mod.tickets(day, merged, boards, now, render_png, render_text).items():
            files[prefix + name] = blob                                   # owner 12 Dec: Sweet Spot + merged
        ledger = board_mod.sweet_ledger(day, boards, index['run_id'], now, sink.read(f'sweet-spot/{day}.json'), combined=merged)
        if ledger:
            files[f'sweet-spot/{day}.json'] = encoded(ledger)
        roughie_path = f'daily-roughies/{day}.json'
        roughie_ledger = board_mod.roughie_ledger(day, merged, index['run_id'], now, sink.read(roughie_path))
        if roughie_ledger:
            files[roughie_path] = encoded(roughie_ledger)
        board_files = ('day-board.txt', 'day-board.png', 'day-board-audit.txt',
                       'sweet-spot.txt', 'sweet-spot.png', 'day-board-plus-sweet.txt', 'day-board-plus-sweet.png',
                       'traditional-best-bets.txt', 'traditional-best-bets.png')
        index['tickets'].update({name: prefix + name for name in board_files if prefix + name in files})
        index['board_sha256'] = {name: sha(files[prefix + name]) for name in board_files if prefix + name in files}
        if 'black_book' in merged or 'at_baseline' in merged:
            index['board_sha256']['day-board.json'] = sha(files[prefix + 'day-board.json'])
        index['day_board'] = dict(runs=len(runs), best_bets=len(merged['best_bets']), roughies=len(merged['roughies']),
                                  sweet_spot=len(merged.get('sweet_spot', [])),
                                  earlier_prices=merged['earlier_prices'],
                                  v6=dict(best_bets=len(boards['V6']['best_bets']), roughies=len(boards['V6']['roughies']),
                                          races=boards['V6']['races_considered']),
                                  v7=dict(best_bets=len(boards['V7']['best_bets']), roughies=len(boards['V7']['roughies']),
                                          races=boards['V7']['races_considered']))
    except Exception as error:  # the per-run slip is still delivered
        index['day_board'] = dict(status='UNAVAILABLE', reason=type(error).__name__)


def publish(forecast, *, sink=None, now=None, advance_latest=True):
    from operations.evidence.store import no_secrets
    no_secrets(forecast)
    files,index=bundle(forecast,now);sink=sink or Sink()
    old=sink.read(index['receipt_path'])
    if old is not None:
        try:saved=json.loads(old)
        except ValueError:raise PrivateDeliveryError('private_forecast_conflict') from None
        saved_forecast_sha = saved.get('forecast_sha256')
        if saved_forecast_sha != index['forecast_sha256']:
            # A retry may cross the size threshold as its rendered previews change.
            current = files[index['forecast_path']]
            alternate = encoded(json.loads(current), compact=current.startswith(b'{\n'))
            if saved_forecast_sha != sha(alternate):
                raise PrivateDeliveryError('private_forecast_conflict')
            index['forecast_sha256'] = saved_forecast_sha
        index['receipt_sha256']=sha(old)  # Preserve the original timestamped previews.
        if not advance_latest:
            index['commit'] = sink.api(f'git/ref/heads/{BRANCH}')['object']['sha']
        return index
    day_board(forecast, files, index, sink, now)
    # Private derived records remain immutable; only the latest pointer advances.
    if advance_latest:
        files['daily/'+forecast['date']+'/latest.json']=encoded(index)
    commit=sink.commit(files)
    return dict(index,commit=commit)


def publish_reused_race(pointer, request, number, now, *, sink=None):
    """Materialize a request-specific slip from verified private scores without acquiring data."""
    from monty_operations import freshness
    from operations.meeting_names import normal

    sink = sink or Sink()
    day, run, ref = pointer['date'], pointer['run_id'], pointer['commit']
    if (day != request['date'] or pointer['repository'] != REPO or not isinstance(number, int)
            or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', run) or not re.fullmatch(r'[a-f0-9]{40}', ref)):
        raise PrivateDeliveryError('invalid_reused_private_scope')
    prefix = f'runs/{day}/{run}/'
    blobs = {}
    for filename in ('receipt', 'forecast'):
        path = prefix + filename + '.json'
        if pointer[filename + '_path'] != path:
            raise PrivateDeliveryError('invalid_reused_private_path')
        item = sink.api(f'contents/{path}?ref={ref}')
        if not item.get('content'):
            item = sink.api('git/blobs/' + item['sha'])
        raw = base64.b64decode(item['content'])
        if sha(raw) != pointer[filename + '_sha256']:
            raise PrivateDeliveryError('invalid_reused_private_digest')
        blobs[filename] = json.loads(raw)

    receipt, forecast = blobs['receipt'], blobs['forecast']
    if (not receipt.get('personal_owner_only') or forecast.get('source_mode') != 'LIVE'
            or receipt.get('forecast_sha256') != pointer['forecast_sha256']
            or any((x.get('date'), x.get('run_id')) != (day, run) for x in (receipt, forecast))):
        raise PrivateDeliveryError('invalid_reused_private_identity')
    races = [r for r in forecast['races']
             if (normal(r['meeting']), str(r['race'])) == (normal(request['meeting']), str(request['race']))
             and request.get('country') in (None, r['country'])]
    if len(races) != 1 or freshness(races[0], now) != 'FRESH AT CHECK TIME':
        raise PrivateDeliveryError('reused_private_race_unavailable')
    scope = {key: request[key] for key in ('command', 'meeting', 'race', 'exotics_requested') if key in request}
    scope.update(reused_from_run=run, reused_forecast_sha256=pointer['forecast_sha256'])
    publication = dict(forecast, run_id=f'{run}-reuse-{number}', generated_at=now.isoformat(),
                       request_scope=scope, races=[dict(races[0], single_race_assessment=True)])
    from operations.v7_form_ledger import enabled, without_form
    if not enabled():
        publication = without_form(publication, now) or publication
    # The same request may be retried after delivery fails. Preserve its first materialized bytes.
    publication_prefix = f"runs/{day}/{publication['run_id']}/"
    original = sink.read(publication_prefix + 'forecast.json')
    if original:
        publication = json.loads(original)
    return publish(publication, sink=sink, now=now, advance_latest=False)
