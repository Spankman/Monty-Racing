"""One-off owner-approved regeneration from retained private V6 assessments."""
from datetime import datetime, timezone
import json
import os

from operations import day_board
from operations.private_delivery import Sink, encoded, sha
from operations.ticket_png import render_png, render_text

DAY = '2026-12-14'
RUN = '49172498429-1-747'
PREFIX = f'provisional/sweet-spot/{DAY}/issue-748/'


def main():
    now = datetime.now(timezone.utc)
    sink = Sink()
    source = Sink(token=sink.token, branch=os.environ['SOURCE_ARCHIVE_COMMIT'])
    base = f'runs/{DAY}/{RUN}/'
    raw_receipt = source.read(base + 'receipt.json')
    receipt = json.loads(raw_receipt)
    inputs = {}
    for name in ('forecast.json', 'candidate-pool.json'):
        raw = source.read(base + name)
        if sha(raw) != receipt['files'][name]:
            raise ValueError('Archived run hash mismatch')
        inputs[name] = json.loads(raw)
    forecast, pool = inputs['forecast.json'], inputs['candidate-pool.json']
    if any(doc.get('run_id') != RUN for doc in (receipt, forecast, pool)):
        raise ValueError('Archived run identity mismatch')
    if receipt['date'] != DAY or forecast['date'] != DAY or pool['captured_at'] != forecast['captured_at']:
        raise ValueError('Archived racing date or capture mismatch')
    runs = [dict(run_id=RUN, captured_at=pool['captured_at'], pool=pool)]
    boards = {engine: day_board.board(runs, now, engine) for engine in day_board.ENGINES}
    merged, view, options = day_board.publication(DAY, boards, runs)
    models = {day_board._key(row): row['models']['V6'] for row in forecast['races'] if 'V6' in row['models']}
    sweet = merged['sweet_spot']
    expect = [('Orange', '3', '8', 3.70), ('Armidale', '6', '2', 3.40), ('Orange', '7', '7', 3.90)]
    actual = [(r['meeting'], str(r['race']), str(r['primary_number']), r['odds']) for r in sweet]
    if actual != expect:
        raise ValueError('Replayed selections differ from the verified fallback cohort')
    for row in sweet:
        top = max(models[day_board._key(row)]['ranked_runners'], key=lambda runner: runner['probability'])
        if (str(top['number']), top['probability'], top['odds']) != (
                str(row['primary_number']), row['probability'], row['odds']):
            raise ValueError('Rank-one runner or frozen probability mismatch')
    if {day_board._key(r) for r in sweet} & {day_board._key(r) for r in merged['roughies']}:
        raise ValueError('Sweet Spot and roughie race overlap')
    png = render_png(view, now, historical=True, **options)
    copy = render_text(view, now, historical=True, **options).encode()
    from io import BytesIO
    from PIL import Image
    with Image.open(BytesIO(png)) as image:
        image.verify()
    if any(r['selections'][0]['horse'].encode() not in copy for r in sweet):
        raise ValueError('Selected runner missing from copyable slip')
    summary = dict(assessed_v6=boards['V6']['races_considered'], sweet_spot=len(sweet),
                   relaxed=sum(r['sweet_spot_odds_tier'] == 'RELAXED' for r in sweet),
                   floor=sweet[0]['sweet_spot_floor'], roughies=len(merged['roughies']))
    evidence = dict(summary, run_id=RUN, captured_at=forecast['captured_at'], evaluated_at=now.isoformat(),
                    source_commit=source.branch, source_receipt_sha256=sha(raw_receipt),
                    png_sha256=sha(png), text_sha256=sha(copy), sweet_spot_rows=sweet)
    sink.commit({PREFIX + 'slip.png': png, PREFIX + 'slip.txt': copy, PREFIX + 'receipt.json': encoded(evidence)},
                create_only=(PREFIX + 'receipt.json',), message='Private regenerated 14 December Sweet Spot slip [skip ci]')
    print(json.dumps(summary, sort_keys=True))


if __name__ == '__main__':
    main()
