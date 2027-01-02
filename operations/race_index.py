"""Authoritative daily race index (owner directive 8 Dec 2026, Newcastle R5 retrieval defect).

One private file per Brisbane day, `index/<YYYY-MM-DD>.json` (machine) and `index/<YYYY-MM-DD>.md`
(human / ChatGPT), on the private archive results branch. Every whole-day, recovery and single-race run
adds its assessments; nothing is ever removed, so every assessment of a race is kept, newest first.

Retrieval (no provider calls): read `index/<day>.md`, or
    python -m operations.race_index lookup <private-checkout> <day> "<meeting>" <race>
The newest SCORED assessment is the answer. Prices older than 5 minutes are marked EXPIRED: the selections
stand as Monty's assessment, but the price must be rechecked before betting.
"""
import json
import sys
from datetime import datetime, timedelta, timezone

SCHEMA = 'monty.race_index.v1'
PRICE_LIFE = timedelta(minutes=5)          # existing freshness rule, unchanged
ARCHIVE = 'https://github.com/Spankman/Monty-Private-Archive/blob/monty-operational-private-results/'


def _ts(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def norm(meeting):
    from operations.meeting_names import normal
    return normal(meeting)


def key(meeting, race):
    return f'{norm(meeting)}|{int(race)}'


def _runner(row):
    return {k: row.get(k) for k in ('number', 'horse', 'odds', 'probability', 'market_probability') if k in row}


def entries(forecast, run_id, files=()):
    """One entry per race and model from a run's forecast.json."""
    day = forecast.get('date')
    base = f'{ARCHIVE}runs/{day}/{run_id}/'
    links = {name: base + name for name in ('combined-assessments.png', 'combined-assessments.txt',
                                            'day-board.png', 'day-board.txt') if not files or name in files}
    scope = 'single_race' if (forecast.get('request_scope') or {}).get('meeting') else 'whole_day'
    from operations import win_strategy
    from operations.race_picks import best_arrows, race_picks
    named_exotics = (forecast.get('request_scope') or {}).get('exotics_requested')
    out = []
    for race in forecast.get('races') or []:
        arrows = best_arrows(race.get('models'))
        for model, result in (race.get('models') or {}).items():
            if not isinstance(result, dict):
                continue
            extra = race_picks(result)          # owner 2 Jan 2027: a pick of every kind for the one-race screen
            if win_strategy.active(day) and not named_exotics:
                result = win_strategy.win_only(result)
            observed = race.get('price_observed_at') or forecast.get('captured_at')
            out.append(dict(
                meeting=race.get('meeting'), race=str(race.get('race')), scheduled_start=race.get('scheduled_start'),
                model=model, run_id=run_id, scope=scope, captured_at=forecast.get('captured_at'),
                price_observed_at=observed,
                prices_expire_at=(_ts(observed) + PRICE_LIFE).isoformat() if observed else None,
                status=result.get('status'), bet_type=result.get('progression_bet_type'),
                selections=[dict(_runner(r), **({'arrow': arrows[model]} if n == 0 and model in arrows else {}))
                            for n, r in enumerate(result.get('ordered_selections') or [])],
                roughies=[_runner(r) for r in result.get('roughies') or []],
                ranked=[_runner(r) for r in (result.get('ranked_runners') or [])[:4]],
                classification=result.get('provisional_classification') or result.get('official_classification'),
                **({'picks': extra} if extra else {}), links=links))
    return out


def merge(index, new, day):
    index = index or dict(schema=SCHEMA, date=day, races={})
    for entry in new:
        if not entry.get('meeting') or not str(entry.get('race', '')).isdigit():
            continue
        slot = index['races'].setdefault(key(entry['meeting'], entry['race']), dict(
            meeting=entry['meeting'], race=entry['race'], scheduled_start=entry.get('scheduled_start'), assessments=[]))
        slot['scheduled_start'] = slot.get('scheduled_start') or entry.get('scheduled_start')
        ident = (entry['run_id'], entry['model'])
        if any((a['run_id'], a['model']) == ident for a in slot['assessments']):
            continue                                    # idempotent re-index of the same run
        slot['assessments'].append(entry)
        slot['assessments'].sort(key=lambda a: a.get('captured_at') or '', reverse=True)
    index['updated_at'] = datetime.now(timezone.utc).isoformat()
    return index


def lookup(index, meeting, race, *, model='V6', now=None):
    """Newest SCORED assessment for meeting + race (sponsored names match); None if Monty has none."""
    from operations.meeting_names import same_meeting
    now = now or datetime.now(timezone.utc)
    for slot in (index or {}).get('races', {}).values():
        if str(slot['race']) != str(int(race)) or not same_meeting(meeting, slot['meeting']):
            continue
        for a in slot['assessments']:
            if a['model'] == model and a.get('status') == 'SCORED':
                expired = bool(a.get('prices_expire_at')) and now >= _ts(a['prices_expire_at'])
                return dict(a, prices='EXPIRED — recheck before betting' if expired else 'CURRENT',
                            jumped=bool(slot.get('scheduled_start')) and now >= _ts(slot['scheduled_start']),
                            earlier_assessments=sum(x['model'] == model for x in slot['assessments']) - 1)
    return None


def _fmt(rows):
    return ', '.join(f"#{r.get('number')} {r.get('horse')} ${r.get('odds')}" for r in rows) or '—'


def markdown(index, now=None):
    from zoneinfo import ZoneInfo
    tz = ZoneInfo('Australia/Brisbane')
    now = now or datetime.now(timezone.utc)
    lines = [f"# Monty race index · {index['date']}",
             'Newest V6 assessment per race (V7 research below each). Every assessment is kept in the JSON. '
             'Prices older than 5 minutes are EXPIRED: recheck before betting. Read-only; no provider calls.', '']
    slots = sorted(index['races'].values(), key=lambda s: (s.get('scheduled_start') or 'z', s['meeting']))
    for slot in slots:
        start = _ts(slot['scheduled_start']).astimezone(tz).strftime('%-I:%M %p') if slot.get('scheduled_start') else '?'
        lines.append(f"## {slot['meeting']} R{slot['race']} · {start}")
        for model in ('V6', 'V7'):
            a = lookup(index, slot['meeting'], slot['race'], model=model, now=now)
            if a is None:
                lines.append(f'- {model}: not assessed')
                continue
            cap = _ts(a['captured_at']).astimezone(tz).strftime('%-I:%M %p') if a.get('captured_at') else '?'
            lines.append(f"- {model}{' (research)' if model == 'V7' else ''}: **{a.get('bet_type') or 'NO BET'}** "
                         f"{_fmt(a['selections'])} · roughie {_fmt(a['roughies'])} · captured {cap} · "
                         f"prices {a['prices']} · run `{a['run_id']}`"
                         + (f" · [slip]({a['links']['combined-assessments.png']})" if a['links'].get('combined-assessments.png') else ''))
        lines.append('')
    return '\n'.join(lines)


def update(day, run_id, sink=None):
    """Add one run to today's index in the private archive. Never raises into the caller."""
    try:
        from operations.private_delivery import Sink
        sink = sink or Sink()
        raw = sink.read(f'runs/{day}/{run_id}/forecast.json')
        if not raw:
            return None
        listing = sink.api(f'contents/runs/{day}/{run_id}?ref=monty-operational-private-results', optional=True) or []
        files = {e.get('name') for e in listing if isinstance(e, dict)}
        current = sink.read(f'index/{day}.json')
        index = merge(json.loads(current) if current else None, entries(json.loads(raw), run_id, files), day)
        sink.commit({f'index/{day}.json': json.dumps(index, indent=1).encode(),
                     f'index/{day}.md': markdown(index).encode()},
                    message=f'Monty race index {day} [skip ci]')
        return index
    except Exception as exc:
        print(json.dumps(dict(stage='race_index_update', error=type(exc).__name__)), file=sys.stderr)
        return None


def rebuild(root, day):
    """Rebuild a day's index from a private-archive checkout (backfill; no provider calls)."""
    from pathlib import Path
    index = None
    for forecast in sorted(Path(root, 'runs', day).glob('*/forecast.json')):
        files = {p.name for p in forecast.parent.iterdir()}
        index = merge(index, entries(json.loads(forecast.read_text()), forecast.parent.name, files), day)
    return index


def main(argv=None):
    import argparse
    from pathlib import Path
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    lk = sub.add_parser('lookup'); lk.add_argument('root'); lk.add_argument('day'); lk.add_argument('meeting'); lk.add_argument('race')
    lk.add_argument('--model', default='V6')
    rb = sub.add_parser('rebuild'); rb.add_argument('root'); rb.add_argument('day'); rb.add_argument('--write', action='store_true')
    args = p.parse_args(argv)
    path = Path(args.root, 'index', f'{args.day}.json')
    if args.cmd == 'lookup':
        index = json.loads(path.read_text()) if path.is_file() else rebuild(args.root, args.day)
        found = lookup(index, args.meeting, args.race, model=args.model)
        print(json.dumps(found, indent=1) if found else f'NOT ASSESSED: {args.meeting} R{args.race} has no {args.model} assessment on {args.day}')
        return 0 if found else 1
    index = rebuild(args.root, args.day)
    if args.write:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(index, indent=1))
        path.with_suffix('.md').write_text(markdown(index))
    print(markdown(index))
    return 0


if __name__ == '__main__':
    sys.exit(main())
