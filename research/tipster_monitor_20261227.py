"""Read-only, aggregate-only December tip monitoring; prereg 20261227."""
import hashlib
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from operations.meeting_names import normal, same_meeting, course_venue

V6_COMMIT = "aa337e7aa37e1c4d349db0d3059e85cd85676348"
V6_SHA = "f44e31f74ed017f915963950b17f144fbf6c994854403a39ba197fe5923d3fb7"

START, END = date(2026, 12, 17), date(2026, 12, 26)
def days(start, end):
    while start <= end:
        yield start.isoformat()
        start += timedelta(days=1)

def read(p):
    return json.loads(p.read_text())

def time(s):
    x = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    if x.tzinfo is None or x.utcoffset() is None:
        raise ValueError('missing timezone')
    return x

def norm(s):
    return re.sub(r'[^a-z0-9]', '', str(s or '').lower())

def key(venue, race):
    return normal(venue), int(race)

def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def manifest_names(src, day):
    if src == 'betfair-hub':
        return {'betfair-hub-' + day}
    if src.startswith('sen:'):
        return {'sen-tips'}
    if src.startswith('racingnsw:'):
        return {'racingnsw-rss'}
    return {
        'justhorseracing': {'justhorseracing', 'justhorseracing-tips'},
        'getyourtipsout': {'getyourtipsout'},
        'betdeluxe': {'betdeluxe-tips'},
        'winform': {'winform'},
        'beforeyoubet': {'beforeyoubet-term', 'beforeyoubet-rss'}
    }.get(src, set())

def source_time(row, doc, manifest):
    names = manifest_names(row['source'], row['date'])
    fetches = [time(i['fetched_at']) for i in manifest['items']
               if i.get('name') in names and i.get('http') == 200 and i.get('bytes', 0) > 0
               and re.fullmatch(r'[a-f0-9]{64}', str(i.get('sha256','')))]
    if not fetches:
        raise ValueError('no source evidence')
    return max(time(doc['captured_at']), time(manifest['captured_at']), max(fetches),
               time(row['captured_at']), time(row['published_at']))

def collect_tips(root, rejected):
    seen = {}
    scope = set(days(START, END))
    for d in days(START - timedelta(days=1), END):
        for p in sorted((root / 'feeds' / d).glob('*/tips.json')):
            try:
                doc = read(p)
                manifest = read(p.with_name('manifest.json'))
                if doc['schema'] != 'monty.tip-rows.v1' or manifest['schema'] != 'monty.tip-feeds-capture.v1':
                    raise ValueError('schema')
            except (ValueError, KeyError, TypeError, OSError):
                rejected['capture_missing_valid_manifest'] += 1
                continue
            for row in doc.get('rows', []):
                if row.get('date') not in scope:
                    continue
                try:
                    t = source_time(row, doc, manifest)
                    src = str(row['source'])
                    horse = norm(row['horse'])
                    venue, race = key(row['meeting'], row['race'])
                    n = int(row['number'])
                    if not src or not venue or not horse or n < 1:
                        raise ValueError('identity')
                    k = (row['date'], venue, race, src, n, horse)
                    if k not in seen or t < seen[k]:
                        seen[k] = t
                except (ValueError, KeyError, TypeError):
                    rejected['tip_invalid_identity_time_or_source_manifest'] += 1
    return seen

def venue_candidates(mapping, venue, race):
    exact = (venue, race)
    if exact in mapping:
        return [exact]
    def compatible(other):
        return same_meeting(venue, other) or course_venue(venue) == other or course_venue(other) == venue
    return [k for k in mapping if k[1] == race and compatible(k[0])]

