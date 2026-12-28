"""Staged read-only PuntersEdge acquisition. Never an automatic model fallback.

Raw responses are personal-use data and must remain private. No provider picks,
account mutation, wager/betslip routes, signup or billing requests are supported.
"""
from datetime import datetime,timezone
from threading import Lock
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode
import hashlib,json,os,time
from operations.data_acquisition import record_usage

BASE='https://api.puntersedge.online'
LAST_BOARD = None   # raw board of the latest read, for operations/quote_archive.py (private only)
COSTS={'/v1/usage':0,'/v1/racing/events':1,'/v1/racing/next-to-go':4,
       '/v1/racing/acceptances':2,'/v1/racing/form':3,'/v1/racing/horses/form':3,
       '/v1/racing/horses/runs':3,'/v1/racing/results':2,'/v1/racing/results/coverage':0,
       '/v1/racing/changes':2,'/v1/racing/track-conditions':1,'/v1/racing/markets':2,
       '/v1/racing/price-history':5}



NEXT_DAY_REASON = 'Another day\'s race on the rolling board (not today\'s card)'

class ProviderError(RuntimeError):pass
PLAN_REFUSED={'PuntersEdge HTTP 402','PuntersEdge HTTP 403'}   # endpoint not on the current plan
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None


class Client:
    def __init__(self,key=None,*,budget=40,opener=None,sleeper=time.sleep,observer=None):
        self._key=key or os.getenv('PUNTERSEDGE_API_KEY','')
        if not self._key:raise ProviderError('PuntersEdge credential unavailable')
        self.open=opener or build_opener(NoRedirect()).open
        self.observer=observer;self.observer_errors=[];self.sleep=sleeper;self.budget=budget;self.reserved=0;self.budget_lock=Lock();self.usage=[];self.responses=[]

    def get(self,path,params=None,*,command='STAGING',retry=True):
        from operations.live_priority import wait_for_live
        wait_for_live()
        if command.strip().upper()=='C':raise ProviderError('C cannot acquire data')
        if path not in COSTS:raise ProviderError('Unsupported read-only provider route')
        estimated_cost=COSTS[path]
        if path=='/v1/racing/next-to-go':
            requested=int((params or {}).get('limit',(params or {}).get('num_races',10)))
            if not 1<=requested<=200:raise ProviderError('Unsupported requested race count')
            estimated_cost=2 if requested<=20 else 3 if requested<=60 else 4
        url=BASE+path+('?' + urlencode(params) if params else '')
        for attempt in range(2 if retry else 1):
            with self.budget_lock:
                if self.reserved+estimated_cost>self.budget:raise ProviderError('Staging request budget reached')
                self.reserved+=estimated_cost
            started=time.monotonic();request_at=datetime.now(timezone.utc).isoformat()
            req=Request(url,headers={'X-API-Key':self._key,'Accept':'application/json','User-Agent':'Monty-personal-staging/1.0'})
            try:
                with self.open(req,timeout=20) as response:
                    body=response.read(10_000_001);headers=response.headers;status=response.status
                record_usage(self.usage,url,status,headers,command,started)
                if len(body)>10_000_000:raise ProviderError('Provider response exceeds bound')
                if self.observer is not None:
                    try:self.observer(body,path)
                    except Exception:self.observer_errors.append('raw_observer_failed')
                value=json.loads(body)
                if not isinstance(value,(dict,list)):raise ProviderError('Unexpected provider payload')
                self.responses.append(dict(endpoint=path,request_at=request_at,received_at=datetime.now(timezone.utc).isoformat(),
                    response_date=headers.get('Date'),cache_control=headers.get('Cache-Control'),
                    sha256=hashlib.sha256(body).hexdigest(),bytes=len(body),status=status))
                return value
            except HTTPError as exc:
                record_usage(self.usage,url,exc.code,exc.headers,command,started)
                if retry and attempt==0 and exc.code in (429,500,502,503,504):
                    try:delay=max(.5,float(exc.headers.get('Retry-After','1')))
                    except ValueError:delay=1
                    if delay<=30:self.sleep(delay);continue
                raise ProviderError('PuntersEdge HTTP '+str(exc.code)) from None
            except (URLError,TimeoutError,OSError):
                record_usage(self.usage,url,None,{},command,started)
                if retry and attempt==0:self.sleep(.5);continue
                raise ProviderError('PuntersEdge transport failure') from None
            except (ValueError,TypeError):raise ProviderError('PuntersEdge JSON contract failure') from None


def safe_usage(value):
    """No email, key metadata, billing links or upgrade URLs in reports."""
    keys=('plan','credits_used','credits_limit','credits_remaining','period_start','next_reset_at','reset_at')
    return {k:value[k] for k in keys if k in value and isinstance(value[k],(str,int,float))}


BOOKS={'tab':'TAB','sportsbet':'Sportsbet','ladbrokes_au':'Ladbrokes','neds':'Neds',
       'pointsbetau':'PointsBet','tabtouch':'TABtouch','unibet':'Unibet','betdeluxe':'BetDeluxe','playup':'PlayUp'}


BOOK_ORDER=('tab','sportsbet','ladbrokes_au','neds','pointsbetau','tabtouch','unibet','betdeluxe','playup')


