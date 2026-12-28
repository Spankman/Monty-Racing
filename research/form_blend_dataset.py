"""Form-blend dataset builder (pre-registration research/FORM_BLEND_PREREG_20261215.md, chunk 1).

Joins the Betfair ANZ thoroughbred monthly files (prices, distance, results for every runner) to the encrypted Krok
results archive (jockey, trainer, weight, margin, going, barrier) and replays every day in date order. Every feature
on a row is built only from races on EARLIER local dates; a day's results update the histories after all of that
day's rows are written. Nothing is fitted here: the builder emits counts, and empirical-Bayes shrinkage is fitted on
the 2020 burn-in rows by the fitting stage.

Output: one encrypted CSV per year (`form-blend/<run>/rows-<year>.csv.gz.cms`). The log carries counts, fill rates and
SHA-256 only, never provider content and never an outcome rate (the holdout stays unopened).

Builder interpretations, fixed before any outcome is read (recorded in the PR):
* horse = normalised name + racing country (AU/NZ); a horse key seen in two races on one date is missing that date;
* spell = a gap of 90 days or more; prep run 1 = first-up, 2 = second-up, 3 = third-up;
* scratched = Betfair WIN_RESULT 'REMOVED' (dropped before admission checks);
* class move is not built: race_class is free text and <10% filled from 2024 (prereg §4 "where class is present").
"""
import argparse
import csv
import datetime as dt
import glob
import gzip
import hashlib
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict, deque

from operations.meeting_names import course_venue, normal, same_meeting

AU = {'QLD', 'NSW', 'VIC', 'SA', 'WA', 'TAS', 'NT', 'ACT'}
TB_KINDS = {'t', 'thoroughbred', 'gallops', 'r', 'horse'}
SPELL_DAYS = 90
SPLITS = (('burnin', '2020-01-01', '2020-12-31'), ('development', '2021-01-01', '2023-12-31'),
          ('holdout', '2024-01-01', '2026-10-31'), ('excluded', '2026-11-01', '2026-12-15'))

COLUMNS = ['split', 'date', 'market_id', 'track', 'state', 'country', 'race_no', 'distance', 'field_size',
           'market_pct', 'tab', 'back', 'market_prob', 'y', 'placed',
           'h_starts', 'h_wins', 'h_places', 'dist_starts', 'dist_wins', 'dist_places',
           'trk_starts', 'trk_wins', 'trk_places', 'days_since', 'prep_run',
           'l3_n', 'l3_wins', 'l3_places', 'l3_unplaced', 'l3_margin_n', 'l3_margin_mean',
           'weight', 'weight_rel', 'j_rides', 'j_wins', 't_runs', 't_wins', 'jt_runs', 'jt_wins',
           'j15_rides', 'j15_wins', 't15_runs', 't15_wins', 'going', 'barrier', 'horse_missing']


def split_of(day):
    for name, a, b in SPLITS:
        if a <= day <= b:
            return name
    return None


def horse_name(text):
    text = re.sub(r'^\s*\d+\.\s*', '', str(text or ''))        # Betfair "3. Name"
    text = re.sub(r'\((aus|nz|ire|gb|fr|usa|jpn|ger|arg|chi|saf)\)', ' ', text, flags=re.I)
    return normal(text)


def num(v):
    try:
        x = float(re.sub(r'[^0-9.\-]', '', str(v)))
        return x if x == x else None
    except (TypeError, ValueError):
        return None


def iso(text):
    t = str(text or '').strip()
    if re.match(r'^\d{4}-\d{2}-\d{2}', t):
        return t[:10]
    m = re.match(r'^(\d{1,2})/(\d{1,2})/(\d{4})', t)
    return f'{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}' if m else None


def pct(x):
    """Betfair publishes the book as a fraction (1.08) in some files and a percentage (108) in others."""
    return None if x is None else round(x * 100, 3) if x < 5 else x


def ordinal(day):
    return dt.date.fromisoformat(day).toordinal()


# ---------------------------------------------------------------- inputs

