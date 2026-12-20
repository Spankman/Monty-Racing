"""Isolated archive side. Only aggregate counts leave this process."""
from collections import Counter, defaultdict
from datetime import date, timedelta, datetime
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess

from research.form_blend_dataset import AU, TB_KINDS, iso, horse_name, normal, krok_race
from research.astra_inventory import digest
from research.astra_evidence import official_status, terms_schema, field_difference
from operations.recovery_check import decryptor

ROOT = Path(__file__).resolve().parent
YEARS = (2020, 2021, 2022)


def inventory(root, spec):
    """Check pins and all literal paths before any source payload read."""
    for folder, source in [('kr','krok-research'),('bf','betfair-research')]:
        head = subprocess.check_output(['git','-C',str(root/folder),'rev-parse','HEAD'],text=True).strip()
        if head != spec['source_refs'][source]:
            raise ValueError('source revision')
    jobs = []
    for y in YEARS:
        start = date(y,1,1)
        days = [start+timedelta(days=n) for n in range((date(y+1,1,1)-start).days)]
        csvs = [f'betfair/ANZ_Thoroughbreds_{y}_{m:02}.csv.gz' for m in range(1,13)]
        results = [f'krok/{d}/results.json.gz.cms' for d in days]
        ref = spec['years'][str(y)]
        if digest(csvs+results) != ref['paths_sha256']:
            raise ValueError('calendar')
        hashes = []
        for m, path in enumerate(csvs,1):
            manifest = root/'bf'/f'betfair/manifest/{y}-{m:02}.json'
            if manifest.resolve()!=manifest:
                raise ValueError('manifest path')
            doc = json.loads(manifest.read_bytes())
            hashes.append(f'{y}_{m:02} '+doc['sha256'])
            jobs.append((y,m,root/'bf'/path,doc,[d for d in days if d.month==m]))
        if digest(hashes) != ref['source_csv_hashes_sha256']:
            raise ValueError('csv manifest')
        for path in ([root/'bf'/x for x in csvs]+[root/'kr'/x for x in results]):
            if not path.is_file() or path.resolve()!=path:
                raise ValueError('source file')
    return jobs


def number(x):
    s = str(x).strip()
    if re.fullmatch(r'[1-9][0-9]*(?:\.0+)?',s):
        return int(s.split('.')[0])
    return None


def ident(x):
    return str(x).strip() if type(x) in (int,str) and str(x).strip() not in ('','0') else ''


def name(x):
    raw = str(x or '')
    suffix = re.search(r'\(([A-Za-z]{2,3})\)\s*$',raw)
    return horse_name(raw), suffix[1].upper() if suffix else ''


def market_row(row):
    # A single equality test, never pass the source cell, winner or any price.
    return (number(row.get('TAB_NUMBER')),name(row.get('SELECTION_NAME')),
            (str(row.get('WIN_RESULT')).strip().upper() == 'REMOVED'
             if str(row.get('WIN_RESULT') or '').strip() else None),
            ident(row.get('SELECTION_ID')))


def markets(rows,year,month):
    out = defaultdict(lambda:defaultdict(list))
    for r in rows:
        day = iso(r.get('LOCAL_MEETING_DATE'))
        if not day or day[:7]!=f'{year}-{month:02}':
            raise ValueError('off partition')
        if r.get('STATE_CODE','').upper() not in AU or r.get('RACING_TYPE') not in (None,'','Thoroughbred'):
            continue
        k = (ident(r.get('WIN_MARKET_ID')),normal(r.get('TRACK')),number(r.get('RACE_NO')))
        out[day][k].append(market_row(r))
    return out


def active_rows(rows):
    active = {}
    for r in rows:
        flag = r.get('is_scratched')
        if type(flag) is int and flag in (0,1):
            flag = bool(flag)
        if type(flag) is not bool:
            return None
        if flag:
            continue
        tab = number(r.get('tab_number'))
        if not tab or tab in active:
            return None
        active[tab] = r
    return active