# Dated incident correction. Never blacklist a shared venue across dates.
DATED_NON_THOROUGHBRED = {'2026-12-09': {'taree', 'q1lakeside'}}
def outside_thoroughbred(day, venue):
    # The generic provider horse category does not establish racing discipline.
    return identity_name(venue) in DATED_NON_THOROUGHBRED.get(day, ())


def canonical_race(race,*,day,book='tab',acceptance=None):
    """One explicit full fixed-WIN book -> existing feature builder, no fitting.

    Non-poll time bases remain timestamp-unverified. No best-of-book synthesis,
    name-derived national identity, historical stats, expert or exotic inputs.
    A returned payload supports provisional scoring; it is never betting approval.
    """
    from operations.market_integrity import timestamp
    from zoneinfo import ZoneInfo
    if book not in BOOKS:raise ProviderError('Unsupported named fixed bookmaker')
    if race.get('country')!='AU' or race.get('category')!='horse':raise ProviderError('Confirmed AU thoroughbred race required')
    if outside_thoroughbred(day, race.get('venue')):
        raise ProviderError('Non-thoroughbred race excluded')
    # Live production returned this harness venue under category=horse. Do not
    # treat that broad provider category as independent thoroughbred evidence.
    venue_key = ' '.join(str(race.get('venue', '')).casefold().split())
    quarantine = {'globe derby': 'Globe Derby', 'globe derby park': 'Globe Derby',
                  'albion park': 'Albion Park'}
    if venue_key in quarantine:
        raise ProviderError(f'Venue discipline unverified for thoroughbred inference; {quarantine[venue_key]} quarantined')
    if (race.get('market_closed_at') or race.get('inplay_at') or race.get('inplay') is True
            or str(race.get('status','')).casefold() in ('closed','final','resulted','abandoned','cancelled','canceled')):
        raise ProviderError('Race explicitly closed or in play')
    jump=timestamp(race['start_time'])
    if jump.astimezone(ZoneInfo('Australia/Brisbane')).date().isoformat()!=day:raise ProviderError('Race date mismatch')
    declarations={};seen=set();runners=[]
    for r in race.get('runners',[]):
        number=str(r.get('number'))
        if not number.isdigit() or int(number)<1 or not isinstance(r.get('name'),str) or not r['name'].strip() or number in seen:
            raise ProviderError('Invalid or duplicate runner identity')
        seen.add(number);declarations[number]=r['name']
        quotes=[q for q in r.get('bookmakers',[]) if q.get('key')==book]
        if len(quotes)!=1:raise ProviderError('Complete single-book field required')
        q=quotes[0];p=q.get('win_price')
        if type(p) not in (int,float) or not 1<p<float('inf'):raise ProviderError('Invalid fixed-win price')
        offer=dict(bookmaker=BOOKS[book],win=p,_collector='PuntersEdge')
        # next-to-go age_basis=poll is the collector's own read; last_update
        # there is not /markets.observed_at (a last price-change clock).
        if q.get('age_basis')=='poll' and q.get('last_update'):
            timestamp(q['last_update'])  # No naive timestamps or invented UTC.
            offer['captured_at']=q['last_update']
        row=dict(number=r['number'],name=r['name'],is_scratched=False,odds=[offer],
            fixed_win=p,fixed_win_bookmaker=BOOKS[book])
        for source,target in [('barrier','barrier'),('weight','weight'),('jockey','jockey'),('trainer','trainer')]:
            if r.get(source) is not None:row[target]=r[source]
        runners.append(row)
    if len(runners)<2:raise ProviderError('At least two active runners required')
    for r in race.get('scratchings',[]) or []:
        number=str(r.get('number'))
        if not number.isdigit() or int(number)<1 or number in seen or not r.get('name'):raise ProviderError('Conflicting scratching identity')
        seen.add(number);declarations[number]=r['name']
        runners.append(dict(number=r['number'],name=r['name'],is_scratched=True))
    if acceptance is not None:
        # Explicit number+name+scratching agreement, never name-only crosswalk.
        expected={str(r['number']):(r['name'],r['scratched']) for r in acceptance}
        actual={str(r['number']):(r['name'],r['is_scratched']) for r in runners}
        if len(expected)!=len(acceptance) or expected!=actual:raise ProviderError('Acceptance field mismatch')
    meeting=dict(venue=race['venue'],country='AU',type='T',date=day,races=[dict(number=race['race_number'],
        jump_time=race['start_time'],status='open',name=race.get('race_name'),race_class=race.get('race_class'),
        distance_m=race.get('distance_m'),track_condition=race.get('track_condition'),runner_count=len(runners),runners=runners)])
    return dict(success=True,data=[meeting],meta=dict(has_more=False,provider='PuntersEdge',
        source_race_id=race.get('race_id'),independent_verification=False,historical_features_joined=False))

def race_key(venue, race_number):
    name = venue.get('venue_id') or venue.get('venue')
    if not isinstance(name, str) or not name.strip() or not str(race_number).isdigit():
        raise ValueError('Invalid venue or race number')
    return name.strip().casefold(), str(int(race_number))


