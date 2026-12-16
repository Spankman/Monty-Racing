"""BLACK-BOOK-01: deterministic private research nominations and tracking."""
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
from zoneinfo import ZoneInfo


def timestamp(value):
    try:
        result = datetime.fromisoformat(value)
        return result if result.utcoffset() is not None else None
    except (TypeError, ValueError):
        return None


def nominate(receipt):
    """Use only pre-race V6 standard daily roughies with verified horse identity."""
    issued = timestamp(receipt.get('rendered_at'))
    if not issued or not receipt.get('daily_selection_rule'):
        return []
    rows = (receipt.get('daily_roughie_tracking') or {}).get('V6', [])
    nominations = {}
    for pick in rows:
        closes = timestamp(pick.get('price_valid_until'))
        jump = timestamp(pick.get('scheduled_start'))
        horse = pick.get('canonical_horse_id')
        odds = pick.get('odds')
        if (pick.get('qualification') != 'STANDARD' or pick.get('country') != 'AU'
                or pick.get('horse_identity_verified') is not True or not horse
                or type(odds) not in (int, float) or not 10 <= odds < float('inf')
                or not closes or not jump or not issued < min(jump, closes)):
            continue
        identity = [receipt['date'], pick['meeting'], str(pick['race']), str(horse), 'V6']
        key = sha256(json.dumps(identity, separators=(',', ':')).encode()).hexdigest()
        nominations[key] = dict(nomination_id=key, canonical_horse_id=str(horse),
                                nominated_race=identity[:3], engine='V6', run=receipt['run_id'],
                                recorded_at=issued.isoformat(), runner_number=str(pick['number']),
                                horse=pick['horse'], odds=odds, rule='BLACK-BOOK-01',
                                status='AWAITING_VERIFIED_NEXT_START')
    return sorted(nominations.values(), key=lambda item: item['nomination_id'])


def track(nominations, starts):
    """Resolve only an independently verified first subsequent start and final result."""
    for nomination in nominations:
        issued = timestamp(nomination['recorded_at'])
        verified = [row for row in starts
                    if row.get('canonical_horse_id') == nomination['canonical_horse_id']
                    and row.get('first_start_after_nomination_verified') is True
                    and row.get('australian_thoroughbred_flat') is True
                    and row.get('nomination_id') == nomination['nomination_id']
                    and row.get('decision_field_verified') is True
                    and row.get('result_verified') is True
                    and timestamp(row.get('actual_start')) is not None
                    and issued is not None and timestamp(row['actual_start']) > issued
                    and type(row.get('position')) is int and row['position'] > 0
                    and row.get('source_reference') and row.get('race_identity')
                    and row['race_identity'] != nomination.get('nominated_race')]
        if len(verified) == 1:
            row = verified[0]
            yield dict(nomination, status='RESEARCH_RESULT_VERIFIED', next_race=row['race_identity'],
                       next_started_at=row['actual_start'], finishing_position=row['position'],
                       result_source=row['source_reference'])
        else:
            yield nomination


def cached_followups(root, skip=()):
    """Update existing nominations when independent next-start evidence arrives."""
    updates = {}
    for path in sorted((root / 'black-book').glob('????-??-??-verified-starts.json')):
        day = path.name.removesuffix('-verified-starts.json')
        if day in skip:
            continue
        ledger = path.with_name(f'{day}.json')
        if not ledger.is_file():
            continue
        original = json.loads(ledger.read_text())
        evidence = json.loads(path.read_text())
        if (original.get('date') != day or original.get('research_only') is not True
                or evidence.get('date') != day or not isinstance(evidence.get('starts'), list)):
            continue
        nominations = original.get('nominations') or []
        updated = list(track(nominations, evidence['starts']))
        if updated != nominations:
            updates[f'black-book/{day}.json'] = json.dumps(dict(original, nominations=updated), indent=1).encode()
    return updates


# The dated #660 tables remain source evidence. This is their current owner-facing index.
MASTER = 'black-book/master.json'
DISPLAY = 'black-book/README.md'
SCHEMA = 'monty.black-book-master.v1'


