"""When is a recovery capture worth buying? (shared by RMR and the automatic planner)

PuntersEdge's own refresh rule (published OpenAPI, `refresh_tier`):
  live  inside 3 hours of the jump: books re-priced every 8-20 s;
  card  further out: books re-priced about every 15 minutes.
Monty requires prices under 5 minutes old, so a card-tier race is only usable in the minutes after
its 15-minute re-price, and a second capture a minute after the first returns the same stale quotes.
A live-tier race is reliably fresh.

So a recovery capture is worthwhile when:
  * an outstanding race has ENTERED the live tier since the last capture (it will now be fresh), or
  * at least `card_retry_minutes` have passed since the last capture (card races re-priced since).
Otherwise it is deferred, with the reason and the next useful time. Assessed, closed and unsupported
(not_covered) races are never recovery targets. No freshness or integrity rule is changed.
"""
from datetime import datetime, timedelta

LIVE_TIER = timedelta(hours=3)
RECOVERABLE = {'stale_prices', 'early_assessed', 'not_on_price_board', 'identity_conflict', 'other'}


def _ts(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def last_capture(register):
    times = [_ts(a['at']) for a in (register or {}).get('attempts', []) if a.get('at')]
    return max(times) if times else None


MIN_GAP_MINUTES = 10


LAST_CHANCE = (timedelta(minutes=3), timedelta(minutes=20))


def assess(register, now, *, card_retry_minutes=15, last=None, min_gap_minutes=MIN_GAP_MINUTES):
    """min_gap: 6 Dec #553/#557 — RM6 and RMR sent together bought two captures 90 s apart (+0 for 7 credits)."""
    last = last or last_capture(register)
    outstanding, live, card, newly_live, last_chance = [], [], [], [], []
    from puntersedge_adapter import outside_thoroughbred
    for entry in (register or {}).get('races', {}).values():
        if outside_thoroughbred((register or {}).get('day'), entry.get('meeting'), entry):
            continue
        start = entry.get('scheduled_start')
        if entry.get('status') not in RECOVERABLE or not start or _ts(start) <= now:
            continue
        outstanding.append(entry)
        if LAST_CHANCE[0] <= _ts(start) - now <= LAST_CHANCE[1]:
            # 8 Dec: live-tier races were still stale 1-3 h out; prices refresh close to the jump, and a
            # 10-minute capture gap inside a 17-minute window gives every race at least one near-jump look.
            last_chance.append(entry)
        if _ts(start) - now <= LIVE_TIER:
            live.append(entry)
            if last is None or _ts(start) - LIVE_TIER > last:
                newly_live.append(entry)
        else:
            card.append(entry)
    retry_at = (last + timedelta(minutes=card_retry_minutes)) if last else now
    card_due = bool(outstanding) and now >= retry_at
    gap_open = last is None or now - last >= timedelta(minutes=min_gap_minutes)
    entering = sorted(_ts(e['scheduled_start']) - LIVE_TIER for e in card)
    upcoming = [t for t in entering if t > now]
    chance_opens = sorted(_ts(e['scheduled_start']) - LAST_CHANCE[1] for e in outstanding)
    chance_next = next((t for t in chance_opens if t > now), None)
    candidates = [t for t in [retry_at if outstanding else None, upcoming[0] if upcoming else None, chance_next]
                  if t and t > now]
    next_useful = min(candidates) if candidates else None
    if not gap_open and outstanding:
        earliest = last + timedelta(minutes=min_gap_minutes)
        next_useful = max(next_useful, earliest) if next_useful else earliest
    if not outstanding:
        reason = 'no outstanding recoverable races'
    elif not gap_open:
        reason = (f'a capture ran {int((now - last).total_seconds() // 60)} min ago (minimum {min_gap_minutes} min between '
                  'captures; its prices are still the latest available)')
    elif newly_live:
        reason = f'{len(newly_live)} outstanding races entered the 3-hour live-pricing window since the last capture'
    elif card_due:
        reason = f'{card_retry_minutes}+ minutes since the last capture; card-tier prices have been re-priced'
    else:
        reason = (f'last capture {int((now - last).total_seconds() // 60)} min ago; the {len(outstanding)} outstanding races '
                  'were already captured in their current pricing tier, so a new capture now would return the same '
                  'out-of-date prices')
    # 8 Dec 13:10: national captures near the jump came back stale (0 of 11 recovered in four captures);
    # last-chance races are now recovered per venue by the planner (venue_plan), not by a national capture.
    return dict(worthwhile=gap_open and (bool(newly_live) or card_due), reason=reason,
                outstanding=len(outstanding), last_chance=sorted(f"{e['meeting']} R{e['race']}" for e in last_chance),
                live_tier=len(live), card_tier=len(card), newly_live=sorted(f"{e['meeting']} R{e['race']}" for e in newly_live),
                last_capture=last.isoformat() if last else None, next_useful_at=next_useful.isoformat() if next_useful else None)


def plain(decision, tz):
    nxt = decision.get('next_useful_at')
    when = _ts(nxt).astimezone(tz).strftime('%-I:%M %p') if nxt else None
    text = (f"**No recovery capture yet** — {decision['reason']}. {decision['outstanding']} races outstanding "
            f"({decision['live_tier']} inside 3 h of the jump, {decision['card_tier']} further out: PuntersEdge re-prices "
            "those only about every 15 minutes, so they often fail Monty's 5-minute freshness rule).")
    if when:
        text += f' Next useful recovery: about {when} Brisbane — the automatic recovery will run then; no need to resend.'
    return text + ' No credits spent.'
