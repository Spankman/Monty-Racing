"""Stage A early board (owner P0 directive 9 Dec 2026): assess the whole national card before prices are fresh.

Every whole-day capture now scores races whose prices are older than 5 minutes (`early_indicative`), instead of
omitting them. Those races never reach the official day board, betting approval or the scorecard: the official
board keeps its 5-minute freshness rule. This module ranks the SAME genuine V6/V7 outputs for an EARLY board:
* best bets: one per race, standard (engine best bet) first, then the highest genuine win probability (the
  approved relaxed rule), target three;
* roughies: $10+, one per race, never in a best-bet race, ranked by the genuine model-vs-market advantage
  (the Ruffy Score), standard = positive advantage AND positive point EV, otherwise RELAXED; target three.
Nothing here changes a probability or a score; negative EV is shown as such. Prices are labelled with the time
they were observed and are never presented as current.

Written privately: runs/<day>/<run>/early-board.txt and early/<day>.txt (latest), plus .json.
"""
import json
from datetime import datetime, timezone

MIN_ROUGHIE_ODDS = 10.0


def _tag(row):
    from operations.meeting_names import race_tags
    return ''.join(f' · {t}' for t in race_tags(row.get('race_class'), row.get('field_size')))
TARGET = 3


def _key(race):
    return race.get('country'), str(race.get('meeting', '')).casefold(), str(race.get('race'))


def candidates(forecast, version='V6'):
    bets, roughies = [], []
    for race in forecast.get('races') or []:
        if race.get('single_race_assessment'):
            continue
        model = (race.get('models') or {}).get(version) or {}
        ranked = model.get('ranked_runners') or []
        if model.get('status') != 'SCORED' or len(ranked) < 2:
            continue
        standard = {str(r['number']) for r in model.get('best_bets') or []}
        top = sorted(ranked, key=lambda r: -r['probability'])
        primary = next((r for r in top if str(r['number']) in standard), top[0])
        common = dict(country=race.get('country'), meeting=race.get('meeting'), race=str(race.get('race')),
                      scheduled_start=race.get('scheduled_start'), price_observed_at=race.get('price_observed_at'),
                      early=bool(race.get('early_indicative')), race_class=race.get('provider_race_class'),
                      field_size=len(ranked),
                      model_version=version)
        bets.append(dict(common, number=str(primary['number']), horse=primary.get('horse'), odds=primary.get('odds'),
                         probability=primary['probability'], bet_type=model.get('progression_bet_type'),
                         selections=[dict(number=str(s.get('number')), horse=s.get('horse'), odds=s.get('odds'))
                                     for s in model.get('ordered_selections') or []],
                         qualification='STANDARD' if str(primary['number']) in standard else 'RELAXED'))
        for r in ranked:
            odds, p, mkt = r.get('odds'), r.get('probability'), r.get('market_probability')
            if type(odds) not in (int, float) or odds < MIN_ROUGHIE_ODDS or mkt is None or p is None:
                continue
            advantage, ev = p - mkt, p * odds - 1
            roughies.append(dict(common, number=str(r['number']), horse=r.get('horse'), odds=odds, probability=p,
                                 market_probability=mkt, ruffy_score=advantage, expected_value=ev,
                                 qualification='STANDARD' if advantage > 0 and ev > 0 else 'RELAXED'))
    return bets, roughies


def fill_to_minimum(ranked, target, score):
    """Retain every standard and any four-decimal tie at the relaxed cutoff."""
    from operations.daily_best_bets import tie_score

    standard = [row for row in ranked if row['qualification'] == 'STANDARD']
    relaxed = [row for row in ranked if row['qualification'] == 'RELAXED']
    fill = relaxed[:max(0, target - len(standard))]
    if fill:
        cutoff = tie_score(score(fill[-1]))
        fill += [row for row in relaxed[len(fill):] if tie_score(score(row)) == cutoff]
    return standard + fill


def pick(bets, roughies, target=TARGET):
    """Approved order: best bets first (standard, then relaxed by probability); roughies exclude best-bet races."""
    order = sorted(bets, key=lambda b: (b['qualification'] != 'STANDARD', -b['probability'], b['meeting'], int(b['race'])))
    chosen = fill_to_minimum(order, target, lambda row: row['probability'])
    blocked = {_key(b) for b in chosen}
    per_race = {}
    for r in sorted(roughies, key=lambda r: (r['qualification'] != 'STANDARD', -r['ruffy_score'], -r['expected_value'])):
        if _key(r) not in blocked:
            per_race.setdefault(_key(r), r)
    ranked = list(per_race.values())
    picks = fill_to_minimum(ranked, target, lambda row: row['ruffy_score'])
    reason = None
    if len(picks) < target:
        reason = (f'only {len(picks)} eligible $10+ races outside the best-bet races'
                  if roughies else 'no $10+ runner in any assessed race')
    return chosen, picks, reason