def name_key(name):
    import unicodedata
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKC', name).casefold()
                            if c not in "'’‘").split())


def load_master(sink, *, ref=None):
    raw = sink.read(MASTER, ref=ref)
    if not raw:
        raise ValueError('Master Black Book unavailable')
    document = json.loads(raw)
    if document.get('schema') != SCHEMA or not isinstance(document.get('horses'), list):
        raise ValueError('Unrecognised Master Black Book schema')
    return document


def edit_horse(document, action, horse, event, *, source, added_on=None, canonical_id=None, recorded_at=None):
    """Keep immutable events and treat an unattested name as pending identity."""
    horse = ' '.join(horse.split())
    if not horse or len(horse) > 100 or action not in ('ADD', 'REMOVE'):
        raise ValueError('Invalid Black Book command')
    rows = document['horses']
    if any(e['id'] == event for r in rows for e in r['history']):
        return False
    matches = [r for r in rows if (canonical_id and r.get('canonical_horse_id') == canonical_id)
               or name_key(r['horse']) == name_key(horse)]
    if len(matches) > 1 or (matches and canonical_id and matches[0].get('canonical_horse_id') not in (None, canonical_id)):
        raise ValueError('Ambiguous horse identity')
    if matches:
        row = matches[0]
    elif action == 'REMOVE':
        raise ValueError('Black Book horse not found')
    else:
        row = dict(horse=horse, canonical_horse_id=None, date_added=added_on, history=[], next_start=None,
                   subsequent_results=[])
        rows.append(row)
    if canonical_id:
        row['canonical_horse_id'] = canonical_id
    row['identity_status'] = 'VERIFIED' if row.get('canonical_horse_id') else 'PENDING'
    was_active = row.get('active')
    row['active'] = action == 'ADD'
    if was_active != row['active']:
        row['tracking_status'] = 'ACTIVE' if row['active'] else 'INACTIVE'
        row['assessment_reset_on'] = added_on
        row['next_start'] = None
    row['history'].append(dict(id=event, action=action, source=source, recorded_on=added_on,
                               recorded_at=recorded_at))
    return True


BRISBANE = ZoneInfo('Australia/Brisbane')


def effective_time(event):
    exact = timestamp(event.get('recorded_at')) or timestamp(event.get('recorded_on'))
    if exact:
        # The result that caused automatic removal belongs to the active period.
        return exact + timedelta(microseconds=1) if event['action'] == 'AUTO_REMOVE' else exact
    try:
        day = date.fromisoformat(event.get('recorded_on') or '')
    except ValueError:
        return None
    if event['action'] == 'ADD':
        day += timedelta(days=1)
    return datetime.combine(day, time.min, BRISBANE)


def active_since(horse, when):
    events = [(stamp, i, event['action']) for i, event in enumerate(horse['history'])
              if (stamp := effective_time(event)) is not None and stamp <= when]
    if not events:
        return None
    active = None
    for stamp, _, action in sorted(events):
        if action == 'ADD':
            active = active or stamp
        elif action in ('REMOVE', 'AUTO_REMOVE'):
            active = None
    return active


def tracked_results(horse):
    return [result for result in horse.get('subsequent_results', [])
            if (start := timestamp(result.get('started_at'))) and active_since(horse, start)]


def open_match(horse, now, day=None):
    match = horse.get('next_start') or {}
    start = timestamp(match.get('start'))
    return bool(horse['active'] and start and start > now and (day is None or match.get('date') == day))


