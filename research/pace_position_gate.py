"""Outcome-free speed map feasibility on pinned RQ sectional archives.
No finish rank, raw identities or values emitted. Generic distance not treated
as a directed checkpoint. Explicit early rank only; no assumption of roster.
"""
from collections import Counter
import gzip, hashlib, io, json, re, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from research.astra_recover import inventory, key

SECTION={'section','sectional','split','interval','checkpoint','segment','sector','callpoint'}
RUNNER={'runner','horse','competitor','participant','entrant'}
KNOWN=SECTION|RUNNER|{'race','meeting','rank','position','distance','distancefromstart','metresfromstart','metersfromstart','distancecovered','distancetravelled','distancetofinish','distanceremaining','sectiondistance','startdistance','enddistance','sectionnumber','sectionname','name','horsename','runnername','racenumber','raceno','saddlecloth','saddleclothnumber','tabnumber','number','time','sectionaltime','cumulativetime','elapsedtime','speed','duration','barrier','fieldsize','sectionals','splits'}
DIRECT={'distancefromstart','metresfromstart','metersfromstart'}
def tagname(x):
    k=key(x.tag)
    return k if k in KNOWN else 'other'
def text_int(x):
    s=(x.text or '').strip()
    return int(s) if re.fullmatch(r'[0-9]{1,4}',s) else None
def inspect(raw):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper(): raise ValueError('unsafe XML')
    root=ET.fromstring(raw); c=Counter()
    def walk(node,path):
        if len(path)>100: raise ValueError('depth')
        here=tagname(node)
        kids=list(node)
        # Only names with known structural vocabulary are emitted; never XML values or attributes.
        rawtag=key(node.tag)
        positional=any(t in rawtag for t in ('section','split','interval','checkpoint','sector','callpoint','segment'))
        ranks=[x for x in kids if key(x.tag)=='rank']
        if ranks and positional:
            c['section_parent_tag_'+rawtag[:64]]+=len(ranks)
            for candidate in {key(k.tag) for k in kids}:
                if any(t in candidate for t in ('distance','metre','meter','rank','section','split','time','speed','position','point')) and re.fullmatch(r'[a-z0-9]{1,64}',candidate):
                    c['section_sibling_tag_'+candidate]+=len(ranks)
        if here in SECTION or positional:
            ranks=[x for x in kids if key(x.tag)=='rank']
            if ranks:
                c['section_rank_parents']+=1
                c['rank_context_'+ '/'.join(path[-4:]+[here])]+=len(ranks)
                for child in {tagname(k) for k in kids}:
                    c['rank_sibling_'+child]+=len(ranks)
                for attr in node.attrib:
                    name=key(attr)
                    c['section_attr_'+(name if name in KNOWN else 'other')]+=1
                direct=[text_int(x) for x in kids if key(x.tag) in DIRECT]
                # No generic, remaining-distance, or finish values admitted.
                if len(direct)==1 and direct[0] is not None and 100<=direct[0]<=600 and len(ranks)==1:
                    rank=text_int(ranks[0])
                    if rank is not None and 1<=rank<=40:
                        c['explicit_early_rank_values']+=1
                        c['early_checkpoint_'+str(direct[0]//100*100)+'m']+=1
                    else:c['invalid_early_rank']+=1
                else:c['ambiguous_or_non_early_rank_parent']+=1
        for child in kids: walk(child,path+[here])
    walk(root,[])
    c['xml_files']=1
    c['files_with_explicit_early_rank']=int(c['explicit_early_rank_values']>0)
    return c
def run(root):
    jobs=inventory(root); summary=Counter(); dates=set(); early_dates=set()
    for day,items in sorted(jobs.items()):
        for path,venue,size,digest in items:
            with gzip.open(path,'rb') as f: raw=f.read(size+1)
            if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest: raise ValueError('integrity')
            summary['verified_archives']+=1;dates.add(day)
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if len(z.infolist())>500 or sum(i.file_size for i in z.infolist())>32_000_000: raise ValueError('archive bound')
                for item in z.infolist():
                    if item.is_dir() or not item.filename.lower().endswith('.xml'):continue
                    try: result=inspect(z.read(item))
                    except (ValueError,ET.ParseError,RecursionError):summary['xml_rejected']+=1;continue
                    summary.update(result)
                    if result['explicit_early_rank_values']:early_dates.add(day)
    assert summary['verified_archives']==31
    summary.update(archive_dates=len(dates),explicit_early_rank_dates=len(early_dates),eligible_verified_roster_races=0)
    return dict(summary)
if __name__=='__main__':
    print(json.dumps(run(Path.cwd()/'rq'),sort_keys=True))
