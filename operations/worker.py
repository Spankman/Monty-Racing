"""Run queued commands without executing request text as code."""
from datetime import datetime, time, timedelta
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from monty_operations import command, utcnow
from operations import issue_delivery, transport
from operations.failure import failed
from operations.timing import forward_runner_timings, timed
from operations.transport import publish, read, record_request, request_for_issue, request_state, requests, write_index


RUNNER_TIMEOUT = 1000
SINGLE_RACE_TIMEOUT = 85


def daily_due(now, latest):
    return now.time() >= time(8, 10) and latest is None


def morning_request(now, run_tag):
    from operations.morning_watchdog import BRISBANE, decide, restore_pointer
    from operations.private_delivery import Sink
    local = now.astimezone(BRISBANE)
    if not time(8, 10) <= local.time() < time(12):
        return None
    day = local.date().isoformat()
    sink = Sink()
    if sink.api('').get('private') is not True:
        raise RuntimeError('private_morning_archive_access_unverified')
    action, prior = decide(local, read, sink.read)
    print(json.dumps(dict(stage='morning_watchdog', date=day, action=action, run_id=prior)))
    if action == 'RESTORE_PRIVATE_POINTER':
        restore_pointer(day, prior, sink)
    if action in ('RESTORE_PRIVATE_POINTER', 'REPAIR_EXISTING_PUBLICATION'):
        from operations import early_board, race_index
        race_index.update(day, prior, sink=sink)
        doc = early_board.publish(day, prior, sink=sink)
        if doc and issue_delivery.enabled():
            deliver_early_board(day, prior, doc)
    if action not in ('ACQUIRE_ONCE', 'REACQUIRE_UNSTARTED'):
        return None
    # Primary and fallback jobs share the operations queue. Reserve the dated
    # attempt before the first provider call; uncertain runs require readback.
    claim = dict(date=day, run_id=f'{run_tag}-daily', status='ATTEMPT_RESERVED',
                 reserved_at=local.isoformat(), attempt=2 if action == 'REACQUIRE_UNSTARTED' else 1)
    write_index(f'morning/{day}.json', claim)
    return dict(command('RMA', day), morning=True, morning_claim=claim)


def lifecycle(req, issue, run_id, workflow_url, state, reason=None):
    index = dict(schema='monty.operations.index.v1', date=req['date'], request_id=issue,
                 run_id=run_id, workflow_url=workflow_url, request_status=state,
                 status=state, updated_at=utcnow().isoformat(), request=req)
    if reason:
        index['blockers'] = [reason]
    if issue is not None:
        record_request(index)
    else:
        write_index(f"daily/{req['date']}/latest.json", index)
    return index


RECOVERY_SHARE_SECONDS = 120


def recovery_decision(req, now):
    """Recovery policy for today's register; None (capture as normal) if the register can't be read."""
    try:
        from operations.private_delivery import Sink
        from operations.recovery_policy import assess
        raw = Sink().read(f"coverage/{req['date']}.json")
        return assess(json.loads(raw), now) if raw else None
    except Exception as exc:
        print(json.dumps(dict(stage='recovery_policy_unavailable', error=type(exc).__name__)), file=sys.stderr)
        return None