def render_master(document, mode='LIST', day=None, *, now=None):
    now = now or datetime.now(timezone.utc)
    rows = sorted(document['horses'], key=lambda r: name_key(r['horse']))
    active = [r for r in rows if r['active']]
    lines = ['# Monty Master Black Book', '', f'**{len(active)} active · {len(rows) - len(active)} inactive**', '']
    if mode == 'TODAY':
        active = [r for r in active if open_match(r, now, day)]
        if not active:
            lines.append('No verified matches in the retained fields for this date.')
    if mode == 'RESULTS':
        results = [result for row in rows for result in tracked_results(row)]
        n = len(results)
        placed = [r['placed'] for r in results if type(r.get('placed')) is bool]
        settled = [r for r in results if type(r.get('settled_win_odds')) in (float, int)
                   and 1 < r['settled_win_odds'] < float('inf')]
        net = sum(r['settled_win_odds'] for r in settled if r['position'] == 1) - len(settled)
        wins = sum(r['position'] == 1 for r in results)
        lines.append(f"Overall wins: {wins}/{n}" + (f" ({wins / n:.1%})" if n else " · no verified starts"))
        if placed:
            lines.append(f"Overall places: {sum(placed)}/{len(placed)} ({sum(placed)/len(placed):.1%})")
        else:
            lines.append("Overall places: no verified place status")
        if settled:
            lines.append(f"Hypothetical $1 win ROI: {net/len(settled):+.1%} over {len(settled)} verified prices")
        else:
            lines.append("Hypothetical ROI: no verified settlement prices")
        lines.append("")
        active = rows
    for row in active:
        label = row['horse'].replace('|', '\\|').replace('<', '&lt;').replace('>', '&gt;')
        detail = []
        if row.get('tracking_status') == 'UNDER_REVIEW':
            detail.append('under review')
        if not row['active']:
            detail.append('inactive')
            removals = [e['reason'] for e in row['history'] if e['action'] == 'AUTO_REMOVE' and 'reason' in e]
            if removals:
                detail.append(removals[-1])
        if row['identity_status'] != 'VERIFIED':
            detail.append('identity pending')
        if row.get('date_added'):
            detail.append(f"added {row['date_added']}")
        if mode != 'RESULTS' and open_match(row, now):
            race = row['next_start']
            detail.append(f"{race['meeting']} R{race['race']} · {race['start']}")
            if race.get('odds'):
                quote = race.get('price_observed_at') or 'time unavailable'
                detail.append(f"${race['odds']:.2f} as captured ({quote})")
        if mode == 'RESULTS':
            results = tracked_results(row)
            places = [r['placed'] for r in results if type(r.get('placed')) is bool]
            detail.append(f"{len(results)} verified starts · {sum(r['position'] == 1 for r in results)} wins")
            if places:
                detail.append(f"{sum(places)}/{len(places)} verified places")
        lines.append(f"- **{label}**" + (' · ' + ' · '.join(detail) if detail else ''))
    if mode == 'LIST':
        inactive = [r['horse'] for r in rows if not r['active']]
        if inactive:
            lines.extend(('', 'Inactive (history retained): ' + ', '.join(inactive)))
    return '\n'.join(lines) + '\n'


def from_nominations(document, nominations):
    added = 0
    for row in nominations:
        if any(not existing['active'] and (existing.get('canonical_horse_id') == row['canonical_horse_id']
                   or name_key(existing['horse']) == name_key(row['horse'])) for existing in document['horses']):
            continue
        added += edit_horse(document, 'ADD', row['horse'], row['nomination_id'], source=row,
                            added_on=timestamp(row['recorded_at']).astimezone(BRISBANE).date().isoformat(),
                            recorded_at=row['recorded_at'], canonical_id=row['canonical_horse_id'])
    return added


