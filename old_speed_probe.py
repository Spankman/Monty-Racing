"""Side branch only. 1) Do Betfair's speed maps change after the races? Compares today's answer with fingerprints of our own pre-race copies.
2) Saves the 1 Nov - 13 Dec 2026 maps to the private archive, marked as fetched later. Prints counts only."""
import gzip, hashlib, json, os, time
from datetime import date, datetime, timedelta, timezone
from operations.acquire_tip_feeds import BETFAIR_HUB, get
import operations.acquire_rq_form as rq
h = lambda *a: hashlib.sha256('|'.join(map(str, a)).encode()).hexdigest()[:12]
F = ('speedcat', 'early_speed', 'late_speed', 'race_speed', 'ratedPrice')
ref = json.load(open('speed_ref.json')); total = [0] * 5; both = gone = new = 0
def fetch(day):
    for _ in range(3):
        code, body = get(BETFAIR_HUB.format(date=day)); time.sleep(2)
        if code == 200 and body: return body
    return b''
for day, old in sorted(ref.items()):
    now = {}
    for m in json.loads(fetch(day) or b'{}').get('meetings', []):
        for r in m.get('races', []):
            for x in r.get('runners', []): now[h(day, m.get('name'), r.get('number'), x.get('name'))] = [h(x.get(f)) for f in F]
    s = old.keys() & now.keys(); diff = [sum(old[k][i] != now[k][i] for k in s) for i in range(5)]
    both += len(s); gone += len(old.keys() - now.keys()); new += len(now.keys() - old.keys()); total = [a + b for a, b in zip(total, diff)]
    print('RESULT', day, 'saved', len(old), 'now', len(now), 'matched', len(s), 'changed', dict(zip(F, diff)))
print('RESULT ALL matched', both, 'gone', gone, 'new', new, 'changed', dict(zip(F, total)))
files, items, d = {}, [], date(2026, 11, 1)
while d <= date(2026, 12, 13):
    body = fetch(d); items.append(dict(date=str(d), bytes=len(body), sha256=hashlib.sha256(body).hexdigest(), fetched_at=datetime.now(timezone.utc).isoformat()))
    if body: files[f'feeds-fetched-later/betfair-hub-{d}.json.gz'] = gzip.compress(body, mtime=0)
    d += timedelta(days=1)
files['feeds-fetched-later/betfair-hub-manifest.json'] = json.dumps(dict(schema='monty.fetched-later.v1', basis='Fetched after the races. Never a pre-race capture.', items=items), indent=1).encode()
rq.BRANCH = 'expert-research'; rq.commit(files, 'Betfair speed maps 1 Nov - 13 Dec 2026, fetched later [skip ci]', os.environ['MONTY_PRIVATE_RESULTS_TOKEN'])
print('RESULT SAVED', len(files) - 1, 'of', len(items))