def dated_acceptances(client, day, command):
    """Capture a same-provider declaration inventory without claiming verification."""
    payload = client.get('/v1/racing/acceptances', {'date': day}, command=command)
    if (not isinstance(payload, dict) or payload.get('date') != day
            or not isinstance(payload.get('meetings'), list)):
        raise ProviderError('Unexpected dated acceptances contract')
    by_key, by_id = {}, {}
    for meeting in payload['meetings']:
        if outside_thoroughbred(day, meeting.get('venue')):
            continue
        for race in meeting.get('races', []):
            key = race_key(meeting, race['race_number'])
            race_id = race.get('race_id')
            if key in by_key or (race_id and race_id in by_id):
                raise ProviderError('Ambiguous dated acceptance race identity')
            by_key[key] = (meeting['venue'], dict(race, acceptance_as_of=meeting.get('as_of')))
            if race_id:
                by_id[race_id] = key
    return by_key, by_id


OPEN_MARKET = 'OPEN'
SHUT_MARKET = {'CLOSED', 'SUSPENDED'}


def live_state(event, board_race, now, advertised_start):
    """Live market state for one race from the provider's own fields (no extra calls).

    /v1/racing/events carries market_status (OPEN, SUSPENDED, CLOSED) from PointsBet, which closes its
    book at the jump, plus market_closed_at; the board race carries market_closed_at too. Exchange-only
    fields (inplay, inplay_at) read null on customer plans. A race is OPEN only on an explicit OPEN with
    no closure stamp; CLOSED on any closure stamp, in-play flag or CLOSED/SUSPENDED status; otherwise
    UNVERIFIED. Before the advertised start an UNVERIFIED race may still be assessed (as before); after
    it, only an OPEN race may."""
    event = event if isinstance(event, dict) else {}
    board_race = board_race if isinstance(board_race, dict) else {}
    status = str(event.get('market_status') or board_race.get('market_status') or '').upper() or None
    board_status = str(board_race.get('market_status') or '').upper()
    terminal = {'closed', 'jumped', 'running', 'resulted', 'final', 'abandoned', 'cancelled', 'canceled'}
    closed = event.get('market_closed_at') or board_race.get('market_closed_at')
    inplay = (event.get('inplay') is True or board_race.get('inplay') is True
              or event.get('inplay_at') or board_race.get('inplay_at'))
    base = dict(market_status=status, market_closed_at=closed, source=event.get('market_state_source') or board_race.get('market_state_source'),
                checked_at=now.isoformat(), advertised_start=advertised_start)
    if (closed or inplay or status in SHUT_MARKET or board_status in SHUT_MARKET
            or any(str(row.get('status') or '').casefold() in terminal for row in (event, board_race))):
        return dict(base, state='CLOSED', reason='Race explicitly closed or in play')
    if status == OPEN_MARKET:
        return dict(base, state='OPEN', reason='Market verified open')
    return dict(base, state='UNVERIFIED', reason='Live race status unverified after advertised start')


def merge_provider_duplicates(board):
    """PuntersEdge sometimes lists one race twice under two race_ids.

    * 6 Dec (#567): Hawkesbury R2-R7 twice with the same start time.
    * 6 Dec (#582/#583): Hawkesbury listed again as a single-book (Unibet) shadow meeting whose advertised
      starts were wrong (real R7 03:35Z, shadow R7 06:30Z). The two R7s collided on (venue, race) and the
      board dropped BOTH, so the whole meeting vanished.

    Two entries are the same race only when venue and race number agree AND every saddlecloth names the same
    horse in both. Same start: keep the fresher oldest quote. Different starts: keep the EARLIER advertised
    start (the conservative start-time safeguard -- a passed start still needs a verified open market) and
    record the conflict. Anything less stays a conflict (both dropped, as before)."""
    if not isinstance(board, list):
        return board, []
    groups = {}
    for i, source in enumerate(board):
        if isinstance(source, dict):
            k = (str(source.get('venue') or '').strip().casefold(), str(source.get('race_number')))
            groups.setdefault(k, []).append(i)
    drop, merged = set(), []
    for (venue, race), idx in groups.items():
        if len(idx) != 2:
            continue
        a, b = (board[i] for i in idx)
        names = [{str(r.get('number')): identity_name(r.get('name')) for r in (x.get('runners') or [])} for x in (a, b)]
        if not names[0] or names[0] != names[1]:
            continue
        starts = [str(x.get('start_time')) for x in (a, b)]
        if starts[0] == starts[1]:
            age = [x.get('data_age_seconds') if isinstance(x.get('data_age_seconds'), (int, float)) else float('inf') for x in (a, b)]
            keep = 0 if age[0] <= age[1] else 1
            conflict = None
        else:
            from operations.market_integrity import timestamp
            try:
                keep = 0 if timestamp(starts[0]) <= timestamp(starts[1]) else 1
            except (TypeError, ValueError):
                continue
            conflict = dict(kept=starts[keep], dropped=starts[1 - keep])
        drop.add(idx[1 - keep])
        merged.append(dict(meeting=a.get('venue'), race=race, kept_race_id=(a, b)[keep].get('race_id'),
                           dropped_race_id=(a, b)[1 - keep].get('race_id'), runners=len(names[0]),
                           **(dict(start_time_conflict=conflict) if conflict else {})))
    return [x for i, x in enumerate(board) if i not in drop], merged


