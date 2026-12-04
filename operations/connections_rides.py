"""Jockey/trainer ride table and V6 connections inputs.

V6 uses each rider's and trainer's prior wins against market expectation
(history_features: jockey_year_residual, jockey_90d_residual,
trainer_year_residual, trainer_90d_residual, jockey_trainer_residual).
Betfair's monthly files carry no riders, so rides are collected from sources
that name the rider for every runner and matched to the Betfair history by
date, track and horse for the outcome and market probability (normalised
BEST_AVAIL_BACK_AT_SCHEDULED_OFF; starting prices are never substituted):

  FormFav results (all runners, rider and trainer; personal use approved by
                   the owner 4 Dec 2026)
  PuntersEdge form cache (each runner's recent runs, rider and trainer)
  RQ form guides (rider per listed start, wrapped surnames rejoined; trainer
                   is not given per start, so unused)

Rides are matched on (date, horse) and those without a Betfair match are left out. Coverage is partial (FormFav
from Nov 2026, PuntersEdge from mid-2025 for horses Monty has looked at,
RQ for horses racing in Queensland), so values are shrunk towards zero by the
frozen formula's sample-size shrinkage.

Build: python -m operations.connections_rides BETFAIR_STORE FORMFAV_DIR RQ_DIR PE_CACHE_DIR OUT|--publish
"""
import csv
import gzip
import io
import json
import math
import os
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from operations import betfair_history_enrichment as bh
from operations.pe_form_enrichment import person
import rq_form
from history_features import residual

TITLES = {'ms', 'mr', 'mrs', 'miss', 'dr'}
FEATURES = ('jockey_year_residual', 'jockey_90d_residual', 'trainer_year_residual', 'trainer_90d_residual',
            'jockey_trainer_residual')
HEADER = ['ordinal', 'jockey', 'trainer', 'y', 'mp']
STORE_PATH = 'connections/rides.csv.gz'


def key(name):
    """Order-insensitive person key without titles; '' when unknown."""
    p = person(name)
    return ' '.join(t for t in p.split() if t not in TITLES)


def formfav_rides(root):
    for path in sorted(Path(root).glob('**/results/*.json.gz')):
        d = json.loads(gzip.decompress(path.read_bytes()))
        if d.get('resultStatus') != 'final' or d.get('abandoned'):
            continue
        for p in d.get('placings') or []:
            if not p.get('scratched'):
                yield d['date'], d['track'], p.get('name', ''), p.get('jockey'), p.get('trainer')


def pe_rides(root):
    for path in sorted(Path(root).glob('**/*.json')):
        try:
            form = json.loads(path.read_bytes())
        except ValueError:
            continue
        for runner in form.get('runners') or []:
            for r in runner.get('runs') or []:
                if r.get('status') == 'ran' and r.get('date'):
                    yield r['date'], r.get('venue') or '', runner.get('name', ''), r.get('jockey'), r.get('trainer')


RQ_RIDER = re.compile(r'\(Race\s*\d+\)\s+(?:\d+(?:\.\d+)?\s+)?(.+?)\s+\(\d+\)\s')


def rq_rides(root):
    """Rider per listed start from RQ guides (pdftotext layout); wrapped names are skipped."""
    for path in sorted(Path(root).glob('rq/form/*/*.txt.gz')):
        text = gzip.decompress(path.read_bytes()).decode('utf-8', 'replace')
        if not rq_form.is_race_meeting(text):
            continue
        horse = None
        lines = text.splitlines()
        for i, line in enumerate(lines):
            head = rq_form.RUNNER.match(line)
            if head:
                horse = head.group(2).strip()
                continue
            start = rq_form.START.match(line)
            if not (horse and start) or line.lstrip().startswith('Trial'):
                continue
            finish, field, venue, distance, going, d, m, y, rest = start.groups()
            rider = RQ_RIDER.search(line)
            if rider:
                name = rider.group(1).strip()
                following = lines[i + 1].strip() if i + 1 < len(lines) else ''
                # Long names wrap: the surname sits alone on the next line.
                if len([t for t in name.split() if t.lower().strip('.') not in TITLES]) == 1 and re.fullmatch(r"[A-Z][A-Za-z'\-]+(?: [A-Z][A-Za-z'\-]+)?", following):
                    name = name + ' ' + following
                yield date(int(y), int(m), int(d)).isoformat(), venue, horse, name, None