def current_day_board(day, sink=None):
    """RMA without a new capture: point to the day board of today's latest run (no provider calls)."""
    from operations.private_delivery import BRANCH, Sink
    from operations.win_strategy import active, board_coverage
    try:
        sink = sink or Sink()
        if active(day):
            from operations import slip_runs
            cumulative = slip_runs.current_link(sink, day)
            if cumulative:
                return cumulative                         # owner 13 Dec: automatic updates never add picks
            from operations.private_delivery import sha
            index = json.loads(sink.read(f'daily/{day}/latest.json') or b'{}')
            tickets, hashes = index.get('tickets', {}), index.get('board_sha256', {})
            txt, png = tickets.get('day-board.txt'), tickets.get('day-board.png')
            if (txt and png and txt.startswith(f'runs/{day}/') and png == txt.removesuffix('.txt') + '.png'
                    and hashes.get('day-board.txt') and hashes.get('day-board.png')
                    and sha(sink.read(txt) or b'') == hashes['day-board.txt']):
                base = f'https://github.com/Spankman/Monty-Private-Archive/blob/{BRANCH}/'
                coverage = board_coverage(index.get('day_board'))
                detail = f'{coverage} · ' if coverage else ''
                return f"**Sweet Spot & Roughies** · {detail}[PNG]({base + png}) · [Copyable text]({base + txt})."
            return 'No verified Sweet Spot & Roughies board is available from the retained captures.'
        register = json.loads(sink.read(f'coverage/{day}.json') or b'{}')
        for attempt in reversed(register.get('attempts', [])):
            prefix = f"runs/{day}/{attempt.get('run')}/"
            if attempt.get('run') and sink.read(prefix + 'day-board.png'):
                base = f'https://github.com/Spankman/Monty-Private-Archive/blob/{BRANCH}/{prefix}'
                return (f"**Current day board** (all of today's runs, unchanged since run `{attempt['run']}`): "
                        f"[PNG]({base}day-board.png) · [Copyable text]({base}day-board.txt) · "
                        "prices shown are from that run; recheck before betting. No credits spent.")
    except Exception as exc:  # never blocks the deferral reply
        print(json.dumps(dict(stage='rma_day_board_lookup', error=type(exc).__name__)), file=sys.stderr)
    return 'No day board is available yet today.'


DAILY_TITLES = ('RMA', 'SS', 'SWEET SPOT', 'RMA SS', 'ALL RM', 'RM6', 'RM7', 'RM6PS', 'RM7PS', 'RMV6PS', 'RMV7PS', 'RMR')


def deliver_results_request(req, number, api=None, report=None):
    """RS (owner 13 Dec 11:48): start the scorecard for the day; it posts the results ticket on this issue."""
    api = api or transport.api
    report = report or issue_delivery.report
    try:
        if issue_delivery.find(number, 'terminal'):
            return None
        api('actions/workflows/monty-scorecard.yml/dispatches', 'POST',
            dict(ref='main', inputs=dict(rescore=req['date'], results_issue=str(number))))
        return report(number, 'terminal', f"**Monty RESULTS** · building the results ticket for {req['date']}. "
                                          'The link appears here in about 2 minutes (one results call, ~2 credits).')
    except issue_delivery.DELIVERY_ERRORS + (subprocess.SubprocessError,) as exc:
        print(json.dumps(dict(request_id=number, stage='results_request', error=type(exc).__name__)), file=sys.stderr)
        return report(number, 'terminal', '**Monty RESULTS FAILED** · the results ticket could not be started. Try RS again.')


def day_request_issue(day, api=None):
    """Today's latest owner daily-request issue (RMA/RM6/...): where an automatic update is delivered."""
    from datetime import date as _date
    api = api or transport.api
    since = (_date.fromisoformat(day) - timedelta(days=1)).isoformat() + 'T14:00:00Z'   # 00:00 Brisbane
    rows = api(f'issues?creator=Spankman&state=all&since={since}&per_page=50&sort=created&direction=desc') or []
    for row in rows:
        if row.get('pull_request') or str(row.get('created_at', '')) < since:
            continue
        if str(row.get('title', '')).strip().upper() in DAILY_TITLES:
            return row['number']
    return None


