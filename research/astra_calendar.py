"""Join separate verified target declarations and prior-only evidence in memory.

Inputs must be outcome-free projections, never mixed raw target/result files.
The manifest author certifies full starter histories and stable identifiers.
"""
from collections import defaultdict
from datetime import date
from hashlib import sha256
import json
import re

from research.astra_gate import audit, enough, stamp, TARGET, RUNNER, RACE, YEARS


def calendar_audit(pins, reader):
    if not pins:
        raise ValueError('No independently pinned outcome-free data')
    batches = defaultdict(dict)
    for path, digest in tuple(pins.items()):
        m = re.fullmatch(r'astra-development/(202[012])/(declarations|prior)-(\d{4}-\d\d-\d\d)\.json',path)
        if not m or not re.fullmatch('[0-9a-f]{64}',digest):
            raise ValueError('partition')
        day = date.fromisoformat(m[3])
        if day.year != int(m[1]):
            raise ValueError('partition year')
        batches[day][m[2]] = (path,digest)
    if any(len(parts)!=2 for parts in batches.values()):
        raise ValueError('incomplete pair')

    def read(part):
        path, digest = part
        data = reader(path)
        if sha256(data).hexdigest()!=digest:
            raise ValueError('digest')
        return json.loads(data)

    fields = []
    for day, parts in sorted(batches.items()):
        targets = read(parts['declarations'])
        target_ids = set()
        for f in targets:
            if (set(f)-TARGET or stamp(f['day']).date()!=day or
                    any(set(a)-(RUNNER-{'starts'}) for a in f['roster'])):
                raise ValueError('declarations')
            target_ids.add(f['race_id'])
        prior = defaultdict(list)
        for r in read(parts['prior']):
            d = stamp(r['at']).date()
            if (set(r)-RACE or d.year not in YEARS or not 1 <= (day-d).days <= 365
                    or r['race_id'] in target_ids):
                raise ValueError('history scope')
            for row in r['rows']:
                if row.get('scratched') is True and row.get('completed') is False and all(
                        row.get(k) is None for k in ('rank','heat','placed')):
                    continue
                prior[row['id']].append(r)
        for f in targets:
            for a in f['roster']:
                a['starts'] = prior.get(a.get('id'),[])
            fields.append(f)
    counts = {m:{g:audit(fields,m,minimum_gap=g) for g in (1,3,7)} for m in ('A','B4','B2')}
    return {'coverage':counts, 'primary_size_pass':enough(counts['A'][1])}