def build(store, sources):
    """store: Betfair history {horse: events}. sources: iterables of (date, track, horse, jockey, trainer).

    A horse runs at most once a day, so rides are matched to Betfair on (date, horse); the track is not
    needed (RQ guides abbreviate venues). The first source to supply a ride wins.
    """
    index = {(o, horse): (y, mp) for horse, events in store.items() for o, _, _, y, mp in events}
    rides, seen = [], set()
    for source in sources:
        for day, _track, horse, jockey, trainer in source:
            try:
                o = date.fromisoformat(day).toordinal()
            except (TypeError, ValueError):
                continue
            h = rq_form.fold(horse)
            hit = index.get((o, h))
            if hit is None or (o, h) in seen:
                continue
            seen.add((o, h))
            rides.append((o, key(jockey), key(trainer), hit[0], hit[1]))
    rides.sort()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(HEADER)
    w.writerows(rides)
    return gzip.compress(out.getvalue().encode(), mtime=0), len(rides)


def load(raw):
    jockey, trainer, pair = defaultdict(list), defaultdict(list), defaultdict(list)
    reader = csv.reader(io.StringIO(gzip.decompress(raw).decode()))
    if next(reader) != HEADER:
        raise ValueError('Unexpected ride table header')
    for o, j, t, y, mp in reader:
        e = (int(o), int(y), float(mp))
        if j:
            jockey[j].append(e)
        if t:
            trainer[t].append(e)
        if j and t:
            pair[(j, t)].append(e)
    return dict(jockey=jockey, trainer=trainer, pair=pair)


def features(day, table, jockey_name, trainer_name):
    ordinal = (day if isinstance(day, date) else date.fromisoformat(str(day))).toordinal()
    j, t, out = key(jockey_name), key(trainer_name), {}
    prior = lambda events: [e for e in events if e[0] < ordinal]
    if j:
        out['jockey_year_residual'] = residual(prior(table['jockey'].get(j, [])), ordinal, 365, 20)
        out['jockey_90d_residual'] = residual(prior(table['jockey'].get(j, [])), ordinal, 90, 20)
    if t:
        out['trainer_year_residual'] = residual(prior(table['trainer'].get(t, [])), ordinal, 365, 20)
        out['trainer_90d_residual'] = residual(prior(table['trainer'].get(t, [])), ordinal, 90, 20)
    if j and t:
        out['jockey_trainer_residual'] = residual(prior(table['pair'].get((j, t), [])), ordinal, 365, 10)
    return out


def enrich(snapshot, day, *, table=None):
    """Fill missing connections inputs from today's rider/trainer. Opt-in MONTY_CONNECTIONS=on. Never raises."""
    audit = dict(status='DISABLED', features_added=0, runners_with_rider=0)
    if os.environ.get('MONTY_CONNECTIONS', '').lower() != 'on' and table is None:
        return audit
    try:
        if table is None:
            with open(os.environ['MONTY_CONNECTIONS_PATH'], 'rb') as handle:
                table = load(handle.read())
        for row in snapshot.get('runners', []):
            jockey = row.get('_jockey') or row.get('_pe_jockey')
            trainer = row.get('_trainer') or row.get('_pe_trainer')
            if not (jockey or trainer):
                continue
            audit['runners_with_rider'] += 1
            for name, value in features(day, table, jockey, trainer).items():
                current = row.get(name)
                if isinstance(current, (int, float)) and math.isfinite(current):
                    continue
                row[name] = value
                audit['features_added'] += 1
        audit['status'] = 'ENRICHED'
    except Exception as error:  # Never block selections.
        audit.update(status='CONNECTIONS_UNAVAILABLE', reason=type(error).__name__)
    return audit


def main(argv=None):
    import sys
    store_path, ff, rq, pe, out = (argv or sys.argv[1:])[:5]
    store = bh.load_store(Path(store_path).read_bytes())
    sources = [formfav_rides(ff), pe_rides(pe), rq_rides(rq)]
    raw, n = build(store, sources)
    info = dict(rides=n, bytes=len(raw))
    if out == '--publish':
        from operations.acquire_betfair_monthly import commit_branch
        commit_branch({STORE_PATH: raw, 'connections/rides.json': json.dumps(info, indent=1).encode()},
                      'Connections ride table for V6 inputs [skip ci]', os.environ['MONTY_PRIVATE_RESULTS_TOKEN'])
    else:
        Path(out).write_bytes(raw)
    print(json.dumps(info))


if __name__ == '__main__':
    main()