def betfair_month(path, *, allow_date=None):
    """{day: {market_id: race}} from one monthly file. Pre-off fields plus the official result."""
    days = defaultdict(dict)
    with gzip.open(path, 'rt', newline='') as fh:
        for row in csv.DictReader(fh):
            if row.get('RACING_TYPE') not in (None, '', 'Thoroughbred'):
                continue
            day = iso(row.get('LOCAL_MEETING_DATE'))
            if not day or (allow_date is not None and not allow_date(day)):
                continue
            mid = str(row['WIN_MARKET_ID'])
            race = days[day].setdefault(mid, dict(
                market_id=mid, date=day, track=row['TRACK'], state=str(row.get('STATE_CODE') or '').upper(),
                race_no=str(row['RACE_NO']).split('.')[0], distance=num(row.get('DISTANCE')),
                market_pct=pct(num(row.get('BACK_MARKET_PERCENTAGE_AT_SCHEDULED_OFF'))),
                scheduled=row.get('SCHEDULED_RACE_TIME') or '', runners=[]))
            race['runners'].append(dict(
                tab=str(row.get('TAB_NUMBER') or '').split('.')[0], name=horse_name(row.get('SELECTION_NAME')),
                **({'display_name': re.sub(r'^\s*\d+\.\s*', '', row.get('SELECTION_NAME') or '')}
                   if allow_date is not None else {}),
                back=num(row.get('BEST_AVAIL_BACK_AT_SCHEDULED_OFF')), result=str(row.get('WIN_RESULT') or '').upper(),
                place=str(row.get('PLACE_RESULT') or '').upper()))
    return days


def load(path, decrypt):
    raw = open(path, 'rb').read()
    if path.endswith('.cms'):
        raw = decrypt(raw)
    if '.gz' in path:
        raw = gzip.decompress(raw)
    return json.loads(raw)


class Krok:
    """Krok results by local race date, loading the folders for that day and the day before/after on demand."""

    def __init__(self, root, decrypt):
        self.root, self.decrypt, self.cache, self.stats = root, decrypt, {}, Counter()

    def folder(self, day):
        if day not in self.cache:
            races = {}
            for path in sorted(glob.glob(f'{self.root}/{day}/results*')):
                try:
                    doc = load(path, self.decrypt)
                except Exception:
                    self.stats['unreadable_files'] += 1
                    continue
                for race in doc.get('data') or []:
                    if str(race.get('race_type') or '').lower() in TB_KINDS and race.get('id') not in races:
                        races[race.get('id')] = race
            self.cache[day] = list(races.values())
            for old in sorted(self.cache)[:-4]:
                del self.cache[old]
        return self.cache[day]

    def day(self, day):
        o = dt.date.fromisoformat(day)
        out = defaultdict(list)
        for d in (o - dt.timedelta(days=1), o, o + dt.timedelta(days=1)):
            for race in self.folder(d.isoformat()):
                if str(race.get('local_date') or race.get('date') or '')[:10] == day:
                    out[normal(race.get('track'))].append(race)
        return out


def krok_race(index, track, race_no):
    t = normal(track)
    keys = [t] if t in index else [k for k in index if same_meeting(t, k)
                                   or (course_venue(k) and course_venue(k) == (course_venue(t) or t))]
    hits = [r for k in keys for r in index[k] if str(r.get('race_no')) == race_no]
    return hits[0] if len(hits) == 1 else None


# ---------------------------------------------------------------- histories

class Rolling:
    """Per-entity (date_ordinal, won) within a trailing window of days."""

    def __init__(self, days):
        self.days, self.q = days, defaultdict(deque)

    def at(self, who, today):
        if not who:
            return None, None
        q = self.q.get(who)
        if q is None:
            return 0, 0
        while q and q[0][0] < today - self.days:
            q.popleft()
        return len(q), sum(w for _, w in q)

    def add(self, who, today, won):
        if who:
            self.q[who].append((today, won))


def horse_features(starts, today, track, distance):
    """starts: earlier (ordinal, track, distance, win, place, margin) oldest first."""
    f = dict(h_starts=len(starts), h_wins=sum(s[3] for s in starts), h_places=sum(s[4] for s in starts))
    near = [s for s in starts if distance and s[2] and abs(s[2] - distance) <= 0.10 * distance]
    f.update(dist_starts=len(near), dist_wins=sum(s[3] for s in near), dist_places=sum(s[4] for s in near))
    here = [s for s in starts if s[1] == track]
    f.update(trk_starts=len(here), trk_wins=sum(s[3] for s in here), trk_places=sum(s[4] for s in here))
    if starts:
        f['days_since'] = today - starts[-1][0]
        run, prev = 1, today
        for s in reversed(starts):
            if prev - s[0] >= SPELL_DAYS:
                break
            run, prev = run + 1, s[0]
        f['prep_run'] = run
    else:
        f['days_since'], f['prep_run'] = None, 1
    last = starts[-3:]
    margins = [s[5] for s in last if s[5] is not None]
    f.update(l3_n=len(last), l3_wins=sum(s[3] for s in last), l3_places=sum(s[4] for s in last),
             l3_unplaced=sum(1 - s[4] for s in last), l3_margin_n=len(margins),
             l3_margin_mean=round(sum(margins) / len(margins), 3) if margins else None)
    return f


