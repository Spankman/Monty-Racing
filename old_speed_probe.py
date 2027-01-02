"""Side branch only: does Betfair's free ratings address still serve old days, and do they carry speed maps? 1 Nov 2026 on, the live period. Prints counts."""
import json, time, collections
from operations.acquire_tip_feeds import BETFAIR_HUB, get
for day in ('2026-11-01', '2026-11-03', '2026-11-14', '2026-11-25', '2026-12-05', '2026-12-12', '2026-12-26'):
    code, body = get(BETFAIR_HUB.format(date=day)); time.sleep(2)
    try: doc = json.loads(body) if body else {}
    except ValueError: print('RESULT', day, code, 'not json', len(body)); continue
    ms = doc.get('meetings') or []; run = [x for m in ms for r in m.get('races', []) for x in r.get('runners', [])]
    full = lambda k: sum(x.get(k) not in (None, '', 'No Data', 'Unknown') for x in run)
    print('RESULT', day, code, 'meetings', len(ms), 'races', sum(len(m.get('races', [])) for m in ms), 'runners', len(run), {k: full(k) for k in ('ratedPrice', 'speedcat', 'early_speed', 'late_speed', 'race_speed')},
          sorted({k for x in run[:50] for k in x}), sorted(m.get('name', '') for m in ms)[:3], sorted({str(k) for m in ms[:1] for k in m}))