def check_field(document, forecast, now):
    """Match only provider/authority-verified canonical IDs on retained pre-jump fields."""
    active = {r['canonical_horse_id']: r for r in document['horses']
              if r['active'] and r.get('canonical_horse_id')}
    from operations.meeting_names import normal

    observed = timestamp(forecast.get('captured_at')) or now
    if observed > now:
        raise ValueError('Future Black Book capture')
    fields, matches = {}, {}
    for race in forecast.get('races', []):
        start = timestamp(race.get('scheduled_start'))
        if not start or race.get('country') not in ('AU', 'NZ'):
            continue
        key = (race['country'], normal(race['meeting']), str(race['race']))
        runners = race.get('models', {}).get('V6', {}).get('ranked_runners', [])
        fields[key] = race
        if start <= now or race.get('abandoned') or race.get('cancelled'):
            continue
        for runner in runners:
            identity = runner.get('canonical_horse_id')
            if (identity in active and runner.get('horse_identity_verified') is True
                    and runner.get('scratched') is not True):
                odds = runner.get('odds')
                match = dict(date=forecast['date'], meeting=race['meeting'], race=str(race['race']),
                             start=start.isoformat(), country=race['country'], odds=odds if type(odds) in (int, float) and 1 < odds < float('inf') else None,
                             price_observed_at=race.get('price_observed_at'), run=forecast.get('run_id'),
                             field_observed_at=observed.isoformat())
                if identity not in matches or start < timestamp(matches[identity]['start']):
                    matches[identity] = match
    changes = 0
    for identity, horse in active.items():
        old = horse.get('next_start')
        previous = timestamp(horse.get('field_checked_at') or (old or {}).get('field_observed_at'))
        since = active_since(horse, now)
        if (previous and observed <= previous) or (since and observed < since):
            continue
        match = matches.get(identity)
        if not match and old and open_match(horse, now):
            key = (old.get('country'), normal(old['meeting']), str(old['race']))
            # A newer retained observation of the same race supersedes its prior match.
            known_race = key in fields or (key[0] is None and any(k[1:] == key[1:] for k in fields))
            if not known_race or old.get('date') != forecast['date']:
                match = old
        if old != match:
            horse['field_checked_at'] = observed.isoformat()
            horse['next_start'] = match
            changes += 1
    return changes


def parse_command(text):
    import re
    match = re.fullmatch(r'BBK(?:\s+(?:(TODAY|RESULTS)|(ADD|REMOVE)\s+(.+)))?', text.strip(), re.I)
    if not match:
        return None
    view, action, horse = match.groups()
    return (view or action or 'LIST').upper(), horse


def assessment(row):
    evidence = row.get('assessment')
    if not isinstance(evidence, dict) or evidence.get('verified') is not True or not evidence.get('reason'):
        return {'decision': 'UNKNOWN'}
    if evidence.get('unlucky_or_interference') is True or evidence.get('suitable_conditions') is False:
        return {'decision': 'EXCUSED', 'reason': evidence['reason']}
    if evidence.get('suitable_conditions') is not True or evidence.get('against_original_reason') is not True:
        return {'decision': 'UNKNOWN'}
    if evidence.get('early_removal_verified') is True:
        return {'decision': 'EARLY_REMOVAL', 'reason': evidence['reason']}
    if type(evidence.get('disappointing')) is bool:
        return {'decision': 'DISAPPOINTING' if evidence['disappointing'] else 'SATISFACTORY',
                'reason': evidence['reason']}
    return {'decision': 'UNKNOWN'}


def reassess(horse):
    if not horse['active']:
        return
    streak = 0
    current = active_since(horse, datetime.max.replace(tzinfo=timezone.utc))
    for result in sorted(tracked_results(horse), key=lambda row: timestamp(row['started_at'])):
        when = timestamp(result['started_at'])
        if current is None or when < current:
            continue
        evidence = result.get('assessment') or {}
        decision = evidence.get('decision')
        if decision == 'EXCUSED':
            continue
        if decision in ('DISAPPOINTING', 'EARLY_REMOVAL'):
            streak += 1
            if streak >= 3 or decision == 'EARLY_REMOVAL':
                horse.update(active=False, tracking_status='REMOVED', disappointing_streak=streak, next_start=None)
                horse['history'].append(dict(id='review:' + str(horse['canonical_horse_id']) + ':' + result['started_at'], action='AUTO_REMOVE',
                    source=result['source_reference'], reason=evidence['reason'], recorded_on=result['started_at']))
                return
        else:
            streak = 0
    horse.update(disappointing_streak=streak, tracking_status='UNDER_REVIEW' if streak >= 2 else 'ACTIVE')