def priors_2015(root, decrypt):
    """Jockey and trainer long-run counts from 2015 Krok (complete fields), flagged by their column names."""
    j, t = Counter(), Counter()
    jw, tw = Counter(), Counter()
    for folder in sorted(glob.glob(f'{root}/2015-*')):
        seen = set()
        for path in sorted(glob.glob(f'{folder}/results*')):
            try:
                doc = load(path, decrypt)
            except Exception:
                continue
            for race in doc.get('data') or []:
                if race.get('id') in seen or str(race.get('race_type') or '').lower() not in TB_KINDS:
                    continue
                seen.add(race.get('id'))
                for r in race.get('runners') or []:
                    if r.get('is_scratched'):
                        continue
                    won = int(r.get('finish_position') == 1)
                    for c, cw, who in ((j, jw, normal(r.get('jockey'))), (t, tw, normal(r.get('trainer')))):
                        if who:
                            c[who] += 1
                            cw[who] += won
    return (j, jw), (t, tw)


# ---------------------------------------------------------------- replay

def admit(race, kr, stats):
    """Prereg §2. Returns (runners, krok-by-tab) or None, counting the first failing reason."""
    country = 'NZ' if race['state'] == 'NZ' else 'AU' if race['state'] in AU else None
    live = [r for r in race['runners'] if r['result'] != 'REMOVED']
    reason = None
    if country is None:
        reason = 'not_au_nz'
    elif len(live) < 2 or any(not r['back'] or r['back'] <= 1 for r in live):
        reason = 'incomplete_prices'
    elif race['market_pct'] is None or not 100 <= race['market_pct'] <= 125:
        reason = 'market_pct_outside_100_125'
    elif any(r['result'] not in ('WINNER', 'LOSER') for r in live) or sum(r['result'] == 'WINNER' for r in live) != 1:
        reason = 'not_one_winner'
    elif kr is None:
        reason = 'no_krok_race'
    by_tab = {}
    if kr is not None:
        for r in kr.get('runners') or []:
            if not r.get('is_scratched') and r.get('tab_number') is not None:
                by_tab[str(r['tab_number'])] = r
    if reason is None:
        matched = sum(1 for r in live if r['tab'] in by_tab and horse_name(by_tab[r['tab']].get('name')) == r['name'])
        if matched < 0.8 * len(live):
            reason = 'krok_match_below_80pct'
    stats[reason or 'admitted'] += 1
    return (live, country, by_tab) if reason is None else (None, country, by_tab)