def pure_field(model, receipt, rows):
    meta = (receipt.get('models') or {}).get('V6') or {}
    if (meta.get('commit') != V6_COMMIT or meta.get('model_sha256') != V6_SHA or
            model.get('model_commit') != V6_COMMIT or model.get('model_version') != 'V6' or
            model.get('model_inference') is not True):
        return {}
    if all('probability_v6_pure' in r for r in rows):
        vals = [r['probability_v6_pure'] for r in rows]
    elif (not model.get('tips_factor') and not any('probability_v6_pure' in r or 'tips' in r or 'band_share' in r for r in rows)):
        vals = [r.get('probability') for r in rows]
    else:
        return {}
    if not all(finite(v) and 0 < v <= 1 for v in vals) or not math.isclose(sum(vals), 1, rel_tol=0, abs_tol=1e-6):
        return {}
    return {int(r['number']): v for r,v in zip(rows,vals)}

def assessments(root, day, rejected):
    out = defaultdict(list)
    for p in sorted((root / 'runs' / day).glob('*/receipt.json')):
        try:
            rec = read(p)
            blob = p.with_name('forecast.json').read_bytes()
            if rec.get('date') != day or rec.get('run_id') != p.parent.name or hashlib.sha256(blob).hexdigest() != rec.get('forecast_sha256'):
                raise ValueError('receipt')
            doc = json.loads(blob)
            if doc.get('date') != day or doc.get('run_id') != p.parent.name or doc.get('source_mode') != 'LIVE':
                raise ValueError('forecast identity or mode')
        except (ValueError, KeyError, TypeError, OSError):
            rejected['unverified_forecast'] += 1
            continue
        for race in doc.get('races', []):
            try:
                start = time(race['scheduled_start'])
                captured = time(race['captured_at'])
                if race.get('country') != 'AU' or race.get('assessed_after_advertised_start') or start.astimezone(__import__('datetime').timezone(timedelta(hours=10))).date().isoformat() != day:
                    continue
                model = race['models']['V6']
                if model.get('status') != 'SCORED':
                    raise ValueError('not scored')
                decision, published = time(model['decision_at']), time(rec['publication_at'])
                if not captured <= decision <= published < start:
                    rejected['forecast_not_verified_pre_scheduled_off'] += 1
                    continue
                cutoff = min(captured, time(race['price_observed_at']))
                rows = model['ranked_runners']
                if int(race['data_completeness']['active_runners']) != len(rows):
                    raise ValueError('active roster count')
                pure = pure_field(model, rec, rows)
                field = {}
                for row in rows:
                    n, name, price = int(row['number']), norm(row['horse']), row['odds']
                    if n in field or not name or not finite(price) or price <= 1:
                        raise ValueError('field')
                    for q in row.get('quote_timestamps') or []:
                        cutoff = min(cutoff, time(q))
                    field[n] = (name, float(price), pure.get(n))
                if len(field) < 2 or len({v[0] for v in field.values()}) != len(field):
                    raise ValueError('small or duplicate field')
                out[key(race['meeting'], race['race'])].append((cutoff, field))
            except (ValueError, KeyError, TypeError):
                rejected['forecast_incomplete_field_or_clock'] += 1
    return out

def certified_result(race):
    comp = race.get('completeness') or {}
    if (race.get('field_status') != 'complete' or race.get('field_source') != 'racing_australia' or
            comp.get('state') != 'complete_full_field' or comp.get('result_final') is not True or
            comp.get('outcomes_complete') is not True):
        raise ValueError('uncertified_result_roster')
    if race.get('unresolved'):
        raise ValueError('unresolved_result')
    places, scratch, known = {}, set(), set()
    for row in race.get('runners') or []:
        n, name = int(row['number']), norm(row.get('name'))
        if n < 1 or n in known or not name:
            raise ValueError('invalid_result_runner')
        known.add(n)
        if row.get('status') == 'scratched':
            if row.get('position') is not None:
                raise ValueError('scratch_with_finish')
            scratch.add(n)
            continue
        pos = row.get('position')
        if row.get('status') != 'ran' or not isinstance(pos, int) or isinstance(pos,bool) or pos < 1:
            raise ValueError('missing_explicit_finish')
        if row.get('dead_heat'):
            raise ValueError('dead_heat')
        places[n] = (pos, name)
    if len(places) < 2 or len({name for _,name in places.values()}) != len(places):
        raise ValueError('invalid_result_roster')
    if len({pos for pos,_ in places.values()}) != len(places):
        raise ValueError('dead_heat_or_duplicate_position')
    winners = [n for n,(pos,_) in places.items() if pos == 1]
    if len(winners) != 1:
        raise ValueError('winner_not_unique')
    short = {}
    for row in race.get('placings') or []:
        n, pos = int(row['number']), int(row['position'])
        name = norm(row.get('name') or row.get('horse') or row.get('horse_name'))
        if n in short or not name or places.get(n) != (pos,name):
            raise ValueError('official_placing_conflict')
        short[n] = pos
    if short.get(winners[0]) != 1:
        raise ValueError('official_winner_not_confirmed')
    if not {int(n) for n in race.get('scratched') or []}.issubset(scratch):
        raise ValueError('scratch_conflict')
    return winners[0], places, set(), scratch

