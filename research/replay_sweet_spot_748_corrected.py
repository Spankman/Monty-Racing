"""Explicit one-off private recovery, with the owner-approved fixed odds band."""
from datetime import datetime, timezone
import json
from math import isfinite

from operations.daily_best_bets import race_key, tied_groups
from operations.private_delivery import Sink, encoded, sha
from operations.ticket_png import render_png, render_text

DAY = '2026-12-14'
RUN = '49172498429-1-747'
REF = '2ee49f429b17fb5622bf881ac0d40ec6ae7012bd'
RECEIPT = '0b4e0cb7606a6b2198ab82c6bbd01fa42b2d1c18e8643995f8ab7b5f4511a114'
PATH = f'provisional/sweet-spot/{DAY}/issue-748-corrected/'


def time(value):
    return datetime.fromisoformat(value)


def main():
    now = datetime.now(timezone.utc)
    sink = Sink()
    source = Sink(token=sink.token, branch=REF)
    stem = f'runs/{DAY}/{RUN}/'
    raw = source.read(stem + 'receipt.json')
    if sha(raw) != RECEIPT:
        raise ValueError('Published private receipt does not match')
    receipt = json.loads(raw)
    verified = {}
    for name in ('forecast.json', 'candidate-pool.json'):
        raw = source.read(stem + name)
        if sha(raw) != receipt['files'][name]:
            raise ValueError('Published source hash mismatch')
        verified[name] = json.loads(raw)
    forecast, pool = verified.values()
    if forecast['date'] != DAY or any(r['run_id'] != RUN for r in (forecast, pool, receipt)):
        raise ValueError('Wrong source run or racing date')
    as_of = time(forecast['captured_at'])
    board_raw = source.read(stem + 'day-board.json')
    board = json.loads(board_raw)['combined']
    if board['best_bets'] or board['sweet_spot'] or len(board['roughies']) != 3:
        raise ValueError('Published board differs from witnessed 1R')
    roughies = board['roughies']
    blocked = {race_key(row) for row in roughies}
    assessed = {race_key(row) for row in pool['engines']['V6']['sweet_candidates']}
    candidates = []
    for race in forecast['races']:
        key = race_key(race)
        if key not in assessed or key in blocked or time(race['scheduled_start']) <= as_of:
            continue
        ranked = sorted(race['models']['V6']['ranked_runners'], key=lambda row: -row['probability'])
        for rank, row in enumerate(ranked, 1):
            if not (isfinite(row['probability']) and 0 < row['probability'] <= 1 and 4 <= row['odds'] <= 10):
                continue
            candidates.append(dict(country=race['country'], meeting=race['meeting'], race=race['race'],
                                   primary_number=row['number'], model_rank=rank, probability=row['probability'],
                                   odds=row['odds'], qualification='RELAXED', sweet_spot_odds_tier='RELAXED',
                                   selections=[row], scheduled_start=race['scheduled_start'],
                                   price_observed_at=race['price_observed_at'],
                                   note=f"Historical replay · Lower expectation · expired quote {race['price_observed_at']} · recheck expiry"))
            break
    ranked = sorted(candidates, key=lambda row: (-row['probability'], race_key(row)))
    chosen = tied_groups(ranked, lambda row: row['probability'])
    if not chosen or any(not 4 <= r['odds'] <= 10 for r in chosen):
        raise ValueError('Expected three genuine in-band assessments')
    if any(time(r['scheduled_start']) <= as_of for r in roughies):
        raise ValueError('An existing roughie has already jumped')
    roughies = [dict(r, note=(r.get('note') or '') + ' · historical replay; expired odds') for r in roughies]
    view = dict(date=DAY, version='V6', races=[], sweet_spot=chosen, daily_ruffies=roughies,
                win_strategy=True, status_text='Official V6 · latest capture 8:27 AEST · expired odds')
    opts = dict(historical=True, headline='SWEET SPOT & ROUGHIES')
    png, copy = render_png(view, now, **opts), render_text(view, now, **opts).encode()
    from io import BytesIO
    from PIL import Image
    with Image.open(BytesIO(png)) as image:
        image.verify()
    if any(r['selections'][0]['horse'].encode() not in copy for r in chosen):
        raise ValueError('Selection missing in copyable text')
    status = dict(sweet_spot=len(chosen), lower_expectation=len(chosen), roughies=len(roughies),
                  viable_races=len(candidates), witnessed_published_best_bet_races=0)
    sink.commit({PATH+'slip.png': png, PATH+'slip.txt': copy,
                 PATH+'receipt.json': encoded(dict(status, source_commit=REF, source_run=RUN,
                     source_receipt_sha256=RECEIPT, board_sha256=sha(board_raw),
                     rendered_at=now.isoformat(), historical_only=True, settlement_eligible=False, png_sha256=sha(png), text_sha256=sha(copy),
                     sweet_spot_rows=chosen, roughie_rows=roughies))},
                create_only=(PATH+'receipt.json',), message='Corrected 14 December Sweet Spot recovery [skip ci]')
    print(json.dumps(status, sort_keys=True))


if __name__ == '__main__':
    main()
