"""Aggregate archived publications and settlements. No pricing or provider calls."""
import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from operations import best_place, results_ticket, scorecard
from operations.meeting_names import normal

FIRST = date(2026, 12, 13)
BLACK_BOOK_LIVE = date(2026, 12, 28)
PAIR_START = date(2026, 12, 22)
TZ = ZoneInfo('Australia/Brisbane')
SECTIONS = ('Sweet Spot', 'Roughies', 'Best Exotics', 'Black Book', 'BEST PLACE',
            'Pair quinellas', "Owner's private system")
SINGLE_SOURCES = dict(sweet_spot=SECTIONS[0], daily_roughie_win=SECTIONS[1],
                      owner_system_slip=SECTIONS[6])
MONEY = r'\$([0-9]+(?:\.[0-9]+)?)'
PLACE_HITS = ('WON', '1st', '2nd', '3rd', 'PLACED')
PAIR = re.compile(r'^\s*\+\s+(\d+)\.')
LEG = re.compile(r'^\s+(\d+)\.')


def read(path):
    return json.loads(path.read_bytes()) if path.is_file() else {}


def clock(value):
    try:
        stamp = datetime.fromisoformat(value)
        return stamp if stamp.tzinfo else None
    except (ValueError, TypeError):
        return None


def valid_price(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 1


@dataclass(frozen=True)
class Bet:
    day: date
    section: str
    meeting: str
    race: int
    numbers: tuple
    status: str
    stake: float = 0.0
    back: float = 0.0
    start: str | None = None
    kind: str = ''

    @property
    def key(self):
        return self.section, scorecard.race_key(self.meeting, self.race), tuple(sorted(self.numbers)), self.kind


def ticket_money(detail):
    # Win ticket metadata can show the tote but accounting uses the tipped amount.
    if ' tote (tipped ' in detail:
        matched = re.search(r'\(tipped ' + MONEY + r'\)', detail)
    else:
        matched = re.match(r'paid ' + MONEY, detail)
    return float(matched[1]) if matched else None


def status_paid(status, detail, section, stake):
    if status in ('SCR', 'ABANDONED', 'VOID'):
        return 'void', 0.0, 0.0
    if status == 'NO RESULT YET' or 'div due' in detail:
        return 'pending', 0.0, 0.0
    win = status in PLACE_HITS if section == 'BEST PLACE' else status == 'WON'
    paid = ticket_money(detail) if win else 0.0
    if (paid is None or stake is None or (win and not paid)):
        return 'pending', 0.0, 0.0
    if win or status in PLACE_HITS or status.startswith(('LOST', 'unplaced')) or re.fullmatch(r'\d+(st|nd|rd|th)', status):
        return ('win' if win else 'loss'), stake, paid
    return 'pending', 0.0, 0.0


def tickets(text, day, *, pair_dividends=False):
    """Read the archived text ticket format, respecting each section's payout basis."""
    section = None
    rows = []
    current = None
    for line in text.splitlines() + ['']:
        head = line.strip()
        match = re.match(r'^(.+?)\s+R(\d+)\b[^—]* — (.+)$', line)
        if current is not None and not line.startswith(' '):
            category, meeting, race, selection, status, detail, legs, pair, dividend = current
            singles = re.match(r'^(?:#)?(\d+)\b', selection)
            kind = ''
            stake = 1.0
            if category == 'Best Exotics':
                kind_match = re.match(r'^(Quinella|Trifecta|First Four)\b', selection, re.I)
                kind = kind_match[1].upper() if kind_match else ''
                combos = re.search(r'\((\d+) × \$1\)', selection)
                stake = float(combos[1]) if combos else 1.0 if '($1)' in selection or kind == 'QUINELLA' else None
                numbers = tuple(legs)
            else:
                numbers = (int(singles[1]),) if singles else ()
            if numbers:
                result = status_paid(status, detail, category, stake)
                rows.append(Bet(day, category, meeting, race, numbers, *result, kind=kind))
                if pair and pair_dividends and day >= PAIR_START:
                    # Historical text proves a paid hit, but an absent annotation is
                    # not evidence that a pair completed or lost.
                    if dividend:
                        values = ('win', 1., dividend)
                    elif result[0] == 'void':
                        values = ('void', 0., 0.)
                    else:
                        values = ('pending', 0., 0.)
                    rows.append(Bet(day, 'Pair quinellas', meeting, race, (numbers[0], pair), *values))
            current = None
        if match and section:
            selection, sep, fields = match[3].partition(' · ')
            if not sep or (section == 'Roughies' and ' (AT)' in selection):
                continue
            status, _, detail = fields.partition(' · ')
            current = [section, match[1], int(match[2]), selection, status, detail, [], None, None]
        elif current is not None:
            if current[0] == 'Best Exotics' and (leg := LEG.match(line)):
                current[6].append(int(leg[1]))
            if pair := PAIR.match(line):
                current[7] = int(pair[1])
            if dividend := re.match(r'^\s*QUINELLA! ' + MONEY, line):
                current[8] = float(dividend[1])
        elif head == 'SWEET SPOT' or head.startswith('SWEET SPOT ·'):
            section = 'Sweet Spot'
        elif head == 'BEST ROUGHIES' or head.startswith('BEST ROUGHIES ·'):
            section = 'Roughies'
        elif head in ('BEST EXOTICS', 'BLACK BOOK', 'BEST PLACE', 'AT'):
            section = {'BEST EXOTICS': 'Best Exotics', 'BLACK BOOK': 'Black Book', 'BEST PLACE': 'BEST PLACE',
                       'AT': "Owner's private system"}[head]
    return rows


def single(day, section, row, results):
    race = results.get(scorecard.race_key(row['meeting'], row['race']))
    n, = row['numbers']
    outcome = row.get('outcome')
    if race is not None:
        outcome, _, _ = scorecard.settle_bet(race, 'WIN', [n])
        if (outcome == 'UNSETTLED' and race.get('status') == 'final'
                and scorecard.placings(race).get(n) == 1 and valid_price(row.get('odds'))):
            outcome = 'WIN'
    if outcome == 'VOID':
        values = 'void', 0., 0.
    elif race is not None and outcome in ('WIN', 'LOSE'):
        status, paid = results_ticket.settle(dict(row, outcome=outcome), race)
        values = status_paid(status, f'paid {paid}', section, 1.)
    elif outcome == 'LOSE':
        values = 'loss', 1., 0.
    else:
        values = 'pending', 0., 0.
    return Bet(day, section, row['meeting'], int(row['race']), (n,), *values, start=row.get('scheduled_start'))


def official(root, day):
    doc = read(root / 'results-history' / f'{day}.json')
    return scorecard.index_results(doc['results']) if doc.get('date') == str(day) else scorecard.index_results([])


def day_bets(root, day, results):
    slip = read(root / 'slips' / f'{day}.json')
    card = read(root / 'scorecards' / f'{day}.json')
    history = {}
    starts = {}

    def keep(bet):
        old = history.get(bet.key)
        if old is None or (old.status == 'pending' and bet.status != 'pending'):
            history[bet.key] = bet

    for row in card.get('rows', ()):
        section = SINGLE_SOURCES.get(row.get('source'))
        if section and row.get('bet') == 'WIN' and len(row.get('numbers', ())) == 1:
            keep(single(day, section, row, results))

    # Canonical publication ledgers cover selections which have not made a results ticket yet.
    for folder, section in (('sweet-spot', SECTIONS[0]), ('daily-roughies', SECTIONS[1]), ('owner-system', SECTIONS[6])):
        path = root / folder / f'{day}.json'
        published = read(path).get('picks', ())
        if not path.is_file() and section != SECTIONS[6]:
            name = 'sweet' if section == 'Sweet Spot' else 'roughies'
            published = [pick for run in slip.get('runs', ()) for pick in run.get(name, ())]
        for pick in published:
            n = pick.get('primary_number') if section == 'Sweet Spot' else pick.get('number')
            if n is not None and (section != 'Sweet Spot' or pick.get('assessment_type', 'WIN') == 'WIN'):
                keep(single(day, section, dict(pick, numbers=[int(n)]), results))

    exotics, book = results_ticket.slip_extras(slip)
    for pick in book:
        keep(single(day, 'Black Book', dict(pick, numbers=[int(pick['number'])]), results))
    for pick in exotics:
        field = results.get(scorecard.race_key(pick['meeting'], pick['race']))
        status, paid, stake, back = results_ticket.settle_exotic(pick, field)
        values = status_paid(status, f'paid {paid}', 'Best Exotics', stake)
        if values[0] == 'win':
            values = 'win', stake, back
        keep(Bet(day, 'Best Exotics', pick['meeting'], int(pick['race']),
                 tuple(int(row['number']) for row in pick['legs']), *values,
                 start=pick.get('scheduled_start'), kind=pick['kind']))
    for pick in best_place.first_of_day(slip.get('runs') or []):
        field = results.get(scorecard.race_key(pick['meeting'], pick['race']))
        status, paid, stake, back = best_place.settle(pick, field)
        values = status_paid(status, f'paid {paid}', 'BEST PLACE', stake)
        if values[0] == 'win':
            values = 'win', stake, back
        keep(Bet(day, 'BEST PLACE', pick['meeting'], int(pick['race']), (int(pick['number']),),
                 *values, start=pick.get('scheduled_start')))

    # Match pair-with bets to a published roughie, once per unique pair.
    if day >= PAIR_START:
        pair_keys = results_ticket.pairs(slip)
        for row in list(history.values()):
            if row.section != 'Roughies':
                continue
            key = scorecard.race_key(row.meeting, row.race)
            pair = pair_keys.get((key, row.numbers[0]))
            if pair:
                nums = (row.numbers[0], int(pair['number']))
                field = results.get(key)
                status, paid, stake, back = results_ticket.settle_exotic(
                    dict(kind='QUINELLA', legs=[dict(number=n) for n in nums]), field)
                values = status_paid(status, f'paid {paid}', 'Pair quinellas', stake)
                if values[0] == 'win':
                    values = 'win', stake, back
                keep(Bet(day, 'Pair quinellas', row.meeting, row.race, nums, *values, start=row.start))

    has_ticket = False
    for suffix in ('', '-place', '-at'):
        path = root / 'results' / f'{day}{suffix}.txt'
        if not path.is_file():
            continue
        has_ticket = True
        for bet in tickets(path.read_text(encoding='utf-8'), day, pair_dividends=suffix == ''):
            if bet.section in ('Best Exotics', 'Pair quinellas') and bet.key in history and history[bet.key].status != 'pending':
                continue  # Structured settlement contains the post-scratch combination stake.
            if bet.status != 'pending' or bet.key not in history:
                history[bet.key] = bet
    for row in card.get('rows', ()):
        if row.get('scheduled_start'):
            starts.setdefault(scorecard.race_key(row['meeting'], row['race']), row['scheduled_start'])
    timed = []
    for bet in history.values():
        key = scorecard.race_key(bet.meeting, bet.race)
        field = results.get(key) or {}
        start = clock(field.get('start_time')) or clock(bet.start) or clock(starts.get(key))
        timed.append(Bet(**dict(vars(bet), start=start.isoformat() if start else None)))
    return timed, has_ticket


def probability_pick(rows, vector):
    if set(vector) != set(rows) or not all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in vector.values()):
        return None
    if not math.isclose(sum(vector.values()), 1, abs_tol=1e-6):
        return None
    return min(rows, key=lambda n: (-vector[n], int(n)))