def final_fields(root, day, rejected):
    try:
        doc = read(root / 'results-history' / (day + '.json'))
        if doc.get('schema') != 'monty.results-history.v1' or doc.get('date') != day or doc.get('country') != 'AU' or doc.get('truncated'):
            raise ValueError('incomplete result day')
    except (ValueError, KeyError, TypeError, OSError):
        rejected['missing_or_incomplete_result_day'] += 1
        return {}
    out, conflict = {}, set()
    for race in doc.get('results', []):
        if race.get('country') != 'AU' or race.get('status') != 'final':
            continue
        k = None
        try:
            k = key(race.get('venue_canonical') or race['venue'], race['race_number'])
            val = certified_result(race)
            if k in out and out[k] != val:
                conflict.add(k)
            out[k] = val
        except (ValueError, KeyError, TypeError) as e:
            reason = str(e) if isinstance(e,ValueError) and str(e) in {
                'uncertified_result_roster','unresolved_result','invalid_result_runner','scratch_with_finish',
                'missing_explicit_finish','dead_heat','invalid_result_roster','dead_heat_or_duplicate_position',
                'winner_not_unique','official_placing_conflict','official_winner_not_confirmed','scratch_conflict'
            } else 'schema_or_identity'
            rejected['result_record_' + reason] += 1
            # An uncertified duplicate must not silently mask conflicting final records.
            if k is not None:
                conflict.add(k)
    return {k: v for k,v in out.items() if k not in conflict}

def field_metrics(field, result, n):
    winner, places, nonfinish, scratch = result
    if set(field) != set(places) | nonfinish or set(field) & scratch:
        return None
    if any(not name or field[num][0] != name for num, (_, name) in places.items()):
        return None
    inv = {j: 1 / v[1] for j, v in field.items()}
    market = {j: v / sum(inv.values()) for j, v in inv.items()}
    pure = {j: v[2] for j, v in field.items()}
    if not all(finite(v) and v >= 0 for v in pure.values()) or sum(pure.values()) <= 0:
        pure = None
    else:
        pure = {j: v / sum(pure.values()) for j, v in pure.items()}
    def arm(j):
        return (int(j == winner), market[j], field[j][1] if j == winner else 0.0)
    def losses(p):
        return (-math.log(max(1e-15, p[winner])), sum((v - int(j == winner)) ** 2 for j, v in p.items()))
    return (arm(n), arm(max(market, key=lambda j: (market[j], -j))),
            arm(max(pure, key=lambda j: (pure[j], -j))) if pure else None,
            losses(market), losses(pure) if pure else None)

def stats(rows):
    count = len(rows)
    wins, exp, ret = (sum(r[i] for r in rows) for i in range(3))
    return [wins / count, wins / exp, ret / count - 1]

def summary(items, arm):
    records = [(day, vals[arm]) for day, _, vals in items if vals[arm] is not None]
    if not records:
        return None
    group = defaultdict(list)
    for day, x in records:
        group[day].append(x)
    a = [x for _, x in records]
    point = stats(a)
    ci = None
    if len(group) >= 5:
        rng = random.Random(20261227)
        groups = list(group.values())
        b = [stats([r for g in rng.choices(groups, k=len(groups)) for r in g]) for _ in range(2000)]
        ci = [[round(sorted(v)[49], 5), round(sorted(v)[1949], 5)] for v in zip(*b)]
    return dict(n=len(a), days=len(group), wins=sum(v[0] for v in a), strike=round(point[0],5),
                ae=round(point[1],5), roi=round(point[2],5), ci95_strike_ae_roi=ci)