def deliver_automatic_update(day, run_id, sink=None, api=None, report=None, *, morning=False):
    """Owner P0 8 Dec: when automatic recovery assesses new races, post the reranked day board (private
    links only) on today's daily-request issue. One comment per run; nothing when nothing new."""
    from operations.private_delivery import Sink
    try:
        sink = sink or Sink()
        register = json.loads(sink.read(f'coverage/{day}.json') or b'{}')
        attempt = next((a for a in reversed(register.get('attempts', [])) if a.get('run') in (run_id, run_id + '-auto')), None)
        if not morning and (not attempt or not attempt.get('newly_assessed')):
            return None
        races = register.get('races', {}).values()
        assessed = sum(r.get('status') == 'assessed' for r in races)
        issue = day_request_issue(day, api)
        if morning and hasattr(sink, 'token'):
            try:
                from operations.black_book_commands import morning as black_book_morning
                black_book_morning(sink, day, issue, report)
            except Exception as error:
                print(json.dumps(dict(stage='black_book_morning', error=type(error).__name__)), file=sys.stderr)
        if issue is None:
            return None
        board = current_day_board(day, sink).replace('unchanged since run', 'updated by run')
        if morning:
            body = f'**Monty morning publication** · {board}'
        else:
            body = (f"**Monty UPDATED — automatic recovery** · +{attempt['newly_assessed']} races assessed "
                    f"({assessed} of {len(register.get('races', {}))} today). " + board)
        return (report or issue_delivery.report)(issue, f'auto-{run_id}', body)
    except Exception as exc:   # delivery never fails the capture
        print(json.dumps(dict(stage='automatic_update_delivery', error=type(exc).__name__)), file=sys.stderr)
        return None


def deliver_early_board(day, run_id, doc, number=None, api=None, report=None):
    """Owner 10 Dec: the early form board goes on the RMA issue reply (or today's daily issue for automatic
    runs), clearly labelled EARLY with indicative prices. Private links only; never fails the capture."""
    from operations.private_delivery import BRANCH
    try:
        issue = number if number is not None else day_request_issue(day, api)
        if issue is None:
            return None
        base = f'https://github.com/Spankman/Monty-Private-Archive/blob/{BRANCH}/runs/{day}/{run_id}/'
        body = (f"**Monty EARLY FORM BOARD — indicative prices, NOT current** · {doc.get('early_races', 0)} early-priced of "
                f"{doc.get('assessed_races', 0)} assessed ({doc.get('known_races') or '?'} known today) · "
                f"{len(doc.get('best_bets') or [])} best bets, {len(doc.get('roughies') or [])} roughies · "
                f"[Copyable text]({base}early-board.txt) · [JSON]({base}early-board.json). "
                "Prices are as observed at the time shown on each line; recheck every price before betting. "
                "The official board uses fresh prices only.")
        return (report or issue_delivery.report)(issue, f'early-{run_id}', body)
    except Exception as exc:
        print(json.dumps(dict(stage='early_board_delivery', error=type(exc).__name__)), file=sys.stderr)
        return None


def deliver_single_race_update(req, run_id, sink=None, api=None, report=None):
    """P0 8 Dec: a dispatched (non-issue) single-race request posts its private slip on today's daily issue."""
    from operations.private_delivery import BRANCH, Sink
    try:
        sink = sink or Sink()
        prefix = f"runs/{req['date']}/{run_id}/"
        if not sink.read(prefix + 'combined-assessments.png'):
            return None
        issue = day_request_issue(req['date'], api)
        if issue is None:
            return None
        base = f'https://github.com/Spankman/Monty-Private-Archive/blob/{BRANCH}/{prefix}'
        body = (f"**Monty UPDATED — automatic near-jump check** · {req['meeting']} R{req['race']}: "
                f"[PNG]({base}combined-assessments.png) · [Copyable text]({base}combined-assessments.txt) · "
                "prices valid 5 minutes from capture; recheck before betting.")
        return (report or issue_delivery.report)(issue, f'auto-{run_id}', body)
    except Exception as exc:
        print(json.dumps(dict(stage='single_race_update_delivery', error=type(exc).__name__)), file=sys.stderr)
        return None


def attach_rebuilt_board(req, index):
    from operations.day_board_rebuild import rebuild, links

    summary = rebuild(req['date'])
    if not summary:
        return current_day_board(req['date'])
    index['private_rebuilt_board'] = {key: summary[key] for key in ('path', 'commit', 'ticket_sha256')}
    return links(summary, ticket=req.get('ticket'))