def _time(ts):
    from zoneinfo import ZoneInfo
    try:
        return datetime.fromisoformat(str(ts).replace('Z', '+00:00')).astimezone(ZoneInfo('Australia/Brisbane')).strftime('%-I:%M%p').lower()
    except (TypeError, ValueError):
        return '?'


def document(forecast, coverage=None, version='V6'):
    bets, roughies = candidates(forecast, version)
    chosen, picks, reason = pick(bets, roughies)
    summary = (coverage or {}).get('summary') or {}
    races = (coverage or {}).get('races') or {}
    eligible = len(races) or None
    assessed = len({_key(b) for b in bets})
    return dict(schema='monty.early-board.v1', run_id=forecast.get('run_id'), date=forecast.get('date'),
                captured_at=forecast.get('captured_at'), model_version=version, best_bets=chosen, roughies=picks,
                roughie_shortfall_reason=reason, assessed_races=assessed, known_races=eligible,
                early_races=sum(b['early'] for b in bets), summary=summary)


def text(doc):
    full = doc['known_races'] and doc['assessed_races'] >= doc['known_races']
    lines = ['MONTY RACING', 'SMART TIPPING SLIP', 'EARLY FORM BOARD · BEST BETS & ROUGHIES', str(doc['date']),
             ('FULL CARD ASSESSED' if full else 'PARTIAL COVERAGE — PROVISIONAL SELECTIONS')
             + f" · {doc['assessed_races']} of {doc['known_races'] or '?'} races",
             'Preliminary: prices are as observed at the time shown, NOT current. Recheck every price before betting.', '']
    lines.append('BEST BETS')
    for b in doc['best_bets']:
        legs = ' '.join(f"#{s['number']}" for s in b['selections']) or f"#{b['number']}"
        lines.append(f"{b['meeting']} R{b['race']} {_time(b['scheduled_start'])} · {b['bet_type'] or 'WIN'} {legs} · "
                     f"#{b['number']} {b['horse']} ${b['odds']} (price at {_time(b['price_observed_at'])})"
                     f"{' · relaxed' if b['qualification'] != 'STANDARD' else ''}{_tag(b)}")
    lines += ['', 'ROUGHIES']
    for r in doc['roughies']:
        lines.append(f"{r['meeting']} R{r['race']} {_time(r['scheduled_start'])} · #{r['number']} {r['horse']} ${r['odds']} "
                     f"(price at {_time(r['price_observed_at'])}) · {'standard' if r['qualification'] == 'STANDARD' else 'relaxed, negative EV' if r['expected_value'] <= 0 else 'relaxed'}{_tag(r)}")
    if doc['roughie_shortfall_reason']:
        lines.append(f"Fewer than 3 roughies: {doc['roughie_shortfall_reason']}.")
    lines += ['', 'IN MONTY WE TRUST']
    return '\n'.join(lines)


def publish(day, run_id, sink=None):
    """Write the early board for one run and refresh early/<day>.*; never raises into the caller."""
    try:
        from operations.private_delivery import Sink
        sink = sink or Sink()
        raw = sink.read(f'runs/{day}/{run_id}/forecast.json')
        if not raw:
            return None
        forecast = json.loads(raw)
        if not any(r.get('early_indicative') for r in forecast.get('races') or []):
            return None                                   # nothing early in this capture
        cov = sink.read(f'coverage/{day}.json')
        doc = document(forecast, json.loads(cov) if cov else None)
        body = text(doc).encode()
        blob = json.dumps(doc, indent=1).encode()
        sink.commit({f'runs/{day}/{run_id}/early-board.txt': body, f'runs/{day}/{run_id}/early-board.json': blob,
                     f'early/{day}.txt': body, f'early/{day}.json': blob},
                    message=f'Monty early board {day} [skip ci]')
        return doc
    except Exception as exc:
        import sys
        print(json.dumps(dict(stage='early_board', error=type(exc).__name__)), file=sys.stderr)
        return None