def v7_day(root, day, results, change_key='v7_form_ledger'):
    seen, pending = {}, 0
    for path in sorted((root / 'runs' / str(day)).glob('*/receipt.json')):
        receipt, forecast_path = read(path), path.with_name('forecast.json')
        publication = clock(receipt.get('publication_at'))
        if (not publication or receipt.get('date') != str(day) or receipt.get('run_id') != path.parent.name
                or not forecast_path.is_file() or not receipt.get('personal_owner_only')):
            continue
        raw = forecast_path.read_bytes()
        if sha256(raw).hexdigest() != receipt.get('forecast_sha256'):
            continue
        forecast = json.loads(raw)
        if forecast.get('date') != str(day) or forecast.get('run_id') != path.parent.name:
            continue
        for race in forecast.get('races', ()):
            model = race.get('models', {}).get('V7') or {}
            change = model.get(change_key) or {}
            start, capture = clock(race.get('scheduled_start')), clock(race.get('captured_at'))
            if (change.get('status') != 'APPLIED' or model.get('status') != 'SCORED' or race.get('country') != 'AU'
                    or not start or not capture or not capture <= publication < start):
                continue
            raw_rows = model.get('ranked_runners') or []
            rows = {str(r['number']): r for r in raw_rows if str(r.get('number', '')).isdigit()}
            if len(rows) != len(raw_rows) or not rows or len(rows) != (race.get('data_completeness') or {}).get('active_runners'):
                continue
            old = probability_pick(rows, change.get('without') or {})
            new = probability_pick(rows, change.get('with_factors') or {})
            if old is None or new is None:
                continue
            key = scorecard.race_key(race['meeting'], race['race'])
            if key not in seen or publication < seen[key][0]:
                eligible_quotes = {}
                for n in (old, new):
                    times = rows[n].get('quote_timestamps') or [race.get('price_observed_at')]
                    stamps = [clock(t) for t in times]
                    eligible_quotes[n] = all(t is not None and t <= capture for t in stamps)
                seen[key] = (publication, rows, old, new, eligible_quotes)
    output = []
    for key, (_, rows, old, new, quotes) in seen.items():
        if old == new:
            continue
        field = results.get(key)
        positions = scorecard.placings(field) if field and field.get('status') == 'final' else {}
        roster = {str(r.get('number')): r for r in (field or {}).get('runners') or ()}
        pair = []
        for n in (old, new):
            pick = rows[n]
            runner = roster.get(n) or {}
            position = positions.get(int(n))
            if (not runner or normal(runner.get('name')) != normal(pick.get('horse'))
                    or not runner.get('name') or not pick.get('horse')
                    or runner.get('status') not in ('ran', 'non_finisher', 'did_not_finish', 'dnf')
                    or not quotes[n] or not valid_price(pick.get('odds'))
                    or 1 not in positions.values() or sum(0 < pos <= 3 for pos in positions.values()) < 3):
                break
            heat = sum(pos == 1 for pos in positions.values())
            pair.append(dict(won=position == 1, top3=position is not None and position <= 3,
                             back=pick['odds'] / heat if position == 1 else 0.))
        if len(pair) == 2:
            output.append(pair)
        else:
            pending += 1
    return output, pending