def report(items):
    # Comparator rows match the selection-level cohort; race counts expose repetitions.
    paired = [r for r in items if r[2][2] is not None]
    def score(subset, arm):
        if not subset:
            return None
        x = [r[2][arm] for r in subset]
        grouped = defaultdict(list)
        for day, _, vals in subset:
            grouped[day].append(vals[arm])
        ci = None
        if len(grouped) >= 5:
            rng = random.Random(20261227)
            g = list(grouped.values())
            boot = []
            for _ in range(2000):
                sample = [r for bunch in rng.choices(g,k=len(g)) for r in bunch]
                boot.append(tuple(sum(v[i] for v in sample)/len(sample) for i in (0,1)))
            ci = [[round(sorted(v)[49],5),round(sorted(v)[1949],5)] for v in zip(*boot)]
        return dict(log_loss=round(sum(v[0] for v in x)/len(x),5), brier=round(sum(v[1] for v in x)/len(x),5),
                    ci95_logloss_brier=ci)
    return dict(races=len({r[1] for r in items}), tips=summary(items,0), market=summary(items,1),
                v6_paired_tips=summary(paired,0), v6_paired_market=summary(paired,1),
                frozen_v6=summary(paired,2), market_scores=score(items,3),
                paired_market_scores=score(paired,3), frozen_v6_scores=score(paired,4),
                tipster_probability_scores=None)

def main(feeds, root):
    rejected = Counter()
    tips = collect_tips(feeds, rejected)
    sources = defaultdict(list)
    counts = Counter(k[3] for k in tips)
    dispositions = Counter()
    for day in days(START, END):
        forecasts = assessments(root, day, rejected)
        results = final_fields(root, day, rejected)
        matched = {}
        for k, t in sorted(tips.items()):
            d, venue, race, src, n, name = k
            if d != day:
                continue
            ks = venue_candidates(forecasts, venue, race)
            if not ks:
                dispositions['no_verified_forecast_venue_race'] += 1
                continue
            if len(ks) != 1:
                dispositions['ambiguous_forecast_venue'] += 1
                continue
            rk = ks[0]
            same = [(cutoff, field) for cutoff, field in forecasts[rk] if n in field and field[n][0] == name]
            if not same:
                dispositions['runner_number_name_mismatch'] += 1
                continue
            possible = [(cutoff, field) for cutoff, field in same if t < cutoff]
            if not possible:
                dispositions['tip_not_known_before_price_observation'] += 1
                continue
            cutoff = min(x[0] for x in possible)
            fs = [f for c,f in possible if c == cutoff]
            if any(f != fs[0] for f in fs):
                dispositions['ambiguous_assessment'] += 1
                continue
            # Canonicalize after pre-race matching and before any result check.
            mk = (rk, src, n, name)
            if mk in matched:
                dispositions['duplicate_canonical_tip'] += 1
            if mk not in matched or cutoff < matched[mk][0]:
                matched[mk] = (cutoff,fs[0])
        for (rk,src,n,name),(cutoff,field) in matched.items():
            keys = venue_candidates(results, *rk)
            if len(keys) != 1:
                dispositions['no_unique_certified_final_result'] += 1
                continue
            outcome = results[keys[0]]
            winner, places, nonfinish, scratch = outcome
            if set(field) != set(places) | nonfinish or set(field)&scratch:
                dispositions['final_starter_number_mismatch'] += 1
                continue
            if any(field[num][0] != nm for num,(_,nm) in places.items()):
                dispositions['final_starter_name_mismatch'] += 1
                continue
            vals = field_metrics(field, outcome, n)
            if vals is None:
                dispositions['result_field_gate'] += 1
                continue
            dispositions['settled'] += 1
            sources[src].append((day, (day,*rk), vals))
    assert sum(dispositions.values()) == len(tips), 'candidate accounting mismatch'
    print(json.dumps(dict(status='DESCRIPTIVE_ONLY_NO_ADMISSION', date_range=[str(START),str(END)],
                          source_tip_candidates=dict(counts), diagnostics=dict(rejected), candidate_dispositions=dict(dispositions),
                          sources={s: report(items) for s, items in sorted(sources.items())},
                          source_candidates_not_settled=sorted(set(counts)-set(sources)),
                          historical_2020_23='NOT_VERIFIED', sealed_access=False), sort_keys=True))