def deliver_recovery_deferral(req, number, run_id, workflow_url, decision):
    from operations.recovery_policy import plain
    index = dict(schema='monty.operations.index.v1', date=req['date'], request_id=number, run_id=run_id,
                 workflow_url=workflow_url, request_status='COMPLETED', status='RECOVERY_DEFERRED',
                 updated_at=utcnow().isoformat(), request=req, recovery_decision=decision)
    try:
        transport.retry(lambda: record_request(index), conflicts=True)
    except issue_delivery.DELIVERY_ERRORS as exc:
        print(json.dumps(dict(request_id=number, stage='recovery_deferral_index',
                              github_status=getattr(exc, 'status', None))), file=sys.stderr)
    body = (f'**Monty COMPLETED — RECOVERY DEFERRED**\nRun: `{run_id}` · [Workflow]({workflow_url})\n\n'
            + plain(decision, ZoneInfo('Australia/Brisbane')))
    if req.get('consolidated'):
        # Owner 12 Dec: a deferred RMA rebuilds the day board from retained forecasts with the current rules
        # (free) instead of returning a slip built under older rules.
        try:
            body += '\n\n' + attach_rebuilt_board(req, index)
            if index.get('private_rebuilt_board'):
                transport.retry(lambda: record_request(index), conflicts=True)
        except Exception as exc:
            print(json.dumps(dict(stage='day_board_rebuild', error=type(exc).__name__)), file=sys.stderr)
            body += '\n\n' + current_day_board(req['date'])
    if not issue_delivery.report(number, 'terminal', body):
        raise RuntimeError('issue_result_delivery_failed')
    print(json.dumps(dict(request_id=number, stage='recovery_deferred', **decision)))


def operate(req, issue, run_id, workflow_url, out):
    issue_output = issue is not None and issue_delivery.enabled()
    if issue_output:
        issue_delivery.report(issue, 'running', f'**Monty RUNNING** · [Workflow]({workflow_url})')
    elif issue is not None:
        try:
            with timed('running_status_write', run_id):
                lifecycle(req, issue, run_id, workflow_url, 'RUNNING')
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
            record_publication_failure(req, issue, run_id, workflow_url)
            raise RuntimeError('publication_failed') from None
    # The runner re-parses the command text: keep automatic/venue recovery intact (8 Dec: 'RMR AUTO' and
    # 'RMR AUTO VENUE x' were passed as plain 'RMR', losing the venue filter and the '-auto' run marker).
    text = (f"RMR AUTO VENUE {req['venue']}" if req.get('venue') else
            'RMR AUTO' if req.get('automatic') and req['command'] == 'RMR' else req['command'])
    args = [sys.executable, 'monty_operations.py', '--command', text,
            '--date', req['date'], '--output', str(out), '--v7-root', 'v7_engine', '--run-id', run_id, '--timings']
    if req.get('country'):
        args += ['--country', req['country']]

    public = out / 'public'
    reason = None
    if req.get('morning_claim'):
        claim = dict(req['morning_claim'], status='ACQUISITION_MAY_HAVE_STARTED')
        write_index(f'morning/{req["date"]}.json', claim)
    try:
        with timed('runner_total', run_id):
            run = subprocess.run(args, capture_output=True, text=True,
                                 timeout=SINGLE_RACE_TIMEOUT if req.get('meeting') else RUNNER_TIMEOUT)
        forward_runner_timings(run.stderr, run_id)
        if not (public / 'receipt.json').exists() or not (public / 'forecast.json').exists():
            reason = 'runner_startup_failed'
        elif run.returncode and json.loads((public / 'receipt.json').read_text())['status'] != 'FAILED':
            reason = 'runner_exited_without_clean_completion'
    except subprocess.TimeoutExpired as exc:
        forward_runner_timings(exc.stderr, run_id)
        reason = 'runner_timeout'
    except OSError:
        reason = 'runner_launch_failed'
    except (ValueError, KeyError):
        reason = 'runner_invalid_receipt'
    if reason:
        # Keep partial files out of the published failure and uploaded public directory.
        if public.exists():
            public.rename(out / 'incomplete')
        failed(out, run_id, req['date'], reason)

    if issue_output:
        forecast, receipt, local = issue_delivery.local_result(req, issue, run_id, workflow_url, public)
        def publish_once():
            existing = read(f'requests/{issue}.json')
            if existing and existing.get('run_id') == run_id and existing.get('forecast_sha256') == local['forecast_sha256']:
                return existing
            return publish(public, run_id, req['date'], issue, workflow_url, request=req)
        try:
            with timed('result_publication', run_id):
                index = transport.retry(publish_once, conflicts=True)
        except issue_delivery.DELIVERY_ERRORS as exc:
            print(json.dumps(dict(request_id=issue, stage='result_publication', error=type(exc).__name__,
                                  github_status=getattr(exc, 'status', None))), file=sys.stderr)
            index = local
        with timed('issue_result_delivery', run_id):
            if not issue_delivery.report(issue, 'terminal', issue_delivery.result_body(req, forecast, receipt, index)):
                raise RuntimeError('issue_result_delivery_failed')
        return index
    try:
        with timed('result_publication', run_id):
            return publish(public, run_id, req['date'], issue, workflow_url, request=req)
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
        completed = record_publication_failure(req, issue, run_id, workflow_url)
        if completed:
            return completed
        raise RuntimeError('publication_failed') from None