def roster(key, members, race, meetings):
    mid,track,no = key
    if not mid or not track or not no or not race or not ident(race.get('id')):
        return 'race_identity', []
    if any(x[2] is None for x in members):
        return 'removal_unknown', []
    active = active_rows(race.get('runners') or [])
    if active is None:
        return 'scratch_or_number', []
    if len({x[0] for x in members})!=len(members) or any(not x[0] for x in members):
        return 'duplicate_or_missing_tab', []
    live = [(tab,nm,sid) for tab,nm,removed,sid in members if not removed]
    if (len(live)<2 or len(live)!=len(active) or len({t for t,_,_ in live})!=len(live)
            or set(active)!={t for t,_,_ in live}):
        return 'field_mismatch', []
    selected = []
    for tab,(nm,origin),sid in live:
        k = active[tab]
        other,country = name(k.get('name'))
        if not nm or nm!=other or (origin and country and origin!=country):
            return 'runner_identity', []
        selected.append(dict(tab=tab,name=nm,horse=ident(k.get('horse_id')),selection=sid,origin=origin or country,trainer=k.get('trainer') if isinstance(k.get('trainer'),str) else ''))
    if len({x['name'] for x in selected})!=len(live):
        return 'runner_identity', []
    # Only explicit, independently dated declarations. No inferred field from finishes.
    candidates = meetings.get(ident(race['id']),[])
    if len(candidates)==1:
        declared = candidates[0]
        try:
            at = datetime.fromisoformat(declared['declared_at'])
            jump = datetime.fromisoformat(declared['scheduled_start'])
            before = (at.tzinfo and jump.tzinfo and at<jump and str(jump.date())==str(race.get('local_date') or race.get('date'))[:10]
                      and number(declared.get('number') or declared.get('race_no'))==no)
        except (ValueError,KeyError,TypeError):
            before = False
        field = active_rows(declared.get('runners') or [])
        if before and field and field.keys()==active.keys() and all(
                ident(field[t].get('horse_id')) and field[t]['horse_id']==active[t].get('horse_id')
                and name(field[t].get('name'))==name(active[t].get('name')) for t in field):
            for a in selected:
                row = field[a['tab']]
                a['history_count'] = row.get('starts_365d') if type(row.get('starts_365d')) is int else None
            return 'declared', sorted(selected,key=lambda a:a['tab'])
    return 'final_only', sorted(selected,key=lambda a:a['tab'])


def previous(race,day,cutoff):
    """Never invoke for the current day. Strip all fields except verified prior evidence."""
    if not date(2020,1,1)<=day<cutoff<date(2023,1,1):
        raise ValueError('prior scope')
    original = race.get('runners') or []
    rows = active_rows(original)
    if not rows:
        return None
    official = (official_status(race)
                and not any(x.get('is_scratched') and (x.get('finish_position') is not None
                            or x.get('completed') is True or x.get('placed') is True) for x in original))
    result = []
    for tab,x in rows.items():
        pos = number(x.get('finish_position'))
        result.append(dict(id=ident(x.get('horse_id')),name=name(x.get('name'))[0],origin=name(x.get('name'))[1],tab=tab,
                           rank=pos,completed=x.get('completed',pos is not None and official) is True,
                           placed=x.get('placed') if type(x.get('placed')) is bool else None,
                           heat=ident(x.get('dead_heat_group')) or None))
    return dict(day=str(day),race_id=ident(race.get('id')),official=official,rows=result,
                place_terms=race.get('paid_places')==3 and race.get('places_verified') is True)


def read_day(root,d,decrypt,stats):
    if d.year not in YEARS:
        raise ValueError('year')
    folder = root/'kr'/'krok'/str(d)
    hashes = defaultdict(set)
    for path in folder.glob('manifest-*.json'):
        if path.resolve()!=path: raise ValueError('manifest')
        doc = json.loads(path.read_bytes())
        if doc.get('date')==str(d):
            for item in doc.get('items',[]):
                if 'sha256' in item:
                    hashes[item['name']].add(item['sha256'])
    def read(kind):
        file = folder/(kind+'.json.gz.cms')
        if kind=='meetings' and not file.exists():
            return []
        if file.resolve()!=file:
            raise ValueError('path')
        raw = gzip.decompress(decrypt(file.read_bytes()))
        if hashlib.sha256(raw).hexdigest() not in hashes[kind]:
            raise ValueError('krok digest')
        return json.loads(raw).get('data') or []
    stats['field_form_manifest_entries'] += sum(k.startswith('form/') for k in hashes)
    return read('results'),read('meetings')


