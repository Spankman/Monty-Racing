"""Expanded source-internal 2023 positional evaluation; 2022 warmup only."""
from collections import defaultdict
from datetime import date
import json,re,subprocess
from pathlib import Path
from research.pace_position_pilot import run
PIN='40ab25ad08515588ae14ef6a647d8712b263ad15'
def main():
    root=Path.cwd()/'rq'
    if subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()!=PIN:
        raise ValueError('archive pin')
    f=json.loads(Path('research/PACE_RQ_EXPANDED_MANIFEST_20261221.json').read_text())
    if f['pin']!=PIN or len(f['files'])!=180:raise ValueError('manifest')
    jobs=defaultdict(list); seen=set()
    for x in f['files']:
        p=x['path'];d=date.fromisoformat(x['day']);venue=x['venue']
        if (not date(2022,10,29)<=d<=date(2023,12,31) or p!=f'raw/rq-sectionals/{d}/{venue}.zip.gz'
            or not re.fullmatch(r'[A-Za-z0-9_-]+',venue) or not re.fullmatch(r'[0-9a-f]{64}',x['sha256'])
            or not 0<x['bytes']<8_000_000 or p in seen):
            raise ValueError('manifest row')
        path=root/p
        if not path.is_file() or path.resolve()!=path:raise ValueError('file')
        seen.add(p);jobs[d].append((path,venue,x['bytes'],x['sha256']))
    if {str(p.relative_to(root)) for p in (root/'raw/rq-sectionals').rglob('*') if p.is_file()}!=seen:
        raise ValueError('unexpected file')
    print(json.dumps(run(root,jobs,date(2023,1,1)),sort_keys=True))
if __name__=='__main__':main()
