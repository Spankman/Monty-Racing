"""Run the expanded calibrated pace model on a pinned 2022/23 archive manifest.

Manifest must be built from completed source checkpoint metadata, not raw
contents. Accept only known private RQ sectional ZIP/CSV paths, no PDF/maps,
no sealed periods, no results fields. Output aggregates only.
"""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import date
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
from research.pace_position_pilot import run
from research.pace_position_calibrated import evaluate


def validate_manifest(meta, root, expected_pin):
    if meta.get('pin')!=expected_pin or not re.fullmatch(r'[0-9a-f]{40}',expected_pin):
        raise ValueError('archive pin')
    rows=meta.get('files')
    if not isinstance(rows,list) or not 180<=len(rows)<=800:
        raise ValueError('manifest size')
    paths=set()
    zip_jobs=defaultdict(list)
    csv_jobs=[]
    for row in rows:
        day=date.fromisoformat(row['day'])
        venue=row['venue']
        kind=row['kind']
        path=row['path']
        if (not date(2022,10,29)<=day<=date(2023,12,31)
                or not re.fullmatch(r'[A-Za-z0-9_-]+',venue)
                or kind not in ('zip','csv')
                or path!=f'raw/rq-sectionals/{day}/{venue}.{kind}.gz'
                or path in paths or type(row['bytes']) is not int
                or not 0<row['bytes']<=25_000_000
                or not re.fullmatch(r'[0-9a-f]{64}',row['sha256'])):
            raise ValueError('invalid manifest row')
        paths.add(path)
        file=root/path
        if not file.is_file() or file.resolve()!=file:
            raise ValueError('unsafe archive path')
        item=(file,venue,row['bytes'],row['sha256'])
        if kind=='zip':
            zip_jobs[day].append(item)
        else:
            csv_jobs.append(item)
    actual={str(p.relative_to(root)) for p in (root/'raw/rq-sectionals').rglob('*') if p.is_file()}
    if actual!=paths:
        raise ValueError('unexpected archive')
    if sum(map(len,zip_jobs.values()))<180:
        raise ValueError('missing prior archive coverage')
    return zip_jobs,csv_jobs


def csv_schema(jobs):
    """Inspect only header, no body values; verify hashes first. No inferred ranks."""
    counts=Counter()
    for path,_,size,digest in jobs:
        with gzip.open(path,'rb') as f:
            raw=f.read(size+1)
        if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError('CSV pin')
        counts['verified_csv_archives']+=1
        try:
            header=next(csv.reader(io.StringIO(raw[:65536].decode('utf-8-sig').splitlines()[0])))
        except (UnicodeError,IndexError,StopIteration,csv.Error):
            counts['unreadable_header']+=1
            continue
        if len(header)>500:
            counts['unsupported_header']+=1
            continue
        names=[re.sub(r'[^a-z0-9]','',x.casefold()) for x in header]
        if any('rank' in n or 'position' in n or 'inrun' in n for n in names):
            counts['position_like_header']+=1
        if any('200m' in n or '300m' in n or '400m' in n for n in names):
            counts['early_distance_like_header']+=1
        if any('section' in n or 'split' in n for n in names):
            counts['sectional_like_header']+=1
        if any(n in ('horsecode','horseid','horse','horsename','runner','runnername') for n in names):
            counts['runner_identity_like_header']+=1
    return dict(counts)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--manifest',type=Path,required=True)
    ap.add_argument('--pin',required=True)
    ap.add_argument('--nearby',action='store_true')
    args=ap.parse_args()
    root=(Path.cwd()/'rq').resolve()
    actual=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    if actual!=args.pin:
        raise ValueError('repository pin')
    zip_jobs,csv_jobs=validate_manifest(json.loads(args.manifest.read_text()),root,args.pin)
    evaluator=evaluate
    if args.nearby:
        from research.pace_position_nearby import compare
        evaluator=compare
    result=run(root,zip_jobs,date(2023,1,1),evaluator=evaluator)
    result['csv_header_diagnostics']=csv_schema(csv_jobs)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