def verified_month(raw, meta, year, month, stats):
    """Mirror operations/acquire_betfair_monthly.py. Manifest rows count LF bytes."""
    if year not in YEARS or month not in range(1,13):
        raise ValueError('off partition')
    if hashlib.sha256(raw).hexdigest()!=meta['sha256']:
        raise ValueError('csv digest')
    if type(meta.get('bytes')) is not int or len(raw)!=meta['bytes']:
        raise ValueError('csv bytes')
    expected = meta.get('rows')
    if type(expected) is not int or expected<=0:
        raise ValueError('csv manifest')
    lf = raw.count(b'\n')
    if lf!=expected:
        raise ValueError(f'row count {year}-{month:02} expected={expected} observed={lf}')
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''), strict=True)
    required = {'WIN_RESULT','WIN_MARKET_ID','LOCAL_MEETING_DATE','TRACK','RACE_NO',
                'STATE_CODE','SELECTION_NAME','TAB_NUMBER'}
    columns = reader.fieldnames or []
    if not required<=set(columns) or len(set(columns))!=len(columns):
        raise ValueError('input schema')
    terms_schema(columns,stats)
    for col in ('SELECTION_ID','WIN_SELECTION_ID','RUNNER_ID','PLACE_RESULT','PLACE_MARKET_ID',
                'NUMBER_OF_PLACES','PLACE_TERMS','NUM_PLACES','PLACES_PAID','NUMBER_OF_WINNERS'):
        stats['months_with_'+col] += int(col in columns)
    records = 0
    def checked():
        nonlocal records
        for row in reader:
            if None in row or None in row.values():
                raise ValueError('csv width')
            records += 1
            yield row
    try:
        data = markets(checked(),year,month)
    except csv.Error:
        raise ValueError('csv syntax') from None
    if not records:
        raise ValueError('empty csv')
    stats['verified_months'] += 1
    stats['manifest_lf_bytes'] += lf
    stats['parsed_anz_records'] += records
    stats[f'{year}_parsed_anz_records'] += records
    return data


