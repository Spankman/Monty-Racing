"""Private, retrospective recovery. No raw evidence leaves the hosted worker."""
from collections import Counter, defaultdict
from datetime import date, timedelta
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from research.astra_extract import active_rows, name, number, extract
from operations.meeting_names import normal

PIN='8c61da725b0c6c57b2dee95b88b7f062f893dcbf'
# Frozen from the source manifest. No runner content or raw hashes in output.
FILES=[["raw/rq-sectionals/2022-10-29/Toowoomba.zip.gz",33792,"eeb6912386f2b0343060fc630aa3c4d5a60680271da4954a8f3f672e36034ebd"],["raw/rq-sectionals/2022-11-01/Sunshine_Coast.zip.gz",39766,"48f07a39ee75100fc2e52305e0daff21113fdb6d158c08fdd602729190df3958"],["raw/rq-sectionals/2022-11-03/Ipswich.zip.gz",37033,"b743ab1cf4f78c4d05b07d4535eec7e4694d65481187ddf7ffe832994b595424"],["raw/rq-sectionals/2022-11-05/Toowoomba.zip.gz",31292,"7f4b4da88eb6f08990a1005363ff30c173aa901e7e4b91fd5480733ed719a5ff"],["raw/rq-sectionals/2022-11-06/Sunshine_Coast.zip.gz",37090,"ec610f6982a36bd0b00577eb9d526a007c76d0545a6b07573eda3f3b704159c0"],["raw/rq-sectionals/2022-11-09/Ipswich.zip.gz",38997,"1952dfa71c33aa56c7a1cf86715d53f7778d79dff8dc45f3a7988d7bd0267ea3"],["raw/rq-sectionals/2022-11-11/Sunshine_Coast.zip.gz",46142,"1f1be002acdc3f80f4e4639f2abfbb31ac9dec5617c9d37f0eada5574b72e408"],["raw/rq-sectionals/2022-11-12/Toowoomba.zip.gz",40070,"5b30edf4a6c7caa6ac0785643006d71d52e04351dbdebadc03c0efd20eea4b4b"],["raw/rq-sectionals/2022-11-18/Ipswich.zip.gz",42805,"8ae5fb6d16e72ee1b351d3f270a395be2d700be049d85941c1cb545488e65406"],["raw/rq-sectionals/2022-11-19/Sunshine_Coast.zip.gz",46161,"a8ae3e51c26c3ecd98725de0b4061c5dbac3467263c20c3e00fa365ecd9a007c"],["raw/rq-sectionals/2022-11-19/Toowoomba.zip.gz",32478,"833ae51e62ffd3066ccdcd3ec854035d6359fde540ba71c5e3336d9701a76c06"],["raw/rq-sectionals/2022-11-25/Sunshine_Coast.zip.gz",39903,"197e641a3a24ec5c4553e4d175919c07240fcfed155602bef5902707ca4a0e33"],["raw/rq-sectionals/2022-11-26/Ipswich.zip.gz",37364,"b98565f976d674328fe42d3426a8b0dd89d68db1e6367da974f006a46fe593dd"],["raw/rq-sectionals/2022-11-26/Toowoomba.zip.gz",34279,"1b25d32aa75bd39d8a120cc9cc1155861c35ca90ab00c090d2f068f3a4e9c9b1"],["raw/rq-sectionals/2022-11-27/Sunshine_Coast.zip.gz",29671,"823a62ce8ffe921b39c3610308bd9e63fd0b6b360c85d68a6bae7d3b0196505c"],["raw/rq-sectionals/2022-12-02/Ipswich.zip.gz",35680,"a3582d4d1259909acd76a92b822b53d1ec2cb675846e4486ac4e957309f77be4"],["raw/rq-sectionals/2022-12-02/Sunshine_Coast.zip.gz",28771,"e8477d747a086787cf3f7f499f08433a5c902627b78d2efd8a54f611c1c6a7d1"],["raw/rq-sectionals/2022-12-03/Toowoomba.zip.gz",32375,"a6725b2c3953e11b3167c1dc8d48ccea399bbc10c51d58422e3da10b1e2458ae"],["raw/rq-sectionals/2022-12-04/Sunshine_Coast.zip.gz",36211,"3cf8307ed47f753f218acd440265f1df5772918d5e827409c6839ee9640b4857"],["raw/rq-sectionals/2022-12-07/Ipswich.zip.gz",32200,"72127eb720550090b0878db82126d968655d24d037097afd92b3c7de13931e0f"],["raw/rq-sectionals/2022-12-10/Toowoomba.zip.gz",32222,"6679a7029f873cd047d14ad7f3aaa1341c8f381beaac943196c78082804f2100"],["raw/rq-sectionals/2022-12-11/Sunshine_Coast.zip.gz",33612,"cdb6aac67f5e416500df94443129d1187efa3572955d1f4b977d372b6519c1ca"],["raw/rq-sectionals/2022-12-15/Ipswich.zip.gz",31551,"d7ac91de91c93e0e75887261eb37e32187ddc1fa2ca2770ea6acc9414de7aa5f"],["raw/rq-sectionals/2022-12-16/Sunshine_Coast.zip.gz",39881,"19606adb98ed96add745b71a05287146d90f01463849ee75765450232a4dd8e7"],["raw/rq-sectionals/2022-12-17/Toowoomba.zip.gz",26409,"19a47ceb48e99a2d9f412f821bd2f6f10f951f630e2be48ef89fe69b7fd1ab16"],["raw/rq-sectionals/2022-12-18/Sunshine_Coast.zip.gz",32436,"8e8b771b4e40249378a75c47f5617ac985b33c366f35a7506fd6c4a79149667d"],["raw/rq-sectionals/2022-12-22/Ipswich.zip.gz",32651,"e3a9c9d28591f73afc0f8828dd7c05669aa752664967c26dd2f59b1a382bc8b5"],["raw/rq-sectionals/2022-12-23/Sunshine_Coast.zip.gz",35487,"6fd8d5421215e9ae9d6aa4b3b846b893cefa50b47fb426aafa1acb3a32c9084a"],["raw/rq-sectionals/2022-12-24/Toowoomba.zip.gz",34369,"0aa8312efda99f125b2ed3b8b2ba496a87ebd503bb539dcda4a72387879e5468"],["raw/rq-sectionals/2022-12-26/Sunshine_Coast.zip.gz",37615,"25b3989b6eb86480a8471ec43baaa0ea07d17e3b9306b6b9ffe8453f295245d3"],["raw/rq-sectionals/2022-12-30/Ipswich.zip.gz",31261,"fa1efa87e92282fd4dc763018d67062bc45bf5de129fc977890e6fd06271b181"]]
RANK=('finishposition','finishingposition','officialfinishposition','finishingrank','finishrank','finalplacing')
TAB=('saddlecloth','saddleclothnumber','tabnumber','horsenumber','runnernumber','clothnumber')
HORSE=('horsename','runnername','horseregisteredname')
RACE=('raceno','racenumber')
META=('meetingdate','racedate','venue','track','trackname')
PROBE=RANK+TAB+HORSE+RACE+META+('position','rank','place','placing','finish','result','horse',
    'finishingplace','barrier','number','runner','sectional','sectionals','sectionaltime',
    'paidplaces','numberofplaces','placeterms','placespaid','officialposition','finalposition')
