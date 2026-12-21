"""Bounded RQ published race-fields PDF identity alternative, no results.
Official PDF lists saddlecloth/name, not finishing results. Keep bytes and
names ephemeral. Exact name+bib match only; not final-starter certification.
"""
import argparse
from collections import Counter
from pathlib import Path
import json,re,subprocess,tempfile,hashlib,shutil
STAGE='startup'
from research.pace_identity_crosswalk import source
from research.pace_identity_diagnose import source_name,suffix,norm
from research.pace_roster_probe import exact_value
from research.rq_sectionals import QueenslandFiles

PATH='/RacingFile.ashx?path=/ThoroughbredMeetingFiles/rfd_E_FM_20230805.pdf&v=638268503820889070'
# A race heading has a number 1–9 followed within two lines by distance/time.
HEADER=re.compile(r'(?m)^\s*([1-9])\s+[^\n]+(?:\n(?!\s*\d{2}\s)[^\n]+){0,2}\n\s*\d{3,4}\s+metres?\b[^\n]*\b\d{1,2}:\d{2}\s*(?:AM|PM)\b',re.I)
BIB=re.compile(r'(?m)^\s*(\d{2})\s+(?=\S)')

def blocks(text):
    hits=list(HEADER.finditer(text))
    if [int(h.group(1)) for h in hits] != list(range(1,10)):
        return {}
    out={}
    for i,h in enumerate(hits):
        block=text[h.end():hits[i+1].start() if i+1<len(hits) else len(text)]
        rows=list(BIB.finditer(block))
        nums=[int(m.group(1)) for m in rows]
        if not 3<=len(rows)<=40 or len(set(nums))!=len(nums) or min(nums)<1:
            continue
        out[i+1]={int(m.group(1)):block[m.end():rows[j+1].start() if j+1<len(rows) else len(block)]
                  for j,m in enumerate(rows)}
    return out

def exact_name_prefix(text,name):
    # Horse name is before the trainer parenthesis. Allow explicit country
    # suffix only; whitespace and typography normalization, no fuzzy matches.
    text=norm(text)
    candidate=norm(name)
    if not candidate:return False
    country=r'(?:\s*\((?:aus|nz|gb|ire|usa|fr|ger|jpn|can|saf|hk|arg|brz|chi|uae|ity|spa)\))?'
    return bool(re.match(r'^'+re.escape(candidate)+country+r'\s*\(',text))

def main():
    global STAGE
    STAGE='manifest'
    a=argparse.ArgumentParser()
    a.add_argument('--manifest',type=Path,required=True)
    ns=a.parse_args()
    m=json.loads(ns.manifest.read_text())
    if m['pin']!='aae370ded1e15d5339a3c33b6d5fcb2b9fd947fd':raise ValueError('pin')
    rows=[r for r in m['files'] if r['day']=='2023-08-05' and r['venue']=='Eagle_Farm' and r['kind']=='zip']
    if len(rows)!=1:raise ValueError('sample')
    c=Counter()
    STAGE='pinned_source'
    src=source(rows[0],Path.cwd()/'rq',c)
    STAGE='pdf_fetch'
    status,body=QueenslandFiles().get(PATH)
    c['pdf_status_'+str(status)]+=1
    if status!=200 or not body.startswith(b'%PDF-') or len(body)>5_000_000:
        print(json.dumps(dict(c),sort_keys=True))
        return
    digest=hashlib.sha256(body).hexdigest()
    STAGE='pdf_tool'
    if not shutil.which('pdftotext'):
        raise RuntimeError('missing PDF extractor')
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'fields.pdf'
        p.write_bytes(body)
        # Try raw and layout extraction without another network call.
        parses=[]
        for mode in ('-raw','-layout'):
            STAGE='pdf_extract_'+mode[1:]
            raw=subprocess.run(['pdftotext',mode,str(p),'-'],capture_output=True,check=True,timeout=30).stdout
            text=raw.decode('utf-8','replace')
            if not re.search(r'Eagle Farm\s+Saturday\s+5 August,\s*2023',text,re.I):
                continue
            STAGE='pdf_parse_'+mode[1:]
            parsed=blocks(text)
            c['parsed_races_'+mode[1:]]=len(parsed)
            parses.append(parsed)
    if not parses:
        print(json.dumps(dict(c,pdf_sha256=digest),sort_keys=True))
        return
    # Prefer greater structural coverage, then raw order; no outcome selection.
    STAGE='exact_roster_join'
    official=max(parses,key=len)
    for nr,field in official.items():
        matches=[]
        for i,s in enumerate(src):
            horses=s['race'].findall('./Horses/HorseSummary')
            expected={}
            for h in horses:
                bib=exact_value(h,'Bib')
                name=source_name(h)
                if not bib or not bib.isdigit() or not name or int(bib) in expected:
                    break
                expected[int(bib)]=name
            if len(expected)!=len(horses) or set(expected)!=set(field):continue
            c['exact_bib_set_candidates']+=1
            if all(exact_name_prefix(field[b],name) for b,name in expected.items()):
                matches.append(i)
        if len(matches)==1:
            c['unique_exact_bib_name_rosters']+=1
            if src[matches[0]]['early_complete']:c['unique_early_complete_rosters']+=1
    print(json.dumps(dict(c,pdf_sha256=digest,independently_verified_starter_rosters=0),sort_keys=True))

if __name__=='__main__':
    try:
        main()
    except Exception as e:
        print(json.dumps(dict(failed_stage=STAGE,error_class=type(e).__name__),sort_keys=True))
        raise SystemExit(1)