def stats(bets):
    ordered = sorted(bets, key=lambda b: (b.day, clock(b.start) or datetime.max.replace(tzinfo=TZ),
                                           b.meeting.casefold(), b.race, b.numbers))
    count = Counter(b.status for b in ordered)
    stake = sum(b.stake for b in ordered)
    back = sum(b.back for b in ordered)
    run = longest = 0
    for b in ordered:
        if b.status == 'void':
            continue
        run = run + 1 if b.status == 'loss' else 0  # Pending breaks the observed run.
        longest = max(longest, run)
    settled = count['win'] + count['loss']
    return dict(bets=settled, won=count['win'], pending=count['pending'], void=count['void'],
                stake=stake, back=back, longest=longest,
                unordered=sum(clock(b.start) is None for b in ordered if b.status != 'void'),
                strike=count['win'] / settled if settled else None, roi=(back - stake) / stake if stake else None)


def pct(value):
    return '—' if value is None else f'{value:+.1%}' if value < 0 else f'{value:.1%}'


def section_table(bets):
    lines = ['| Section | Settled bets | Winners | Strike | $ bet | $ back | Gross ROI | Longest losing run | Pending | Refunds |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for section in SECTIONS:
        x = stats(b for b in bets if b.section == section)
        streak = str(x['longest']) + ('*' if x['unordered'] else '')
        lines.append(f"| {section} | {x['bets']} | {x['won']} | {pct(x['strike'])} | "
                     f"{x['stake']:.2f} | {x['back']:.2f} | {pct(x['roi'])} | {streak} | {x['pending']} | {x['void']} |")
    return lines


def comparison(matches, pending):
    n = len(matches)
    lines = [f'{n} settled paired disagreements, {pending} pending or incomplete.',
             '', '| V7 arm | Races | Wins | Win % | Top 3 % | Gross tipped-price ROI |',
             '|---|---:|---:|---:|---:|---:|']
    for i, label in enumerate(('Without factors', 'With factors')):
        arms = [pair[i] for pair in matches]
        won = sum(x['won'] for x in arms)
        placed = sum(x['top3'] for x in arms)
        roi = (sum(x['back'] for x in arms) - n) / n if n else None
        lines.append(f'| {label} | {n} | {won} | {pct(won / n if n else None)} | {pct(placed / n if n else None)} | {pct(roi)} |')
    return lines


def report(root, as_of):
    if not FIRST < as_of <= datetime.now(TZ).date():
        raise ValueError('as_of_outside_retained_period')
    weekly = max(FIRST, as_of - timedelta(days=7))
    bets, v7, astra, s3, no_tickets = [], [], [], [], []
    day = FIRST
    while day < as_of:
        results = official(root, day)
        daily, had_ticket = day_bets(root, day, results)
        paired, pending = v7_day(root, day, results)
        astra_paired, astra_pending = v7_day(root, day, results, 'v7_human_astra')
        s3_paired, s3_pending = v7_day(root, day, results, 'v7_stewards_s3')
        s3.append((day, s3_paired, s3_pending))
        bets.extend(daily)
        v7.append((day, paired, pending))
        astra.append((day, astra_paired, astra_pending))
        if not had_ticket:
            no_tickets.append(day)
        day += timedelta(days=1)
    week = [b for b in bets if b.day >= weekly]
    out = [f'# Monty weekly live performance · {as_of}', '',
           'Hypothetical level stakes and gross returns, without commission. Exact archived payouts only. '
           'Boxes count as one bet for strike rate and $1 per live combination for financial totals.', '',
           f'## Week {weekly} to {as_of - timedelta(days=1)}', '', *section_table(week), '',
           f'## Running totals from {FIRST}', '', *section_table(bets),
           '', 'Refunds and pending bets sit outside settled bets, money and strike rate. Pending bets break '
           'the observed losing run. An asterisk marks an archive with incomplete jump times. Its run is in '
           'date, known jump time, meeting and race order and can differ from exact race chronology.', '']
    historical = [b for b in bets if b.section == 'Black Book' and b.day < BLACK_BOOK_LIVE]
    policy = [b for b in bets if b.section == 'Black Book' and b.day >= BLACK_BOOK_LIVE]
    for label, rows in (('Before 28 Dec, hypothetical Black Book backfill', historical),
                        ('From 28 Dec, Black Book $1 win policy', policy)):
        x = stats(rows)
        out.append(f"- {label} · {x['won']} wins / {x['bets']} settled, ${x['stake']:.2f} bet, "
                   f"${x['back']:.2f} back, ROI {pct(x['roi'])}, {x['pending']} pending.")
    out += ['', f'Days without a retained results ticket ({len(no_tickets)}) · '
                + (', '.join(map(str, no_tickets)) or 'none')
                + '. Structured archive recovery is included where possible. Missing records do not establish zero bets.',
            '', '## V7 form factors · disagreement-only', '',
            'First verified pre-jump #920 forecast per race. Compare the top-ranked runner under each vector '
            'using the same forecast prices. Require matched runners and verified final placings for both arms. '
            'This comparison is separate from published-slip totals.', '']
    for title, start in (('Week', weekly), ('Since inception', FIRST)):
        entries = [entry for entry in v7 if entry[0] >= start]
        out += [f'### {title}', '', *comparison([pair for _, rows, _ in entries for pair in rows],
                                                sum(p for _, _, p in entries)), '']
    # Owner 30 Dec: score the Human Astra Candidate A change (#929) the same way, from its own with/without vectors.
    out += ['## V7 Human Astra · disagreement-only', '',
            'First verified pre-jump #929 forecast per race. Same rules as the form-factor comparison above.', '']
    for title, start in (('Week', weekly), ('Since inception', FIRST)):
        entries = [entry for entry in astra if entry[0] >= start]
        out += [f'### {title}', '', *comparison([pair for _, rows, _ in entries for pair in rows],
                                                sum(p for _, _, p in entries)), '']
    out += ['## V7 stewards S3 (EXPERIMENTAL, owner override) · disagreement-only', '',
            'Wide without cover at the last start (Study 7 NEEDS DATA). Same rules as above.', '']
    for title, start in (('Week', weekly), ('Since inception', FIRST)):
        entries = [entry for entry in s3 if entry[0] >= start]
        out += [f'### {title}', '', *comparison([pair for _, rows, _ in entries for pair in rows],
                                                sum(p for _, _, p in entries)), '']
    return ('\n'.join(out), week, sum(len(rows) for day, rows, _ in v7 if day >= weekly), len(no_tickets),
            sum(len(rows) for day, rows, _ in astra if day >= weekly))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--as-of', type=date.fromisoformat)
    parser.add_argument('--summary', type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Private report requires GitHub Actions')
    from operations.private_delivery import BRANCH, REPO, Sink
    as_of = args.as_of or datetime.now(TZ).date()
    body, week, pairs, days_missing, astra_pairs = report(args.archive, as_of)
    path = f'reports/live/{as_of}.md'
    sink = Sink()
    raw = body.encode()
    if sink.read(path) != raw:
        sink.commit({path: raw}, message='Private weekly live performance report [skip ci]')
    x = stats(week)
    # Issue #260 receives counts only plus a private link.
    summary = (f'Monty weekly live performance · {as_of}\n\n'
               f"{x['bets']} settled selections, {x['won']} hits, {x['pending']} pending. "
               f"Gross level-stakes ROI {pct(x['roi'])}. "
               f'{pairs} settled V7 form disagreements and {astra_pairs} Human Astra disagreements this week. '
               f'{days_missing} historical days lack an archived results ticket.\n\n'
               f'[Private section-by-section report](https://github.com/{REPO}/blob/{BRANCH}/{path})\n')
    args.summary.write_text(summary)


if __name__ == '__main__':
    main()
