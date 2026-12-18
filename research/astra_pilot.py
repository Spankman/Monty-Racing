"""Offline only. Run as python -m research.astra_pilot with private data/ files."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime as dt
from copy import deepcopy
import json
from operations import day_board as db, tips_blend as tb, sweet_band
from operations.daily_best_bets import candidate_pool
from operations.ruffies import roughie_pool
from operations.sweet_fallback import relaxed_rows
from operations.slip_runs import top3_combined
from unittest.mock import patch

def favourite(rows):
    low = min((x['odds'] for x in rows))
    tied = [x for x in rows if x['odds'] == low]
    return {int(x['number']): 1 / len(tied) for x in tied} if 6 <= low < 8 else {}

def ids(rows):
    return {(db._key(x), str(x.get('primary_number', x.get('number')))) for x in rows}

def replay(i):

    def read(name, digest=None):
        raw = Path(f'data/{i}{name}.json').read_bytes()
        if digest:
            assert sha256(raw).hexdigest() == digest
        return json.loads(raw)
    rec = read('receipt')
    assert rec['run_id'] == str([49659962076, 49917454081, 50169766487][i]) + '-1-daily'
    f = read('forecast', rec['forecast_sha256'])
    pool = read('candidate-pool', rec['files']['candidate-pool.json'])
    saved = read('day-board')
    day = f['date']
    run = f['run_id']
    assert saved['runs'] == [run] and rec['date'] == day and (rec['run_id'] == pool['run_id'] == run)
    now = dt.fromisoformat(f['generated_at'])
    cutoff = dt.fromisoformat(f['captured_at'])
    tips = [x for t, rows in json.loads(Path('data/tips.json').read_text()) if dt.fromisoformat(t) < cutoff for x in rows if x['date'] == day and max((dt.fromisoformat(x[k]) for k in ['captured_at', 'published_at'])) < cutoff]
    assert len(tips) == [132, 0, 0][i]
    print(day, 'tips', len(tips))

    def candidates(x):
        return candidate_pool(x, 'V6', now, intelligence=False, top_rated=True)
    results = {}
    for a in 'ABCDE':
        base = deepcopy(f)
        if a == 'A':
            for race in base['races']:
                rows = race['models']['V6'].get('ranked_runners', [])
                if rows and all((x.get('odds') for x in rows)):
                    z = sum((1 / x['odds'] for x in rows))
                    for x in rows:
                        x['probability'] = 1 / x['odds'] / z
        with patch.object(sweet_band, 'shares', favourite if a == 'E' else sweet_band.shares):
            model, info = tb.apply(base, rows=tips, weight=0.1 if a in 'CDE' else 0, band_weight=0.05 if a in 'DE' else 0, v7_weight=0)
        assert info['status'] != 'UNAVAILABLE'
        leaders = candidates(model)
        local = deepcopy(pool)
        v = local['engines']['V6']
        v['sweet_candidates'] = v['best_bets'] = list(leaders.values())
        v['sweet_alternatives'] = relaxed_rows(base, candidates(base), now)
        v['roughies'] = [db._slim(x) for x in roughie_pool(model['races'], 'V6', now, intelligence=False).values()]
        if i == 0:
            for x in v['roughies']:
                x['ruffy_score'] = x['model_probability'] - x['normalised_market_probability']
                x.pop('favourite_odds', None)
        runs = [dict(pool=local, run_id=run, captured_at=f['captured_at'])]
        boards = {k: db.board(runs, now, k, run, sweet_protected=set()) for k in ['V6', 'V7']}
        b = boards['V6']
        ss, rr = top3_combined(b['sweet_spot'], b['default_roughies'])
        mixed = db.publication(day, boards, runs)[0]
        if i == 0:
            extra = db.v7_extras(boards)
            mixed = dict(sweet_spot=b['sweet_spot'] + extra[0], roughies=b['default_roughies'] + extra[1])
        results[a] = (leaders, ss, rr, mixed, model)
        if a == 'D':
            assert ids(leaders.values()) == ids(pool['engines']['V6']['sweet_candidates'])
            assert all((ids(mixed[k]) == ids(saved['combined'][k]) for k in ('sweet_spot', 'roughies')))
            print('blended', info['races_blended'], 'archive', pool['tips_factor']['races_blended'])
            for k in ('sweet_spot', 'roughies'):
                print(k, 'matches', len(ids(mixed[k]) & ids(saved['combined'][k])), len(mixed[k]), len(saved['combined'][k]))
            print('leader parity', len(ids(leaders.values()) & ids(pool['engines']['V6']['sweet_candidates'])), len(leaders), len(pool['engines']['V6']['sweet_candidates']))
    for a, b in ['AB', 'BC', 'CD', 'DE', 'CE']:
        l, s, r, m, _ = results[a]
        h, t, u, n, _ = results[b]
        assert l.keys() == h.keys()
        if a == 'A':
            print(a + b, 'market to V6 leader changes', len(ids(l.values()) - ids(h.values())))
            continue
        print(a + b, len(l), len(ids(l.values()) - ids(h.values())), len(ids(t) - ids(s)), len(ids(u) - ids(r)), *[len(ids(n[k]) - ids(m[k])) for k in ['sweet_spot', 'roughies']])
    return results
import re, collections, math

def norm(x):
    return re.sub('[^A-Z0-9]', '', x.upper())

def check():
    f = json.load(open('data/0forecast.json'))
    from operations.tip_feeds_parse import dedupe
    from operations.meeting_names import normal
    rows = dedupe([x for t, rows in json.load(open('data/tips.json')) if t < f['captured_at'] for x in rows if x['date'] == f['date'] and x['published_at'] < f['captured_at']])
    tips = tb.counts(rows, f['captured_at'])
    c = collections.Counter()
    for r in f['races']:
        k = tb.race_tips_key(r['meeting'], int(r['race']), tips)
        for x in rows:
            if (normal(x['meeting']), int(x['race'])) != k:
                continue
            m = [z for z in r['models']['V6']['ranked_runners'] if int(z['number']) == int(x['number'])]
            if m:
                assert norm(m[0]['horse']) in {norm(x['horse']), norm(x['horse']) + 'NZ'}
            c['out' if not m else 'ok' if norm(x['horse']) == norm(m[0]['horse']) else 'diff'] += 1
    print(c)

def score(i, shift=False):
    results = replay(i)
    file = Path(f'data/{i}res.json')
    if i != 1:
        return
    doc = json.loads(file.read_text())
    assert not doc['truncated'] and doc['date'] == '2026-12-17' and (doc['country'] == 'AU')
    from operations.meeting_names import same_meeting
    good = {}
    lost = collections.Counter()
    for r in results['B'][-1]['races']:
        key = db._key(r)
        matches = [x for x in doc['results'] if same_meeting(r['meeting'], x['venue']) and str(x['race_number']) == str(r['race']) and (x['status'] == 'final') and (x['country'] == r['country']) and (dt.fromisoformat(x['start_time']) == dt.fromisoformat(r['scheduled_start']) or (shift and 0 < (dt.fromisoformat(x['start_time']) - dt.fromisoformat(r['scheduled_start'])).total_seconds() <= 3600))]
        if len(matches) != 1:
            lost['unmatched'] += 1
            continue
        x = matches[0]
        active = [z for z in x['runners'] if z['status'] == 'ran']
        raw = r['models']['V6']['ranked_runners']

        def name(s):
            return norm(re.sub('\\s*\\([A-Za-z]{2,3}\\)$', '', s))
        if {int(z['number']) for z in active} != {int(z['number']) for z in raw}:
            lost['changed'] += 1
            continue
        if {(int(z['number']), name(z['name'])) for z in active} != {(int(z['number']), name(z['horse'])) for z in raw}:
            lost['names'] += 1
            continue
        w = [z for z in active if str(z['position']) == '1']
        if len(w) != 1 or w[0]['dead_heat']:
            lost['winner'] += 1
            continue
        good[key] = int(w[0]['number'])
    print('paired', len(good), lost)
    for left, right in ('AB', 'BC', 'CD', 'DE'):

        def win(arm):
            return {db._key(z) for z in results[arm][0].values() if good.get(db._key(z)) == int(z['primary_number'])}
        print(left + right, 'gain/loss', len(win(right) - win(left)), len(win(left) - win(right)))
    if not good:
        return
    for a, (l, s, r, m, model) in results.items():
        ll = bs = hit = 0
        for x in model['races']:
            k = db._key(x)
            if k not in good:
                continue
            p = {int(z['number']): z['probability'] for z in x['models']['V6']['ranked_runners']}
            w = good[k]
            hit += max(p, key=p.get) == w
            ll -= math.log(p[w])
            bs += sum(((v - (n == w)) ** 2 for n, v in p.items()))
        print(a, hit, round(ll / len(good), 5), round(bs / len(good), 5))
        for section, rows in [('ss', s), ('rr', r), ('mixedSS', m['sweet_spot']), ('mixedRR', m['roughies'])]:
            if a == 'A' and section != 'ss':
                continue
            if not all((db._key(z) in good for z in rows)):
                print(section, 'incomplete')
                continue
            wins = [z for z in rows if int(z.get('primary_number', z.get('number'))) == good[db._key(z)]]
            print(section, len(wins), len(rows), sum((z['odds'] for z in wins)) - len(rows))
if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Verification requires assertions')
    check()
    for i in range(3):
        score(i)
    print('Secondary shifted-start diagnostic')
    score(1, True)