def record_publication_failure(req, issue, run_id, workflow_url):
    # A response may have been lost after a successful terminal write.
    path = f'requests/{issue}.json' if issue is not None else f"daily/{req['date']}/latest.json"
    try:
        index = read(path)
        if index and index.get('run_id') == run_id and index.get('receipt_path'):
            return index
        lifecycle(req, issue, run_id, workflow_url, 'FAILED', 'publication_failed')
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
        print(json.dumps(dict(request_id=issue, run_id=run_id, workflow_url=workflow_url,
                              status='FAILED', blocker='publication_status_unavailable')), file=sys.stderr)
    return None


SINGLE_LANE_GRACE_SECONDS = 600


def owned_by_single_lane(number, req, now):
    """A recent single-race request is being answered by its own fast-lane run."""
    created = transport.CREATED.get(number)
    if not req.get('meeting') or not created:
        return False
    try:
        age = (now - datetime.fromisoformat(created.replace('Z', '+00:00'))).total_seconds()
    except ValueError:
        return False
    return age < SINGLE_LANE_GRACE_SECONDS


def work_items(mode, issue, now, run_tag):
    day = now.date().isoformat()
    if mode == 'morning':
        target = os.environ.get('OPERATIONS_DATE')
        if target and target != day:
            return
        request = morning_request(now, run_tag)
        if request:
            yield None, request
        return
    if mode != 'queue':
        from operations.win_strategy import active
        requested_day = os.environ.get('OPERATIONS_DATE') or day
        default_command = 'RMA' if active(requested_day) else 'RM6'
        yield None, command(os.environ.get('OPERATIONS_COMMAND') or default_command, requested_day)
        return

    number = int(issue) if issue else None
    primary = None
    if number is not None:
        try:
            with timed('event_issue_lookup', f'{run_tag}-{number}'):
                primary = transport.retry(lambda: request_for_issue(number))
            if primary is None and issue_delivery.enabled():
                url = f'https://github.com/{transport.REPO}/actions/runs/{os.environ["GITHUB_RUN_ID"]}'
                issue_delivery.report(number, 'terminal',
                    f'**Monty FAILED — request invalid or closed.** Put RM6, RM7, RM6PS, RM7PS '
                    f'or a track and race number in the title. [Workflow]({url})')
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError):
            # Fall back to normal discovery if the direct read was unavailable.
            pass
        if primary is not None:
            yield number, primary

    if os.environ.get('MONTY_LANE') == 'single' and primary is not None:
        # Single-race lane: answer this request only. No backlog sweep, no daily card.
        return

    # Drain the backlog after publishing the event request. This shares fresh
    # captures for matching requests and recovers missed triggers. Single-race
    # requests younger than SINGLE_LANE_GRACE belong to their own fast lane;
    # older ones (a missed trigger) are recovered here, ahead of whole-day work.
    with timed('queue_discovery', run_tag):
        backlog = sorted(((n, req) for n, req in requests()
                          if (primary is None or n != number) and not owned_by_single_lane(n, req, now)),
                         key=lambda item: (number is not None and item[0] != number,
                                           not item[1].get('meeting'), item[0]))
    yield from backlog[:9 if primary is not None else 10]