def apply_results(document, evidence):
    """Record only independently verified official results at an exact canonical identity."""
    indexed = {r['canonical_horse_id']: r for r in document['horses'] if r.get('canonical_horse_id')}
    count = 0
    touched = {}
    for row in evidence:
        horse = indexed.get(row.get('canonical_horse_id'))
        start = timestamp(row.get('actual_start'))
        key = row.get('race_identity')
        if (not horse or not key or not start or not row.get('source_reference')
                or not active_since(horse, start)
                or row.get('result_verified') is not True or row.get('decision_field_verified') is not True
                or type(row.get('position')) is not int or row['position'] <= 0
                or any(r['race_identity'] == key for r in horse['subsequent_results'])
                or not (row.get('black_book_subsequent_verified') is True
                        or (row.get('first_start_after_nomination_verified') is True
                            and any(e['id'] == row.get('nomination_id') for e in horse['history'])))):
            continue
        horse['subsequent_results'].append(dict(race_identity=key, started_at=start.isoformat(),
            position=row['position'], placed=row.get('placed'), source_reference=row['source_reference'],
            settled_win_odds=row.get('settled_win_odds') if row.get('settlement_price_verified') is True else None,
            assessment=assessment(row)))
        touched[id(horse)] = horse
        count += 1
    for horse in touched.values():
        reassess(horse)
    return count


def update(sink, action):
    """Optimistic whole-register updates, preserving concurrent owner commands."""
    from operations.private_delivery import RefConflict
    for _ in range(4):
        head = sink.api('git/ref/heads/' + sink.branch)['object']['sha']
        doc = load_master(sink, ref=head)
        before = json.dumps(doc, sort_keys=True)
        action(doc)
        after = json.dumps(doc, sort_keys=True)
        if before == after:
            return doc
        try:
            sink.commit({MASTER: (json.dumps(doc, ensure_ascii=False, indent=2) + '\n').encode(),
                         DISPLAY: render_master(doc).encode()}, retries=0, expected_head=head, message='Update private Master Black Book [skip ci]')
            return doc
        except RefConflict:
            continue
    raise RefConflict('Master Black Book update conflicted repeatedly')


def maintain_day(sink, day, forecast=None, now=None):
    """A read-only source pull with private writes to the existing Master Black Book."""
    from datetime import timezone
    now = now or datetime.now(timezone.utc)
    if forecast is None:
        pointer = json.loads(sink.read(f'daily/{day}/latest.json') or b'{}')
        run = pointer.get('run_id', '')
        if not run or not str(run).replace('-', '').replace('_', '').isalnum():
            return 0
        base = f'runs/{day}/{run}/'
        original = sink.read(base + 'forecast.json')
        if not original or sha256(original).hexdigest() != pointer.get('forecast_sha256'):
            raise ValueError('Black Book forecast hash mismatch')
        forecast = json.loads(original)
    if forecast.get('date') != day:
        raise ValueError('Black Book source date mismatch')
    updates = update(sink, lambda doc: check_field(doc, forecast, now))
    today = [r for r in updates['horses'] if open_match(r, now, day)]
    return len(today)


def nightly(sink, root):
    """Reuse #660's compatible nomination and verified-next-start sources."""
    def reconcile(doc):
        for path in sorted((root / 'slips').glob('????-??-??.json')):
            ledger = json.loads(path.read_text())
            if ledger.get('schema') != 'monty.slip-runs.v1':
                continue
            for entry in ledger.get('runs', []):
                if entry.get('issue'):
                    receipt = dict(date=path.stem, run_id=f"issue-{entry['issue']}",
                                   rendered_at=entry['published_at'], daily_selection_rule=True,
                                   daily_roughie_tracking={'V6': entry.get('roughies', [])})
                    from_nominations(doc, nominate(receipt))
        for path in sorted((root / 'black-book').glob('????-??-??.json')):
            data = json.loads(path.read_text())
            if data.get('date') == path.stem and data.get('research_only') is True:
                from_nominations(doc, data.get('nominations', []))
        evidence = []
        for path in sorted((root / 'black-book').glob('????-??-??-verified-starts.json')):
            data = json.loads(path.read_text())
            if data.get('date') == path.name[:10]:
                evidence.extend(data.get('starts', []))
        apply_results(doc, evidence)
    return update(sink, reconcile)