POST_START_QUOTE_SECONDS = 90


def resolve_sponsored_meetings(declarations, acceptance_ids, board, *, threshold=0.8):
    """Acceptances sometimes carry a sponsored meeting name ("Beaumont Newcastle") while the price
    board uses the plain venue ("Newcastle"). Re-key an acceptance race to the board race only when
    the sponsored name ends with the board venue as whole words, the race numbers match, every shared
    saddlecloth names the same horse and at least 80% of the smaller field (minimum 4 runners) match.
    Anything less stays separate (never merged on name alone). Returns (declarations, ids, aliases)."""
    boards, by_name = {}, {}
    for source in board if isinstance(board, list) else []:
        try:
            key = race_key(source, source['race_number'])
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        boards[key] = source
        by_name[(str(source.get('venue') or '').strip().casefold(), str(int(source['race_number'])))] = (key, source)
    board_ids = {s.get('race_id') for s in boards.values() if s.get('race_id')}
    venues = {name for name, _ in by_name}
    out, aliases = dict(declarations), []
    for (meeting, race), (name, decl) in declarations.items():
        if (meeting, race) in boards or decl.get('race_id') in board_ids:
            continue
        label = str(name or '').strip().casefold()
        plain = [v for v in venues if v and v != label and label.endswith(' ' + v)]
        if not plain:
            from operations.meeting_names import course_venue
            course = course_venue(label)
            plain = [v for v in venues if course and v == course]
        if len(plain) != 1:
            continue
        record = dict(sponsored=name, canonical=plain[0], race=race, verified=False)
        found = by_name.get((plain[0], race))
        if found is None:
            aliases.append(dict(record, reason='no board race with that number'))
            continue
        target, source = found
        declared = {str(r.get('number')): identity_name(r.get('runner_name')) for r in decl.get('runners', [])}
        observed = {str(r.get('number')): identity_name(r.get('name')) for r in source.get('runners', []) or []}
        shared = declared.keys() & observed.keys()
        agree = sum(declared[n] == observed[n] for n in shared)
        record.update(declared_runners=len(declared), matching_runners=agree)
        smaller = min(len(declared), len(observed))   # scratchings shrink one side
        if not declared or agree != len(shared) or agree < max(4, threshold * smaller):
            aliases.append(dict(record, reason='runner identities do not verify'))
            continue
        del out[(meeting, race)]
        if target in out:
            record['duplicate_of_plain_acceptance'] = True   # the plain-name acceptance already covers it
        else:
            out[target] = (source.get('venue') or name, decl)
            if decl.get('race_id'):
                acceptance_ids = dict(acceptance_ids, **{decl['race_id']: target})
        aliases.append(dict(record, verified=True))
    return out, acceptance_ids, aliases


def identity_name(name):
    """Horse identity for cross-checking two feeds: case, spacing, punctuation and a trailing
    country suffix like (NZ) are formatting, not identity. Different horses still disagree."""
    import re
    text = re.sub(r'\s*\((?:[A-Z]{2,3})\)\s*$', '', str(name or '').strip(), flags=re.I)
    return ''.join(ch for ch in text.casefold() if ch.isalnum())


def reconcile_field(card, declaration, *, captured_at=None):
    if declaration.get('runner_set_status') == 'gap_detected':
        raise ProviderError('Dated acceptance reports a runner gap')
    declared = {}
    for row in declaration.get('runners', []):
        number = str(row['number'])
        if number in declared:
            raise ProviderError('Duplicate saddlecloth in dated acceptance')
        declared[number] = row
    observed = {str(row['number']): row for row in card['runners']}
    for number, row in observed.items():
        prior = declared.get(number)
        if prior is None and not row['is_scratched']:
            raise ProviderError('Active TAB runner absent from dated acceptance')
        if prior and identity_name(prior.get('runner_name')) != identity_name(row['name']):
            error = ProviderError('Price board and acceptance runner identities disagree')
            # Evidence for diagnosis (#457): which saddlecloth and the two names, nothing else.
            error.detail = dict(number=number, board=str(row['name'])[:60], acceptance=str(prior.get('runner_name'))[:60])
            raise error
        if prior and prior.get('scratched') is True and not row['is_scratched']:
            raise ProviderError('Live TAB quote conflicts with an acceptance scratching')
    for number, row in declared.items():
        offered = observed.get(number)
        if (row.get('emergency') is False and row.get('scratched') is False
                and not offered):
            raise ProviderError('Declared runner absent from TAB field')
    # Reuse the frozen class parser and enrich only a matched, pre-capture
    # declaration corroborated by the board class. A handicap rating is not BM.
    if captured_at is not None and declaration.get('acceptance_as_of'):
        from math import isfinite
        from krok_adapter import numeric_class
        from operations.market_integrity import timestamp

        try:
            known_by_capture = timestamp(declaration['acceptance_as_of']) <= captured_at
        except (ValueError, TypeError, AttributeError):
            known_by_capture = False
        if known_by_capture:
            benchmark = numeric_class(declaration.get('race_class'))
            if isfinite(benchmark) and benchmark == numeric_class(card.get('race_class')):
                card['benchmark_class'] = benchmark

    if not card.get('race_class') and declaration.get('race_class'):
        card['race_class'] = declaration['race_class']


