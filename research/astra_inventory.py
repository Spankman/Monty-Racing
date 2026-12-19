"""Metadata only. No archive readers. Compare literal names and pinned manifest inventory."""
from datetime import date,timedelta
from hashlib import sha256
import re


def digest(names):
    return sha256(''.join(x+'\n' for x in sorted(names)).encode()).hexdigest()


def inventory(kr, km, bf, pins, refs):
    out = {}
    for year in (2020,2021,2022):
        first = date(year,1,1)
        days = [(first+timedelta(days=i)).isoformat() for i in range((date(year+1,1,1)-first).days)]
        months = [f'{year}_{m:02d}' for m in range(1,13)]
        results = [f'krok/{d}/results.json.gz.cms' for d in days]
        csv = [f'betfair/ANZ_Thoroughbreds_{m}.csv.gz' for m in months]
        group = [p for p in pins if p[0] in months]
        if (sorted(p[0] for p in group)!=months or any(not re.fullmatch('[a-f0-9]{64}',p[2])
                or type(p[1]) is not int or p[1]<=0 or p[3]!='2026' for p in group)):
            raise ValueError('Betfair metadata')
        if (sorted(p for p in kr if p.startswith(f'krok/{year}'))!=results
                or sorted(p for p in bf if p.startswith(f'betfair/ANZ_Thoroughbreds_{year}'))!=csv):
            raise ValueError('source calendar')
        manifests = [p for p in km if p.startswith(f'krok/{year}')]
        if {p.split('/')[1] for p in manifests}!=set(days):
            raise ValueError('missing manifest')
        out[year]=dict(krok_days=len(days),manifest_paths=len(manifests),betfair_months=len(csv),
                       anz_source_rows=sum(p[1] for p in group),paths_sha256=digest(results+csv),
                       source_csv_hashes_sha256=digest([p[0]+' '+p[2] for p in group]),
                       matched_fields=None,matched_days=None,by_class=None,by_size=None,exclusions=None)
    if (len(kr)!=1096 or len(bf)!=36 or len(pins)!=36 or
            any(not re.fullmatch(r'krok/202[012]-\d\d-\d\d/manifest-2026\d{4}T\d{6}.json',p) for p in km)):
        raise ValueError('unexpected partition')
    return dict(years=out,source_refs={k:refs[k] for k in ('betfair-research','krok-research')},
                source_only=True,approved_outcome_free_partitions=0,reader_calls=0,
                threshold_verified=False,verdict='INSUFFICIENT COVERAGE')