def extract(root,output,recovery=None):
    jobs = inventory(root,json.loads((ROOT/'ASTRA_GATE_20261220.json').read_text()))
    decrypt,cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'],os.environ['MONTY_RECOVERY_PASSPHRASE'])
    from research.astra_roster import Gate
    from research.astra_final import Final, inspect_field
    final = Final()
    shadow = Final() if recovery else None
    gate = Gate()
    cache = {}
    try:
        for y,m,path,meta,days in jobs:
            raw = gzip.decompress(path.read_bytes())
            data = verified_month(raw,meta,y,m,gate.sources)
            for day in days:
                index,meetings = defaultdict(list),defaultdict(list)
                alternative=set()
                diag=final.schema[str(day.year)]
                for offset in (-1,0,1):
                    d = day+timedelta(days=offset)
                    if d.year not in YEARS:
                        continue
                    if d not in cache:
                        cache[d]=read_day(root,d,decrypt,gate.sources)
                    races,decl = cache[d]
                    for race in races:
                        if (str(race.get('local_date') or race.get('date'))[:10]==str(day)
                                and str(race.get('race_type')).lower() in TB_KINDS):
                            index[normal(race.get('track'))].append(race)
                    if d==day:
                        diag['meeting_docs']+=len(decl)
                        for meeting in decl:
                            for candidate in meeting.get('races') or []:
                                diag['meeting_races']+=1
                                diag['meeting_runner_lists']+=int(bool(candidate.get('runners')))
                                diag['meeting_start_lists']+=int(bool(candidate.get('starters')))
                                diag['meeting_declaration_times']+=int(bool(candidate.get('declared_at')))
                                venue=normal(meeting.get('venue') or meeting.get('track') or '')
                                num=number(candidate.get('number') or candidate.get('race_no'))
                                if venue and num:
                                    alternative.add((venue,num))
                            if meeting.get('country')=='AU' and meeting.get('type') in ('T',None):
                                for r in meeting.get('races',[]):
                                    meetings[ident(r.get('id') or r.get('race_id'))].append(r)
                cache.pop(day-timedelta(days=1),None)
                # Check all same-day Krok records, even when a competing race
                # does not appear on the Betfair card. No target results queried.
                race_ids=Counter()
                active_names=Counter()
                for group in index.values():
                    for card in group:
                        race_ids[ident(card.get('id'))]+=1
                        for entrant in card.get('runners') or []:
                            if entrant.get('is_scratched') not in (True,1):
                                active_names[name(entrant.get('name'))[0]]+=1
                fields = []
                linked = set()
                for key,group in data.get(str(day),{}).items():
                    race = krok_race(index,key[1],str(key[2])) or {}
                    status, horses = roster(key,group,race,meetings)
                    inspect_field(final.schema,day,group,race,status)
                    if status=='field_mismatch':
                        field_difference(final.evidence.months[str(day)[:7]],group,race.get('runners') or [])
                    diag['venue_number_matches']+=int(key[1:] in alternative)
                    gate.sources['matched_race_ids'] += int(bool(race.get('id')))
                    gate.sources['meeting_race_ids'] += int(bool(meetings.get(ident(race.get('id')))))
                    gate.sources['meeting_rosters'] += int(any(x.get('runners') for x in meetings.get(ident(race.get('id')),[])))
                    gate.sources['meeting_dated_rosters'] += int(any(x.get('runners') and x.get('declared_at')
                        and x.get('scheduled_start') for x in meetings.get(ident(race.get('id')),[])))
                    if horses:
                        linked.add(id(race))
                    grade = str(race.get('race_class') or '').upper()
                    kind = next((s for s in ('MAIDEN','BM','BENCHMARK','CLASS','LISTED','GROUP','HANDICAP')
                                 if grade.startswith(s)),'OTHER' if grade else 'UNKNOWN')
                    fields.append(dict(status=status,market=key[0],track=key[1],number=key[2],
                                       race_id=ident(race.get('id')),kind=kind,roster=horses,
                                       ambiguous_source=(race_ids[ident(race.get('id'))]!=1 or
                                           any(active_names[a['name']]!=1 for a in horses)),
                                       distance=number(race.get('distance')),going=normal(race.get('track_condition') or ''),
                                       size=sum(not x[2] for x in group)))
                # Keep the raw history on this side. Finalise day D before converting
                # any of its positions, even when D is the last date in a month.
                gate.day(day,fields)
                for f,group in zip(fields,data.get(str(day),{}).values()):
                    f['members']=group
                accepted=final.day(day,fields)
                if shadow and shadow.day(day,fields)!=accepted:
                    raise ValueError('roster drift')
                if day < date(2022,12,31):
                    if recovery:
                        recovery.close(day)
                    for group in index.values():
                        for r in group:
                            prior=previous(r,day,day+timedelta(days=1))
                            gate.remember(day,prior,id(r) in linked)
                            matched=id(r) in linked and ident(r.get('id')) in accepted
                            final.remember(day,prior,r,matched)
                            if shadow:
                                updated=recovery.recover(day,r,prior,matched)
                                shadow.remember(day,updated,r,matched)
        if sum(c['mismatch_fields'] for c in final.evidence.months.values()) != sum(
                c['krok_larger']+c['market_larger']+c['tab_set_diff'] for c in final.schema.values()):
            raise ValueError('roster reconciliation')
        report=dict(gate.summary(),final_starters=final.summary())
        if recovery:
            report['recovery']=dict(evidence=recovery.stats,reconstructed=shadow.ir.summary())
        json.dump(report,output,sort_keys=True)
    finally:
        cleanup()


if __name__=='__main__':
    import sys
    extract(Path.cwd(),sys.stdout)
