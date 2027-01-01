"""Read-only count: can the stored PuntersEdge horse histories fill the form ledger's 2020-2023 blanks?
Race-day details only. No finishing position, margin or price is read, and runs dated 2024 on are dropped unseen. Prints counts."""
import csv, gzip, json, os
from collections import Counter, defaultdict
from pathlib import Path
from operations.meeting_names import normal
from operations.recovery_check import decryptor
from research.form_blend_dataset import load, horse_name

SAFE = ('date', 'track', 'venue', 'race_number', 'distance_m', 'going', 'going_rating', 'track_condition', 'weight_kg', 'barrier', 'race_class', 'class', 'race_name', 'prize', 'gear', 'gear_changes', 'trial')
decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
horsekeys, runkeys, years, bad = Counter(), Counter(), Counter(), Counter(); filled = defaultdict(Counter); going = {}; mine = {}; horses = set(); later = 0; oldest = Counter(); clash = 0

def runs_of(doc):
    if isinstance(doc, dict):
        for k, v in doc.items():
            if isinstance(v, list) and v and isinstance(v[0], dict) and 'date' in v[0]: yield doc, v
            else: yield from runs_of(v)
    elif isinstance(doc, list):
        for x in doc: yield from runs_of(x)
try:
    for path in sorted(Path('private-pe/pe-backfill/rows').glob('*/*.json.gz.cms')):
        try: doc = load(str(path), decrypt)
        except Exception as e: bad[type(e).__name__] += 1; continue
        for horse, runs in runs_of(doc):
            prof = horse.get('profile') if isinstance(horse.get('profile'), dict) else {}
            name = horse_name(horse.get('name') or horse.get('horse') or horse.get('horse_name') or prof.get('name') or '')
            horses.add(name); horsekeys.update(horse.keys()); horsekeys.update('profile.' + k for k in prof)
            dates = [str(r.get('date'))[:10] for r in runs]
            if dates: oldest[min(dates)[:4]] += 1
            for r, day in zip(runs, dates):
                if day >= '2024' or not day[:2] == '20': later += day >= '2024'; continue
                y = day[:4]; years[y] += 1; runkeys.update(r.keys()); s = {k: r.get(k) for k in SAFE if r.get(k) not in (None, '', [])}
                for k in s: filled[y][k] += 1
                t = normal(s.get('track') or s.get('venue') or ''); g = s.get('going') or s.get('track_condition')
                if s.get('trial'): continue
                if g:
                    key = (day, t); word = str(g).lower().split()[0]; clash += key in going and going[key] != word; going.setdefault(key, word)
                mine[(day, name)] = (bool(s.get('weight_kg')), bool(s.get('barrier')), bool(s.get('race_class') or s.get('class')))
finally:
    cleanup()
print('files unreadable', dict(bad), 'horses', len(horses), 'runs dated 2024 on, dropped', later)
print('horse fields', dict(horsekeys)); print('run field names', sorted(runkeys)); print('oldest run by year', sorted(oldest.items()))
for y in sorted(years): print(y, years[y], {k: round(100 * v / years[y]) for k, v in sorted(filled[y].items())})
print('meetings with a track condition', len(going), 'same-day disagreements', clash, Counter(going.values()).most_common(8))
for y in ('2020', '2021', '2022', '2023'):
    c = Counter(); meets = {}
    with gzip.open(f'private-ops/ledger/history/{y}.csv.gz', 'rt', newline='') as fh:
        for r in csv.DictReader(fh):
            if r['country'] != 'AU': continue
            c['rows'] += 1; k = (r['date'], normal(r['meeting'])); hit = k in going; meets[k] = hit; c['track condition'] += hit
            m = mine.get((r['date'], horse_name(r['horse']))); c['same horse and day'] += bool(m)
            c['weight now'] += bool(r['weight_kg']); c['weight filled'] += bool(r['weight_kg'] or m and m[0]); c['barrier now'] += bool(r['barrier']); c['barrier filled'] += bool(r['barrier'] or m and m[1])
    print('LEDGER', y, c['rows'], {k: round(100 * v / c['rows']) for k, v in c.items() if k != 'rows'}, 'meetings', len(meets), 'with condition', sum(meets.values()), 'examples missing', Counter(k[1] for k, v in meets.items() if not v).most_common(8))