EMPTY=(None,'')


def explicit(value):
    s=str(value).strip().lower()
    m=re.fullmatch(r'0*([1-9][0-9]{0,2})(st|nd|rd|th|\.0+)?',s)
    if not m:
        return None
    n=int(m[1])
    ending='th' if n%100 in (11,12,13) else {1:'st',2:'nd',3:'rd'}.get(n%10,'th')
    return n if not m[2] or m[2].startswith('.') or m[2]==ending else None


def key(value):
    return re.sub('[^a-z0-9]','',str(value).split('}')[-1].lower())


def rows(body,ext):
    if ext=='csv':
        yield from csv.DictReader(io.StringIO(body.decode('utf-8-sig'),newline=''),strict=True)
    elif ext=='json':
        def descend(x,meta):
            if isinstance(x,list):
                for v in x:
                    yield from descend(v,meta)
            if isinstance(x,dict):
                flat={key(k):v for k,v in x.items() if not isinstance(v,(list,dict))}
                if set(flat).intersection(RACE):
                    meta={**meta,**{k:v for k,v in flat.items() if k in RACE}}
                yield {**meta,**flat}
                for k,v in x.items():
                    if key(k) not in ('calls','splits','sectionals','history','previousruns','inrunning'):
                        yield from descend(v,meta)
        yield from descend(json.loads(body),{})
    elif ext=='xml':
        if b'<!DOCTYPE' in body.upper() or b'<!ENTITY' in body.upper():
            raise ValueError('xml')
        def walk(x,meta):
            if key(x.tag) in ('call','split','sectional','history','previousruns','inrunning'):
                return
            flat={key(k):v for k,v in x.attrib.items()}
            flat.update({key(v.tag):v.text for v in x if len(v)==0})
            meta={**meta,**{k:v for k,v in flat.items() if k in RACE}}
            yield {**meta,**flat}
            for v in x:
                yield from walk(v,meta)
        yield from walk(ET.fromstring(body),{})


