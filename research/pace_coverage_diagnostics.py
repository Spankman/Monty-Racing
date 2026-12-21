"""Aggregate-only early position coverage diagnostics; no finishing positions.

Run on the existing pinned 180 ZIPs. Distinguish structural exclusions from
genuinely missing early ranks; never relax the source-complete gate.
"""
from collections import Counter
from datetime import date
from pathlib import Path
import gzip, hashlib, io, json, subprocess, zipfile
import xml.etree.ElementTree as ET
from research.pace_position_pilot import extract, positive_clock
from research.pace_position_expanded import PIN


def reason(raw, day):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        return 'unsafe_xml'
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return 'invalid_xml'
    if root.tag != 'RaceSummary' or root.get('EventDate','')[:10] != str(day):
        return 'race_date_or_root'
    hs = root.findall('./Horses/HorseSummary')
    n = len(hs)
    if not root.get('RaceCode') or not 3 <= n <= 40:
        return 'race_code_or_field_size'
    ids = [h.get('HorseCode') for h in hs]
    bibs = [h.get('Bib') for h in hs]
    if not all(ids+bibs) or len(set(ids)) != n or len(set(bibs)) != n:
        return 'runner_identity'
    draws, rank_maps, clock_maps = [], [], []
    for h in hs:
        ss = h.findall('./Sections/SectionSummary')
        try:
            ds = [int(q.get('CumulatedDistance','')) for q in ss]
        except ValueError:
            return 'invalid_cumulative_distance'
        if len(ds) < 3 or ds != sorted(set(ds)):
            return 'nonmonotone_or_short_sections'
        try:
            draw = int(h.get('DrawNumber',''))
        except ValueError:
            return 'missing_barrier'
        if draw < 1:
            return 'invalid_barrier'
        draws.append(draw)
        ranks, clocks = {}, {}
        for d, q in zip(ds[:-1], ss[:-1]):
            if not 100 <= d <= 400:
                continue
            rank = q.findtext('Rank','').strip()
            if not rank.isdigit() or not 1 <= int(rank) <= n:
                continue
            ranks[d] = int(rank)
            clock = q.find('IntermediateTime')
            if clock is not None and positive_clock(clock.get('Time')):
                clocks[d] = int(rank)
        rank_maps.append(ranks)
        clock_maps.append(clocks)
    if len(set(draws)) != n:
        return 'duplicate_barrier'
    common_rank = set.intersection(*(set(x) for x in rank_maps))
    if not common_rank:
        return 'no_shared_early_rank'
    if not any({x[d] for x in rank_maps} == set(range(1,n+1)) for d in common_rank):
        return 'early_ranks_not_permutation'
    common_clock = set.intersection(*(set(x) for x in clock_maps))
    if not any({x[d] for x in clock_maps} == set(range(1,n+1)) for d in common_clock):
        return 'incomplete_early_clock'
    return 'complete'


def main():
    root = Path.cwd()/'rq'
    if subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()!=PIN:
        raise ValueError('archive pin')
    manifest = json.loads(Path('research/PACE_RQ_EXPANDED_MANIFEST_20261221.json').read_text())
    if manifest['pin'] != PIN or len(manifest['files']) != 180:
        raise ValueError('manifest')
    counts = Counter()
    seen = set()
    for x in manifest['files']:
        d = date.fromisoformat(x['day'])
        p = x['path']
        if (p != f"raw/rq-sectionals/{d}/{x['venue']}.zip.gz" or '..' in p
                or not date(2022,10,29)<=d<=date(2023,12,31) or p in seen
                or not 0<x['bytes']<8_000_000):
            raise ValueError('manifest row')
        seen.add(p)
        with gzip.open(root/p,'rb') as f:
            raw = f.read(x['bytes']+1)
        if len(raw)!=x['bytes'] or hashlib.sha256(raw).hexdigest()!=x['sha256']:
            raise ValueError('hash')
        counts['verified_archives'] += 1
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if len(z.infolist())>500 or sum(i.file_size for i in z.infolist())>32_000_000:
                raise ValueError('zip bound')
            for i in z.infolist():
                if i.is_dir() or not i.filename.lower().endswith('.xml'):
                    continue
                body=z.read(i)
                why=reason(body,d)
                if why=='complete' and extract(body,d) is None:
                    raise ValueError('gate disagreement')
                counts[str(d.year)+'_'+why]+=1
    print(json.dumps(dict(counts),sort_keys=True))


def roster_metadata():
    """Only public service interface metadata, not race rows or outcomes."""
    from research.rq_sectionals import QueenslandFiles
    http=QueenslandFiles()
    result={}
    for service, expected in [('calendar',{'GetMeetingsForSearch'}),('meetings',{'GetHorsesForRace','GetRacesForMeeting'})]:
        status, body=http.get('/opendatawebservices/'+service+'.asmx?WSDL')
        row={'status':status,'expected_operations_present':[]}
        if status==200 and b'<!DOCTYPE' not in body.upper() and b'<!ENTITY' not in body.upper():
            try:
                doc=ET.fromstring(body)
                ops={e.get('name') for e in doc.iter() if e.tag.split('}')[-1]=='operation'}
                row['expected_operations_present']=sorted(ops & expected)
                row['wsdl']=doc.tag.split('}')[-1]=='definitions'
            except ET.ParseError:
                row['wsdl']=False
        result[service]=row
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