def board_quote_clocks(source, card, now, cutoff, clock_counts, allow_expired=False):
    from operations.market_integrity import timestamp

    clocks = [timestamp(row['odds'][0]['captured_at'])
              for row in card['runners'] if not row['is_scratched']
              and row['odds'][0].get('captured_at')]
    if len(clocks) != sum(not row['is_scratched'] for row in card['runners']):
        raise ProviderError('TAB poll observation unavailable')
    tab = [quote for row in source['runners'] for quote in row.get('bookmakers', [])
           if quote.get('key') == 'tab']
    tiers = {quote.get('refresh_tier') for quote in tab}
    tier = next(iter(tiers)) if len(tiers) == 1 else None
    tier = tier if tier in ('card', 'live') else 'mixed-or-unreported'
    cache = 'cached' if source.get('cached') is True else 'cache-unreported-or-fresh'
    if max(clocks) > now:
        state = 'future'
    elif min(clocks) <= cutoff:
        state = 'expired'
    else:
        state = 'fresh'
    clock_counts[f'{tier}/{cache}/{state}'] += 1
    if state != 'fresh' and not (allow_expired and state == 'expired'):
        raise ProviderError(f'TAB poll observation {state}')
    if state == 'expired':
        card['early_indicative'] = True   # 9 Dec two-stage: scored for the EARLY board only, never as current
    return clocks



def same_day(start, day):
    from operations.market_integrity import timestamp
    from zoneinfo import ZoneInfo
    try:
        return timestamp(start).astimezone(ZoneInfo('Australia/Brisbane')).date().isoformat() == day
    except (ValueError, TypeError, AttributeError):
        return False


def exact_live_market(payload, declaration, venue, day, race_number, now, event=None):
    """Convert only a documented live WIN market, never stored closes/dividends.

    Quote_detail.seen_at is the book poll, not a price-change timestamp. Require
    an exact dated field and a complete single book with recent polls. Any
    unknown response contract fails closed (no fallback capture).
    """
    from operations.market_integrity import timestamp, MAX_AGE_SECONDS
    from operations.meeting_names import normal
    head = payload.get('race') or {}
    if (normal(head.get('venue')) != normal(venue) or str(head.get('race_number')) != str(race_number)
            or head.get('country') != 'AU' or head.get('category') != 'horse'
            or not same_day(head.get('start_time'), day)):
        raise ProviderError('Exact live market identity unverified')
    if payload.get('exotics') is not None or live_state(event, head, now, head['start_time'])['state'] == 'CLOSED':
        raise ProviderError('Race explicitly closed or in play')
    if event and same_day(event.get('start_time'), day):
        head = dict(head, start_time=min(head['start_time'], event['start_time'], key=timestamp))
    if declaration.get('acceptance_as_of') and timestamp(declaration['acceptance_as_of']) > now:
        raise ProviderError('Exact live market field unverified')
    expected_id = declaration.get('race_id')
    ids = {head.get('race_id'), *(payload.get('twin_race_ids') or [])}
    if expected_id and expected_id not in ids:
        raise ProviderError('Exact live market identity unverified')
    wins = [m for m in payload.get('markets', []) if m.get('market') == 'win']
    if len(wins) != 1:
        raise ProviderError('Exact market not verified live')
    if (head.get('source') != 'live' or head.get('status') != 'upcoming'
            or payload.get('source') not in (None, 'live') or wins[0].get('source') not in (None, 'live')):
        raise ProviderError('Exact market not verified live')
    declared = {str(r['number']): r for r in declaration.get('runners', [])}
    if not declared or len(declared) != len(declaration.get('runners', [])) or declaration.get('runner_set_status') == 'gap_detected':
        raise ProviderError('Exact live market field unverified')
    scratched = {str(r['number']): r for r in payload.get('scratchings', [])}
    if any(n not in declared or identity_name(r.get('name')) != identity_name(declared[n].get('runner_name')) for n,r in scratched.items()):
        raise ProviderError('Exact live market field unverified')
    if any(r.get('scratched') is True and n not in scratched for n,r in declared.items()):
        raise ProviderError('Exact live market field unverified')
    active = {n for n,r in declared.items() if n not in scratched and r.get('emergency') is False and r.get('scratched') is False}
    if len(active) < 2:
        raise ProviderError('Exact live market field unverified')
    for book in BOOK_ORDER:
        books = [b for b in wins[0].get('bookmakers', []) if b.get('key') == book]
        # The provider marks suspect prices but leaves them in bookmaker rows.
        # Do not infer a complete fresh book from a known suspect quote.
        if (len(books) != 1 or books[0].get('source') not in (None, 'live')
                or any(q.get('bookmaker') == book for q in wins[0].get('suspect', []))):
            continue
        rows = books[0].get('runners') or []
        if {str(r.get('number')) for r in rows} != active or len(rows) != len(active):
            continue
        details = [d for d in payload.get('quote_detail', []) if d.get('bookmaker') == book]
        by_number = {str(d.get('number')): d for d in details}
        if len(by_number) != len(details):
            continue
        runners = []
        for row in rows:
            n = str(row['number']); decl = declared[n]; detail = by_number.get(n, {})
            name = decl.get('runner_name'); price = row.get('price')
            if not name or identity_name(row.get('name')) != identity_name(name) or identity_name(detail.get('name')) != identity_name(name):
                break
            try:
                seen = timestamp(detail['seen_at'])
                if not 0 <= (now-seen).total_seconds() < MAX_AGE_SECONDS:
                    break
                if timestamp(head['start_time']) <= now and (seen <= timestamp(head['start_time']) or (now-seen).total_seconds() > POST_START_QUOTE_SECONDS):
                    break
            except (KeyError, ValueError, TypeError, AttributeError):
                break
            if type(price) not in (float,int) or not 1 < price < float('inf'):
                break
            runners.append(dict(number=row['number'], name=name, barrier=decl.get('barrier'), weight=decl.get('weight'),
                                jockey=decl.get('jockey'), trainer=decl.get('trainer'), bookmakers=[dict(key=book, win_price=price, last_update=detail['seen_at'], age_basis='poll')]))
        if len(runners) == len(active):
            return dict(head, runners=runners, scratchings=list(scratched.values()), market_status='OPEN',
                        market_state_source='PuntersEdge exact live WIN market')
    raise ProviderError('Exact live market complete fresh named book unavailable')