def one(row,keys):
    values={str(row[k]).strip() for k in keys if row.get(k) not in EMPTY}
    return next(iter(values)) if len(values)==1 else None


def parse_zip(raw,day,venue,stats):
    found=defaultdict(list)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files=[x for x in z.infolist() if not x.is_dir()]
        if len(files)>500 or sum(x.file_size for x in files)>32_000_000:
            raise ValueError('zip limits')
        for item in files:
            ext=item.filename.lower().split('.')[-1]
            if ext not in ('json','csv','xml'):
                stats['unsupported_member']+=1
                continue
            stats['members_'+ext]+=1
            for source in rows(z.read(item),ext):
                r={key(k):v for k,v in source.items()}
                for k in set(r).intersection(PROBE):
                    stats['rq_key_'+k]+=1
                num=number(one(r,RACE))
                tab=number(one(r,TAB))
                horse=name(one(r,HORSE))
                pos=explicit(one(r,RANK))
                if not all((num,tab,horse[0],pos)):
                    continue
                if any(str(r[k])[:10] not in (str(day),day.strftime('%Y%m%d'))
                       for k in META[:2] if r.get(k) not in EMPTY):
                    raise ValueError('date')
                if any(normal(r[k])!=venue for k in META[2:] if r.get(k) not in EMPTY):
                    raise ValueError('venue')
                found[num].append((tab,horse,pos))
    return found


def inventory(root):
    pin=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    if pin!=PIN or len(FILES)!=31:
        raise ValueError('rq pin')
    jobs=defaultdict(list)
    seen=set()
    for path,size,digest in FILES:
        m=re.fullmatch(r'raw/rq-sectionals/(2022-\d\d-\d\d)/([A-Za-z0-9_-]+)\.zip\.gz',path)
        if not m or not re.fullmatch('[a-f0-9]{64}',digest) or not 0<size<8_000_000:
            raise ValueError('rq partition')
        day=date.fromisoformat(m[1])
        file=root/path
        venue=normal(m[2])
        if (not date(2022,10,29)<=day<date(2022,12,31) or (day,venue) in seen
                or file.resolve()!=file or not file.is_file()):
            raise ValueError('rq partition')
        seen.add((day,venue))
        jobs[day].append((file,venue,size,digest))
    return jobs