def selftest():
    field = {1: ('a', 2.0, .6), 2: ('b', 3.0, .4)}
    result = (1, {1: (1,'a'), 2: (2,'b')}, set(), set())
    v = field_metrics(field, result, 1)
    assert v[0] == (1,.6000000000000001,2.0) or abs(v[0][1]-.6)<1e-8
    assert field_metrics(field, (1,{1:(1,'a')},set(),set()), 1) is None
    assert field_metrics(field, (1,{1:(1,'x'),2:(2,'b')},set(),set()), 1) is None
    assert field_metrics({1:('a',2,None),2:('b',3,None)}, result, 1)[2] is None
    assert summary([('2026-12-17', ('x',1),v)],0)['roi'] == 1.0
    try:
        time('2026-12-17')
    except ValueError:
        pass
    else:
        raise AssertionError('naive time accepted')
    race = dict(field_status='complete',field_source='racing_australia',
                completeness=dict(state='complete_full_field',result_final=True,outcomes_complete=True),
                runners=[dict(number=1,name='A',status='ran',position=1),
                         dict(number=2,name='B',status='ran',position=2),
                         dict(number=3,name='C',status='ran',position=3),
                         dict(number=4,name='D',status='scratched',position=None)],
                placings=[dict(number=1,name='A',position=1)])
    assert certified_result(race) == (1,{1:(1,'a'),2:(2,'b'),3:(3,'c')},set(),{4})
    for bad in [dict(race,field_status='partial'),dict(race,placings=[dict(number=2,name='B',position=1)]),
                dict(race,runners=race['runners'][:2]+[dict(number=3,name='C',status='ran',position=None)]),
                dict(race,runners=race['runners'][:2]+[dict(number=3,name='C',status='ran',position=2,dead_heat=True)])]:
        try:
            certified_result(bad)
        except ValueError:
            pass
        else:
            raise AssertionError('uncertified result accepted')
    assert venue_candidates({('sportsbet cairns',2):1},'cairns',2)==[('sportsbet cairns',2)]
    assert len(venue_candidates({('sportsbet cairns',2):1,('tab cairns',2):1},'cairns',2))==2
    stamp = '2026-12-17T00:00:00+00:00'
    fetched = '2026-12-17T00:01:00+00:00'
    row = dict(source='sen:example',date='2026-12-17',captured_at=stamp,published_at=stamp)
    doc = dict(captured_at=stamp)
    manifest = dict(captured_at=stamp,items=[dict(name='sen-tips',http=200,bytes=10,sha256='a'*64,fetched_at=fetched),
                                              dict(name='irrelevant',http=200,bytes=10,sha256='b'*64,fetched_at='2026-12-17T00:07:00+00:00')])
    assert source_time(row,doc,manifest)==time(fetched)
    rows=[dict(number=1,probability=.6),dict(number=2,probability=.4)]
    model=dict(model_commit=V6_COMMIT,model_version='V6',model_inference=True)
    receipt={'models':{'V6':{'commit':V6_COMMIT,'model_sha256':V6_SHA}}}
    assert pure_field(model,receipt,rows)=={1:.6,2:.4}
    assert pure_field(dict(model, tips_factor={'weight':.1}),receipt,rows)=={}
    assert pure_field(model,{},rows)=={}
    print('synthetic checks passed')

if __name__ == '__main__':
    if sys.argv[1:] == ['--selftest']:
        selftest()
    else:
        main(Path(sys.argv[1]), Path(sys.argv[2]))