def fetch_board(day, key, *, country=None, scope=None, clock=None, meter=None, command='MONTY_LIVE', observer=None, client=None, venue=None, early=False):
    """One bounded live AU board plus independent discovery inventory.

    Missing/bad races are accounted for individually; no automatic provider or
    best-book fallback. A rolling board never proves national TAB completeness.
    """
    global LAST_BOARD
    LAST_BOARD = None
    from collections import Counter
    from datetime import timedelta
    from operations.market_integrity import MAX_AGE_SECONDS, timestamp
    from zoneinfo import ZoneInfo
    if country not in (None, 'AU'):raise ProviderError('PuntersEdge route supports Australian racing only')
    if command.strip().upper()=='C':raise ProviderError('C cannot acquire data')
    clock=clock or (lambda:datetime.now(timezone.utc))
    client=client or Client(key,budget=10,observer=observer)
    if meter is not None and client.usage is not meter:
        meter.extend(client.usage);client.usage=meter
    requested_venue = scope['meeting'] if scope else venue
    if requested_venue and outside_thoroughbred(day, requested_venue):
        raise ProviderError('Non-thoroughbred meeting excluded from recovery')
    before=len(client.usage)
    account=client.get('/v1/usage',command=command)
    account_usage=safe_usage(account) if isinstance(account,dict) else {}
    remaining=account.get('credits_remaining')
    if type(remaining) is not int or remaining < 500 + client.budget:
        raise ProviderError('PuntersEdge allowance unverified or operational reserve insufficient')
    inventory=[];inventory_error=None;live_events={}
    try:
        # include_jumped keeps races past their ADVERTISED start (often delayed at the barriers) so their
        # live market state can be read; they are not added to the upcoming inventory.
        events=client.get('/v1/racing/events',dict(hours_ahead=24,categories='horse',country='AU',include_unresolved='true',
                                                   include_jumped='true'),command=command)
        if not isinstance(events,list):raise ProviderError('Unexpected discovery contract')
        for event in events:
            if isinstance(event, dict) and outside_thoroughbred(day, event.get('venue')):
                continue
            if isinstance(event,dict) and event.get('race_id'):
                live_events[event['race_id']]=event
            try:
                if (event.get('country')=='AU' and event.get('category')=='horse' and not event.get('awaiting_result')
                    and timestamp(event['start_time']).astimezone(ZoneInfo('Australia/Brisbane')).date().isoformat()==day):
                    inventory.append(dict(race_id=event.get('race_id'),meeting=event.get('venue'),race=event.get('race_number'),
                                          scheduled_start=event['start_time']))
            except (ValueError,TypeError,KeyError,AttributeError):inventory_error='Incomplete discovery identities'
    except ProviderError:inventory_error='Independent provider discovery unavailable'
    from operations.meeting_names import matching
    candidates = inventory + [dict(race_id=e.get('race_id'), meeting=e.get('venue'), race=e.get('race_number'),
                                   scheduled_start=e.get('start_time')) for e in live_events.values()
                              if e.get('awaiting_result') and e.get('country') == 'AU' and e.get('category') == 'horse'
                              and same_day(e.get('start_time'), day)]
    names = matching(scope['meeting'], {str(e.get('meeting') or '') for e in candidates}) if scope else []
    scoped_events = [event for event in candidates if scope
                     and str(event.get('meeting') or '') in names
                     and str(event.get('race')) == str(scope['race'])]
    scoped_event = scoped_events[0] if len(scoped_events) == 1 else None
    # The same race listed twice at ONE meeting (provider shadow listings, #582) still identifies the venue:
    # buy the venue-scoped board, not the national one. No early closure decision is taken on an ambiguous pair.
    scoped_venues = {str(e.get('meeting')) for e in scoped_events}
    scoped_venue = scoped_event['meeting'] if scoped_event else (scoped_venues.pop() if len(scoped_venues) == 1 else None)
    if venue and not scope:
        # 8 Dec P0: venue recovery. The national rolling board returned stale TAB clocks for races inside
        # the live window while a venue-filtered board returned fresh ones. Whole-venue, whole-day mode.
        venue_names = matching(venue, {str(e.get('meeting') or '') for e in candidates})
        if len(venue_names) != 1:
            raise ProviderError('Recovery venue not uniquely identified on the provider card')
        scoped_venue = venue_names[0]
    if scoped_event is not None:
        now = clock()
        state = live_state(live_events.get(scoped_event['race_id']), None, now, scoped_event['scheduled_start'])
        # A null market status is not proof of open. Exact live-market retrieval handles delayed starts.
        if state['state'] == 'CLOSED':
            # A confirmed closure stops the request before any priced board is bought.
            from operations.data_acquisition import usage_summary
            return dict(success=True, data=[], meta=dict(
                provider='PuntersEdge', has_more=False, board_races=0, eligible_races=0,
                discovered_races=inventory, discovery_error=inventory_error,
                omissions=[dict(scoped_event, reason=state['reason'], live_status=state)],
                usage_summary=usage_summary(client.usage[before:]))), now

    acceptance_error = None
    try:
        declarations, acceptance_ids = dated_acceptances(client, day, command)
    except (ProviderError, ValueError, TypeError, KeyError, AttributeError):
        declarations, acceptance_ids = {}, {}
        acceptance_error = 'Dated acceptance inventory unavailable'
    query = dict(num_races=200, categories='horse', country='AU', include_unresolved='true')
    if scoped_venue is not None:
        query.update(venue=scoped_venue, num_races=20)
    # A delayed race may have left the rolling window. Use the exact race route
    # INSTEAD of the venue board (same 2-credit price request), not a retry.
    scoped_declarations = [(name, decl) for name, decl in declarations.values()
                           if scope and str(decl.get('race_number')) == str(scope['race'])
                           and name in matching(scope['meeting'], {n for n, _ in declarations.values()})] if scope else []
    exact = len(scoped_declarations) == 1 and (not scoped_events or
            (scoped_event and timestamp(scoped_event['scheduled_start']) <= clock()))
    if exact:
        name, decl = scoped_declarations[0]
        try:
            raw = client.get('/v1/racing/markets', dict(venue=name, meeting_date=day, race_number=scope['race'],
                             country='AU', category='horse', markets='win'), command=command, retry=False)
            board = [exact_live_market(raw, decl, name, day, scope['race'], clock(),
                                       live_events.get(scoped_event['race_id']) if scoped_event else None)]
        except ProviderError as exc:
            if str(exc) in PLAN_REFUSED:
                # 29 Dec: the race markets view is Plus-only. On Hobby fall back to the venue board (as before #863).
                exact = False
            else:
                exact = exc
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            exact = exc
        if isinstance(exact, Exception):
            exc = exact
            from operations.data_acquisition import usage_summary
            reason = str(exc) if isinstance(exc, ProviderError) else 'Exact live market contract unverified'
            if reason not in {'Race explicitly closed or in play','Exact live market identity unverified','Exact live market field unverified','Exact market not verified live','Exact live market complete fresh named book unavailable'}:
                reason = 'Exact live market contract unverified'
            return dict(success=True,data=[],meta=dict(provider='PuntersEdge',has_more=False,board_races=0,
                discovered_races=inventory, omissions=[dict(meeting=name,race=scope['race'],reason=reason)],
                usage_summary=usage_summary(client.usage[before:]))), clock()
    if not exact:
        board=client.get('/v1/racing/next-to-go',query,command=command)
    LAST_BOARD = dict(read_at=clock().isoformat(), board=board if isinstance(board, list) and not exact else [])   # private quote archive
    if not isinstance(board,list):raise ProviderError('Unexpected PuntersEdge board')
    board_count = len(board)

    def rejected(row):
        return outside_thoroughbred(day, row.get('venue'))

    excluded = []
    for row in board:
        if not isinstance(row, dict) or not rejected(row):
            continue
        try:
            current_day = timestamp(row['start_time']).astimezone(ZoneInfo('Australia/Brisbane')).date().isoformat()
        except (KeyError, TypeError, ValueError):
            continue
        if current_day == day:
            excluded.append(dict(meeting=row.get('venue'), race=row.get('race_number'), race_id=row.get('race_id')))
    board = [row for row in board if not isinstance(row, dict)
             or not rejected(row)]
    declarations, acceptance_ids, aliases = resolve_sponsored_meetings(declarations, acceptance_ids, board)
    board, merged_duplicates = merge_provider_duplicates(board)
    # Do not call a capped board complete; continue safe observed races explicitly.
    capped=board_count>=query['num_races']
    now=clock();cutoff=now-timedelta(seconds=MAX_AGE_SECONDS)
    meetings, priced, duplicates, omissions = {}, {}, set(), []
    seen_ids, seen_keys = set(), set()
    # a merged-away duplicate listing is accounted for, not an "absent" discovered race
    seen_ids.update(m['dropped_race_id'] for m in merged_duplicates if m.get('dropped_race_id'))
    clock_counts = Counter()
    for source in board:
        if not isinstance(source, dict):
            omissions.append(dict(reason='Malformed board race'))
            continue
        identity = dict(race_id=source.get('race_id'), meeting=source.get('venue'),
                        race=source.get('race_number'))
        try:
            if source.get('country') != 'AU' or source.get('category') != 'horse':
                raise ProviderError('Outside the current AU thoroughbred card')
            if timestamp(source['start_time']).astimezone(ZoneInfo('Australia/Brisbane')).date().isoformat() != day:
                # 10 Dec: late in the day the rolling board lists the NEXT day's first races. They are not part of
                # today's card and must not inflate today's coverage register.
                raise ProviderError(NEXT_DAY_REASON)
            key = acceptance_ids.get(identity['race_id']) or race_key(source, source['race_number'])
            if identity['race_id']:
                seen_ids.add(identity['race_id'])
            repeated = key in seen_keys
            seen_keys.add(key)
            if repeated:
                priced.pop(key, None)
                duplicates.add(key)
                raise ProviderError('Duplicate race identity on price board')
            converted = None
            # Prefer TAB; fall back only to another named book covering the full field.
            for book in BOOK_ORDER:
                try:
                    converted = canonical_race(source, day=day, book=book)['data'][0]
                    break
                except ProviderError as exc:
                    if 'Complete single-book field' not in str(exc):
                        raise
            if converted is None:
                raise ProviderError('Complete single-book field required (no named book priced every runner)')
            card = converted['races'][0]
            if key in declarations:
                reconcile_field(card, declarations[key][1], captured_at=now)
            clocks = board_quote_clocks(source, card, now, cutoff, clock_counts, allow_expired=early and timestamp(card['jump_time']) > now)
            state = live_state(live_events.get(identity['race_id']), source, now, card['jump_time'])
            past_start = timestamp(card['jump_time']) <= now
            if past_start and state['state'] == 'OPEN' and (min(clocks) <= timestamp(card['jump_time'])
                    or (now-min(clocks)).total_seconds() > POST_START_QUOTE_SECONDS):
                state = dict(state, state='UNVERIFIED', reason='Live race status unverified after advertised start')
            if state['state'] == 'CLOSED' or (past_start and state['state'] != 'OPEN'):
                raise ProviderError(state['reason'])
            card['live_status'] = state
            card['market_open_verified'] = state['state'] == 'OPEN'
            card['assessed_after_advertised_start'] = past_start
            card['price_observed_at'] = min(clocks).isoformat()
            priced[key] = converted, card
        except (ProviderError, AttributeError, KeyError, TypeError, ValueError) as exc:
            if identity['race_id'] and source.get('country') == 'AU':
                seen_ids.add(identity['race_id'])
            omissions.append(dict(identity, reason=str(exc) if isinstance(exc, ProviderError)
                                  else 'Incomplete race or observation contract',
                                  **(dict(identity_detail=exc.detail) if getattr(exc, 'detail', None) else {})))
    for key, (converted, card) in priced.items():
        venue = converted['venue']
        meetings.setdefault(venue, dict(converted, races=[]))['races'].append(card)

    omitted_ids = set()
    for key, (meeting, race) in declarations.items():
        if scoped_venue is not None and not matching(scoped_venue, [meeting]):
            continue
        race_id = race.get('race_id')
        if key not in seen_keys and race_id not in seen_ids:
            omissions.append(dict(race_id=race_id, meeting=meeting, race=race['race_number'],
                                  reason='Dated acceptance absent from priced rolling board'))
            if race_id:
                omitted_ids.add(race_id)
    absent = [dict(race, reason='Discovered event absent from priced rolling board')
              for race in candidates if race['race_id'] and race['race_id'] not in seen_ids | omitted_ids
              and (scoped_venue is None or race['meeting'] == scoped_venue)]
    payload=dict(success=True,data=list(meetings.values()),meta=dict(has_more=False,provider='PuntersEdge',
        board_scope='AU rolling board; discovery horizon24h; independent TAB national completeness unverified',
        board_races=board_count,eligible_races=len(priced),board_at_limit=capped,discovered_races=inventory,
        dated_meeting_count=len({key[0] for key in declarations}), dated_race_count=len(declarations),
        dated_priced_count=len(priced.keys() & declarations.keys()), dated_acceptances_error=acceptance_error,
        sponsored_meeting_aliases=aliases, account_usage=account_usage, provider_duplicates_merged=merged_duplicates,
        tab_clock_counts=dict(clock_counts), duplicate_board_races=len(duplicates),
        non_thoroughbred_exclusions=excluded, discovery_error=inventory_error,omissions=omissions+absent,complete_national_coverage_verified=False,
        usage_summary=__import__('operations.data_acquisition',fromlist=['usage_summary']).usage_summary(client.usage[before:])))
    # Empty priced cards retain diagnostics; normalisation reports DATA BLOCKED.
    return payload,now