class Recovery:
    def __init__(self,jobs):
        self.jobs=jobs
        self.stats=defaultdict(Counter)
        self.frozen=None
        self.rq={}

    def close(self,day):
        if (not date(2020,1,1)<=day<date(2022,12,31)
                or (self.frozen and day!=self.frozen+timedelta(days=1))):
            raise ValueError('recovery calendar')
        self.frozen=day
        self.rq={}
        c=self.stats[str(day.year)]
        for file,venue,size,digest in self.jobs.get(day,[]):
            with gzip.open(file,'rb') as stream:
                raw=stream.read(size+1)
            if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:
                raise ValueError('rq digest')
            c['rq_verified']+=1
            try:
                self.rq[venue]=parse_zip(raw,day,venue,c)
            except (ValueError,zipfile.BadZipFile,ET.ParseError,csv.Error,RuntimeError,RecursionError):
                c['rq_unreadable']+=1

    def recover(self,day,raw,p,accepted):
        if self.frozen!=day or (p and p['day']!=str(day)):
            raise ValueError('prior scope')
        if not accepted or not p or not p['official']:
            return p
        c=self.stats[str(day.year)]
        c['official_matched']+=1
        original=active_rows(raw['runners'])
        n=len(original)
        for k in ('paid_places','places_paid','number_of_places','place_terms','places_verified',
                  'official_results','finish_order','finishing_order','placings','results','dividends'):
            if raw.get(k) not in EMPTY:
                c['race_key_'+k]+=1
        c['verified_terms']+=int(p['place_terms'])
        known={x['tab']:x for x in p['rows']}
        alt={}
        bad=False
        for tab,r in original.items():
            row=known[tab]
            val=r.get('finish_position')
            if row['rank'] is None:
                bucket=('absent' if 'finish_position' not in r else 'blank' if val in EMPTY else
                        'zero' if str(val) in ('0','0.0') else 'explicit_format' if explicit(val) else 'other')
                c['missing_'+bucket]+=1
            for k in ('position','place','placing','finish','finish_pos','rank','final_position',
                      'finish_rank','finishing_position','official_finish_position','finish_position',
                      'finishing_rank','result','dead_heat','is_placed','placed','is_finisher'):
                if r.get(k) not in EMPTY:
                    c['runner_key_'+k]+=1
            candidates={explicit(v) for k,v in r.items() if key(k) in RANK and v not in EMPTY}
            if (None in candidates or len(candidates)>1 or row['heat'] is not None
                    or r.get('completed',True) is not True or r.get('is_finisher',True) is not True
                    or any(r.get(k) for k in ('dead_heat','is_dead_heat','dnf','disqualified','non_finisher'))):
                bad=True
            if candidates:
                alt[tab]=next(iter(candidates))
        if all(x['rank'] is not None for x in known.values()):
            c['already_ranked']+=1
            return p
        extra=self.rq.get(normal(raw.get('track')),{}).get(number(raw.get('race_no')),[])
        if extra:
            c['rq_candidate_fields']+=1
            if len(extra)!=n or {x[0] for x in extra}!=set(original):
                bad=True
            else:
                for tab,(nm,origin),pos in extra:
                    other,country=name(original[tab]['name'])
                    if nm!=other or (origin and country and origin!=country) or alt.get(tab,pos)!=pos:
                        bad=True
                    alt[tab]=pos
        if bad or any(x['rank'] is not None and alt.get(t)!=x['rank'] for t,x in known.items()):
            c['dispute_or_nonfinish']+=1
            return p
        if set(alt)!=set(original) or set(alt.values())!=set(range(1,n+1)):
            c['incomplete_rank_set']+=1
            return p
        c['fields_recovered']+=1
        c['ranks_recovered']+=sum(x['rank'] is None for x in known.values())
        return dict(p,rows=[dict(x,rank=alt[x['tab']],completed=True) for x in p['rows']])


if __name__=='__main__':
    root=Path.cwd()
    extract(root,sys.stdout,Recovery(inventory(root/'rq')))
