"""Owner #748 Sweet Spot fallback and its published-best-bet evidence."""
from datetime import date, timedelta
import json
import re

from operations.daily_best_bets import MINIMUM, race_key, tied_groups
from operations.meeting_names import normal

ENABLED = '2026-12-15'
TICKET = re.compile(r'/Monty-Private-Archive/(?:blob|raw)/([0-9a-f]{40})/(runs/\d{4}-\d{2}-\d{2}/[\w-]+)/traditional-best-bets\.txt\b')


def protection_key(row):
    return row.get('country', 'AU'), normal(row['meeting']), str(row['race'])


def published_races(sink, day, *, api=None, find=None):
    """Return only races evidenced by an owner request's terminal best-bet ticket."""
    from operations import issue_delivery, transport

    api = api or transport.api
    find = find or issue_delivery.find
    since = (date.fromisoformat(day) - timedelta(days=1)).isoformat() + 'T14:00:00Z'
    races = set()
    for page in range(1, 11):
        issues = api(f'issues?creator=Spankman&state=all&since={since}&per_page=100&page={page}')
        for issue in issues:
            if issue.get('pull_request') or transport.command_title(issue.get('title', '')).upper() != 'BEST BETS':
                continue
            if (issue.get('user') or {}).get('login') != 'Spankman' or issue.get('created_at', '') < since:
                continue
            terminal = find(issue['number'], 'terminal')
            if not terminal:
                raise ValueError('Pending best-bet request')
            path = TICKET.search(terminal.get('body', ''))
            if not path:
                if '/traditional-best-bets.txt' in terminal.get('body', ''):
                    raise ValueError('Published best-bet ticket has no immutable reference')
                continue
            ref, stem = path.groups()
            if not stem.startswith(f'runs/{day}/'):
                continue
            if not sink.read(f'{stem}/traditional-best-bets.txt', ref=ref):
                raise ValueError('Published best-bet ticket unavailable')
            raw = sink.read(f'{stem}/day-board.json', ref=ref)
            if raw is None:
                raise ValueError('Published best-bet race list unavailable')
            races.update(protection_key(row) for row in json.loads(raw)['engines']['V6']['best_bets'])
        if len(issues) < 100:
            return races
    raise ValueError('Best-bet request history incomplete')


def protections(sink, day):
    """Fail closed on lower ranks if the publication evidence cannot be read."""
    from operations.issue_delivery import DELIVERY_ERRORS
    if day < ENABLED:
        return None
    try:
        bets = published_races(sink, day)
        raw = sink.read(f'slips/{day}.json')
        if raw:
            bets.update(protection_key(row) for run in json.loads(raw)['runs'] for row in run['roughies'])
        return bets
    except DELIVERY_ERRORS:
        return None


def relaxed_rows(forecast, leaders, now=None):
    """Keep at most the strongest eligible alternate per verified frozen field."""
    from monty_operations import timestamp

    result = []
    for race in forecast['races']:
        leader = leaders.get(race_key(race))
        if not leader or 4 <= leader['odds'] <= 10:
            continue
        ranked = sorted(race['models']['V6']['ranked_runners'], key=lambda row: -row['probability'])
        choice = next((r for r in ranked[1:] if 4 <= r['odds'] <= 10), None)
        if choice:
            seen = [timestamp(q) for q in choice.get('quote_timestamps') or [] if q]
            if now is not None and (not seen or max(seen) > now):
                continue
            if seen:
                leader = dict(leader, price_observed_at=min(seen).isoformat())
            result.append(dict(leader, odds=choice['odds'], probability=choice['probability'],
                               primary_number=str(choice['number']), selections=[choice], qualification='RELAXED',
                               sweet_spot_tier='RELAXED'))
    return result


def fill(standard, alternatives, protected):
    chosen = [dict(row, sweet_spot_tier='STANDARD') for row in standard]
    if protected is None or len(chosen) >= MINIMUM:
        return chosen
    blocked = protected | {protection_key(row) for row in chosen}
    rank = lambda row: (-row['probability'], protection_key(row))
    eligible = sorted((r for r in alternatives if 4 <= r['odds'] <= 10), key=rank)
    unique = {}
    for row in eligible:
        key = protection_key(row)
        if key not in blocked:
            unique.setdefault(key, row)
    chosen += tied_groups(list(unique.values()), lambda r: r['probability'], minimum=MINIMUM-len(chosen))
    return [dict(row, daily_rank=i) for i, row in enumerate(sorted(chosen, key=rank), 1)]