def replay(bf_dir, krok, priors=None, end='2026-12-15'):
    """Yields output rows in date order and returns stats via the `stats` attribute of the generator owner."""
    (j15, j15w), (t15, t15w) = priors or ((Counter(), Counter()), (Counter(), Counter()))
    horses = defaultdict(list)
    jockeys, trainers, pairs = Rolling(365), Rolling(365), Rolling(730)
    stats = Counter()
    months = sorted(glob.glob(os.path.join(bf_dir, 'ANZ_Thoroughbreds_*.csv.gz')))
    for path in months:
        days = betfair_month(path)
        for day in sorted(days):
            if day < SPLITS[0][1] or day > end:
                continue
            today, split, index = ordinal(day), split_of(day), krok.day(day)
            races = sorted(days[day].values(), key=lambda r: (r['scheduled'], r['market_id']))
            counts = Counter()
            for race in races:
                country = 'NZ' if race['state'] == 'NZ' else 'AU'
                for r in race['runners']:
                    if r['result'] != 'REMOVED' and r['name']:
                        counts[(r['name'], country)] += 1
            updates = []
            for race in races:
                kr = krok_race(index, race['track'], race['race_no'])
                live, country, by_tab = admit(race, kr, stats)
                track = normal(race['track'])
                if live:
                    total = sum(1 / r['back'] for r in live)
                    weights = [num(by_tab.get(r['tab'], {}).get('weight')) for r in live]
                    known = [w for w in weights if w]
                    mean_w = sum(known) / len(known) if known else None
                    for r, w in zip(live, weights):
                        k = by_tab.get(r['tab'], {})
                        key = (r['name'], country)
                        clash = counts[key] > 1 or not r['name']
                        jk, tr = normal(k.get('jockey')), normal(k.get('trainer'))
                        row = dict(split=split, date=day, market_id=race['market_id'], track=race['track'],
                                   state=race['state'], country=country, race_no=race['race_no'],
                                   distance=race['distance'], field_size=len(live), market_pct=race['market_pct'],
                                   tab=r['tab'], back=r['back'], market_prob=round((1 / r['back']) / total, 6),
                                   y=int(r['result'] == 'WINNER'), placed=int(r['place'] == 'WINNER'),
                                   weight=w, weight_rel=round(w - mean_w, 2) if w and mean_w else None,
                                   going=normal(kr.get('going')) or None, barrier=num(k.get('barrier')),
                                   horse_missing=int(clash))
                        if not clash:
                            row.update(horse_features(horses[key], today, track, race['distance']))
                        row['j_rides'], row['j_wins'] = jockeys.at(jk, today)
                        row['t_runs'], row['t_wins'] = trainers.at(tr, today)
                        row['jt_runs'], row['jt_wins'] = pairs.at(jk and tr and (jk, tr), today)
                        row.update(j15_rides=j15.get(jk, 0) if jk else None, j15_wins=j15w.get(jk, 0) if jk else None,
                                   t15_runs=t15.get(tr, 0) if tr else None, t15_wins=t15w.get(tr, 0) if tr else None)
                        stats[f'rows_{split}'] += 1
                        yield row
                # Histories: every resulted Betfair runner (admitted or not); jockey/trainer only where Krok matched.
                if race['state'] not in AU | {'NZ'}:
                    continue
                rc = 'NZ' if race['state'] == 'NZ' else 'AU'
                for r in race['runners']:
                    if r['result'] not in ('WINNER', 'LOSER') or not r['name']:
                        continue
                    k = by_tab.get(r['tab']) if by_tab and horse_name(by_tab.get(r['tab'], {}).get('name')) == r['name'] else None
                    won, placed = int(r['result'] == 'WINNER'), int(r['place'] == 'WINNER')
                    margin = 0.0 if won else (num(k.get('margin')) if k else None)
                    updates.append((r['name'], rc, track, race['distance'], won, placed, margin,
                                    normal(k.get('jockey')) if k else '', normal(k.get('trainer')) if k else ''))
            for name, country, track, distance, won, placed, margin, jk, tr in updates:
                if counts[(name, country)] <= 1:
                    horses[(name, country)].append((today, track, distance, won, placed, margin))
                jockeys.add(jk, today, won)
                trainers.add(tr, today, won)
                pairs.add(jk and tr and (jk, tr), today, won)
    replay.stats = stats


def fill_report(rows_by_year):
    """Counts and fill rates per year (no outcome columns)."""
    out = {}
    for year, rows in sorted(rows_by_year.items()):
        n = len(rows)
        races = len({r['market_id'] for r in rows})
        fill = {c: round(sum(r.get(c) is not None for r in rows) / n, 3) for c in
                ('h_starts', 'dist_starts', 'days_since', 'l3_margin_mean', 'weight_rel', 'j_rides', 't_runs',
                 'j15_rides', 'going', 'barrier')} if n else {}
        out[year] = dict(races=races, rows=n, horse_missing=sum(r['horse_missing'] for r in rows), fill=fill)
    return out


def to_csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, extrasaction='ignore', lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k: ('' if r.get(k) is None else r.get(k)) for k in COLUMNS})
    return buf.getvalue().encode()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--krok', required=True)
    ap.add_argument('--betfair-dir', required=True)
    ap.add_argument('--end', default='2026-12-15')
    ap.add_argument('--no-store', action='store_true')
    a = ap.parse_args(argv)
    from operations.recovery_check import decryptor
    decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    try:
        krok = Krok(a.krok, decrypt)
        by_year = defaultdict(list)
        for row in replay(a.betfair_dir, krok, priors_2015(a.krok, decrypt), end=a.end):
            by_year[row['date'][:4]].append(row)
        summary = dict(admission=dict(replay.stats), krok=dict(krok.stats), years=fill_report(by_year), files={})
        files = {}
        run = os.environ.get('GITHUB_RUN_ID', 'local')
        for year, rows in sorted(by_year.items()):
            body = gzip.compress(to_csv(rows), mtime=0)
            summary['files'][year] = dict(rows=len(rows), plaintext_sha256=hashlib.sha256(body).hexdigest())
            if not a.no_store:
                from operations.quote_archive import encrypt
                files[f'form-blend/{run}/rows-{year}.csv.gz.cms'] = encrypt(body)
        if files:
            from operations.private_delivery import Sink
            summary['stored'] = Sink(branch='pe-backfill').commit(
                files, message=f'Form-blend dataset run {run} (encrypted) [skip ci]', retries=3)
        print(json.dumps(summary, indent=1, sort_keys=True))
    finally:
        cleanup()


if __name__ == '__main__':
    sys.exit(main())