def main():
    started = monotonic()
    now = datetime.now(ZoneInfo('Australia/Brisbane'))
    mode = os.environ.get('OPERATIONS_MODE', 'daily')
    issue = os.environ.get('OPERATIONS_ISSUE', '')
    workflow_id = os.environ['GITHUB_RUN_ID']
    attempt = os.environ.get('GITHUB_RUN_ATTEMPT', '1')
    run_tag = f'{workflow_id}-{attempt}'
    workflow_url = f'https://github.com/Spankman/Monty-Racing/actions/runs/{workflow_id}'
    publication_failed = False
    completed = {}
    manual_runs = []
    from operations.client import scope, retrieve
    for number, req in work_items(mode, issue, now, run_tag):
        # Leave work queued for the next tick if another full inference may exceed the job budget.
        if monotonic() - started > RUNNER_TIMEOUT:
            break
        if req['view'] == 'status':
            continue
        if (number is not None and req['command'] == 'RMA' and not req.get('automatic') and not req.get('meeting')
                and (req.get('consolidated') or req.get('ticket'))):
            manual_runs.append((number, req['date']))           # owner 13 Dec: manual daily requests are runs
        if req['view'] == 'results':
            if number is not None and issue_delivery.enabled():
                deliver_results_request(req, number)
            continue
        run_id = f'{run_tag}-{number if number is not None else "daily"}'
        out = Path('operations_output') / run_id
        try:
            if number is None and req['command'] == 'RMA':
                latest = transport.retry(lambda: read(f"daily/{req['date']}/latest.json"))
                decision = recovery_decision(req, utcnow())
                if ((latest and transport.reusable(latest, req, utcnow()))
                        or (decision is not None and not decision['worthwhile'])):
                    from operations.day_board_rebuild import rebuild
                    rebuilt = rebuild(req['date'])
                    if rebuilt and issue_delivery.enabled():
                        deliver_automatic_update(req['date'], run_id, morning=True)
                    print(json.dumps(dict(stage='morning_retained_reuse', run_id=run_id,
                                          board_rebuilt=bool(rebuilt), new_provider_calls=0)))
                    continue
            if number is not None:
                issue_output = issue_delivery.enabled()
                try:
                    with timed('request_index_read', run_id):
                        index = transport.retry(lambda: read(f'requests/{number}.json'))
                except (transport.GitHubError, subprocess.TimeoutExpired) as exc:
                    if not issue_output:
                        raise
                    print(json.dumps(dict(request_id=number, stage='request_index_deferred',
                                          error=type(exc).__name__)), file=sys.stderr)
                    continue
                state = request_state(index)
                if issue_output and state in ('QUEUED', 'RUNNING'):
                    try:
                        terminal = transport.retry(lambda: issue_delivery.find(number, 'terminal'))
                    except issue_delivery.DELIVERY_ERRORS:
                        terminal = None
                    if terminal:
                        continue
                elif issue_output:
                    if index.get('forecast_path') and not issue_delivery.find(number, 'terminal'):
                        if not issue_delivery.report(number, 'terminal', issue_delivery.archived_result(req, index)):
                            raise RuntimeError('issue_result_delivery_failed')
                    continue
                if state == 'RUNNING' and not issue_output:
                    # Global workflow concurrency means the previous worker has ended.
                    lifecycle(req, number, index['run_id'], index['workflow_url'], 'FAILED', 'worker_interrupted')
                    continue
                if not issue_output and state != 'QUEUED':
                    continue
                if not issue_output:
                    try:
                        with timed('queued_status_write', run_id):
                            lifecycle(req, number, run_id, workflow_url, 'QUEUED')
                    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
                        record_publication_failure(req, number, run_id, workflow_url)
                        raise RuntimeError('publication_failed') from None

            source = completed.get(scope(req))
            if number is not None and issue_output and not source:
                try:
                    source = transport.recent_scope_index(req, number, utcnow())
                except (transport.GitHubError, subprocess.TimeoutExpired) as exc:
                    # An unavailable lookup does not establish that no capture exists.
                    print(json.dumps(dict(request_id=number, stage='reuse_lookup_deferred',
                                          error=type(exc).__name__)), file=sys.stderr)
                    continue
            if req.get('recovery'):
                # RMR never reuses an ordinary capture (#548 returned #543's 2/41 forecast). It may share a
                # recovery capture under RECOVERY_SHARE_SECONDS old (duplicate concurrent RMRs), and it only
                # buys a capture when the recovery policy says new prices can exist.
                if source and not ((source.get('request') or {}).get('recovery')
                                   and transport.recent(source, utcnow(), RECOVERY_SHARE_SECONDS)) \
                        and not (req.get('consolidated') and transport.reusable(source, req, utcnow())):
                    # RMA may share any still-valid whole-day capture (e.g. an RM6 sent moments earlier).
                    source = None
                if source is None and number is not None and issue_output:
                    decision = recovery_decision(req, utcnow())
                    if decision is not None and not decision['worthwhile']:
                        deliver_recovery_deferral(req, number, run_id, workflow_url, decision)
                        continue
            if (number is not None and issue_output and source
                    and not transport.reusable(source, req, utcnow())
                    and transport.blocked_reusable(source, req, utcnow())
                    and transport.fresh_retry_allowed(source, req)):
                # The owner asked again after seeing the block: one genuine fresh capture.
                req = dict(req, fresh_retry_of=source.get('request_id'))
                print(json.dumps(dict(request_id=number, stage='fresh_retry_after_block',
                                      blocked_request=source.get('request_id'))))
                source = None
            if (number is not None and issue_output and source
                    and not transport.reusable(source, req, utcnow())
                    and transport.blocked_reusable(source, req, utcnow())):
                # Same board was blocked moments ago: report it, spend no credits.
                reused = dict(source, request_id=number, request=req, reused_from_request=source.get('request_id'))
                body = (issue_delivery.archived_result(req, reused) + '\n\nNo new PuntersEdge capture: request #'
                        + str(source.get('request_id')) + ' was blocked under 5 minutes ago on the same board, '
                        'so its result is shown instead of buying another snapshot.')
                try:
                    transport.retry(lambda: record_request(reused), conflicts=True)
                except issue_delivery.DELIVERY_ERRORS as exc:
                    print(json.dumps(dict(request_id=number, stage='blocked_reuse_index',
                                          github_status=getattr(exc, 'status', None))), file=sys.stderr)
                if not issue_delivery.report(number, 'terminal', body):
                    raise RuntimeError('issue_result_delivery_failed')
                print(json.dumps(dict(request_id=number, stage='blocked_reuse', reused_from_request=source.get('request_id'))))
                continue
            if (number is not None and source and source.get('request_status') == 'COMPLETED'
                    and (not issue_output or transport.reusable(source, req, utcnow()))):
                try:
                    cached = transport.retry(lambda: retrieve(source, req=req)) if issue_output else retrieve(source, req=req)
                except issue_delivery.DELIVERY_ERRORS:
                    if not issue_output:
                        raise
                    cached = {}
                if cached.get('source_mode') == 'LIVE' and cached.get('provider') == os.getenv('MONTY_PRICE_PROVIDER','PuntersEdge') and ('view' in cached or cached.get('private_delivery') and cached.get('freshness')=='FRESH'):
                    reused = dict(source, request_id=number, request=req, reused_from_request=source.get('request_id'))
                    if issue_output:
                        from operations.win_strategy import active
                        private = cached.get('private_delivery') or {}
                        if active(req['date']) and req.get('meeting') and private.get('commit'):
                            from operations.private_delivery import publish_reused_race
                            try:
                                reused['private_publication'] = publish_reused_race(private, req, number, utcnow())
                            except (RuntimeError, ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
                                print(json.dumps(dict(request_id=number, stage='scoped_reuse_publication_failed',
                                                      error=type(exc).__name__)), file=sys.stderr)
                                if not issue_delivery.report(number, 'terminal',
                                        '**Monty DELIVERY FAILED** · A verified capture was reused. '
                                        'The requested private slip could not be published. No new capture was requested.'):
                                    raise RuntimeError('issue_result_delivery_failed') from exc
                                continue
                        rebuilt = None
                        if active(req['date']) and req.get('consolidated') and private and not private.get('board_sha256'):
                            try:
                                rebuilt = attach_rebuilt_board(req, reused)
                            except (RuntimeError, ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
                                print(json.dumps(dict(request_id=number, stage='day_board_rebuild_failed',
                                                      error=type(exc).__name__)), file=sys.stderr)
                        body = issue_delivery.archived_result(req, reused)
                        if rebuilt:
                            body += '\n\n' + rebuilt
                        try:
                            transport.retry(lambda: record_request(reused), conflicts=True)
                        except issue_delivery.DELIVERY_ERRORS as exc:
                            print(json.dumps(dict(request_id=number, stage='reuse_index',
                                                  github_status=getattr(exc, 'status', None))), file=sys.stderr)
                        if not issue_delivery.report(number, 'terminal', body):
                            raise RuntimeError('issue_result_delivery_failed')
                    else:
                        record_request(reused)
                    print(json.dumps(reused))
                    continue
            result = operate(req, number, run_id, workflow_url, out)
            completed[scope(req)] = result
            # Owner 8 Dec (Newcastle R5): every run updates the authoritative daily race index.
            from operations import race_index
            race_index.update(req['date'], run_id)
            from operations.win_strategy import active
            if not req.get('meeting') and not active(req['date']):
                from operations import early_board     # 9 Dec two-stage: whole-card early form board
                doc = early_board.publish(req['date'], run_id)
                if doc and issue_delivery.enabled():
                    deliver_early_board(req['date'], run_id, doc, number)
            if number is None and req.get('automatic') and issue_delivery.enabled():
                deliver_automatic_update(req['date'], run_id)
            elif number is None and req['command'] == 'RMA' and active(req['date']) and issue_delivery.enabled():
                deliver_automatic_update(req['date'], run_id, morning=True)
            elif number is None and req.get('meeting') and issue_delivery.enabled():
                deliver_single_race_update(req, run_id)
            print(json.dumps(result))
        except issue_delivery.DELIVERY_ERRORS as exc:
            if number is not None and issue_delivery.enabled():
                try:
                    saved = read(f'requests/{number}.json')
                    body = issue_delivery.archived_result(req, saved) if saved and saved.get('forecast_path') else None
                except issue_delivery.DELIVERY_ERRORS:
                    body = None
                issue_delivery.report(number, 'terminal', body or
                    f'**Monty FAILED** · Worker or issue delivery interrupted ({type(exc).__name__}). '
                    f'[Workflow]({workflow_url}). Check any verified result under the same request before retrying.')
            elif str(exc) != 'publication_failed':
                raise
            publication_failed = True
            print(json.dumps(dict(request_id=number, run_id=run_id, workflow_url=workflow_url,
                                  status='FAILED', blocker='publication_failed')), file=sys.stderr)
    if manual_runs and issue_delivery.enabled():
        from operations import slip_runs
        for number, day in manual_runs:
            try:
                if issue_delivery.find(number, 'terminal'):     # only once the request has been answered
                    slip_runs.record_run(day, number)
            except issue_delivery.DELIVERY_ERRORS as exc:
                print(json.dumps(dict(request_id=number, stage='slip_run', error=type(exc).__name__)), file=sys.stderr)
    if publication_failed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
