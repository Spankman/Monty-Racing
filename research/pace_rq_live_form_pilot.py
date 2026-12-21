"""Outcome-free pre-off RQ form guide pace-input pilot, not a scorer.

Strictly earlier completed starts, exact three-slot 1200/800/400-to-go
format; missing/zero ranks are unknown. No raw guide data or names logged.
"""
from collections import Counter,defaultdict
from datetime import date
import hashlib,json,re,subprocess,tempfile,urllib.request
from pathlib import Path
from operations.acquire_rq_form import get
import rq_form

DAY=date(2026,12,22)
URL='https://www.racingqueensland.com.au/RacingFile.ashx?path=/ThoroughbredMeetingFiles/frm_MKAY_20261222.pdf'
RANK=re.compile(r'\bIn Running:\s*([0-9]{0,2})/([0-9]{0,2})/([0-9]{0,2})(?=\s|$)',re.I)

def parse(text,day):
    races=defaultdict(dict);c=Counter();race=None;runner=None;prior=None
    lines=text.splitlines()
    for index,line in enumerate(lines):
        if rq_form.PAGE.match(line.strip()):continue
        header=rq_form.RACE.match(line)
        if not header and rq_form.RACE_START.match(line) and index+1<len(lines):
            first=rq_form.RACE_START.match(line)
            tail=rq_form.RACE_TAIL.match(lines[index+1].strip())
            if tail and not rq_form.RUNNER.match(lines[index+1]):
                header=re.match(r'^(\d{1,2}) (\S+) (.+) (\d{3,4})$', ' '.join([first.group(1),first.group(2),(first.group(3)+' '+tail.group(1)).strip(),tail.group(2)]))
        if header:
            race=int(header.group(1))
            if race in races:raise ValueError('duplicate race')
            races[race]={};runner=None;prior=None;continue
        if rq_form.RACE_START.match(line):
            race=None;runner=None;prior=None;continue
        if race is None:continue
        if rq_form.FOOTER.match(line.strip()):runner=None;prior=None;continue
        head=rq_form.RUNNER.match(line)
        if head:
            runner=str(int(head.group(1)));prior=None
            if runner in races[race]:raise ValueError('duplicate saddlecloth')
            races[race][runner]=[];continue
        if runner is None:continue
        if line.lstrip().startswith('Trial'):prior=None;continue
        start=rq_form.START.match(line)
        if start:
            prior=None;c['start_headers']+=1
            if not start.group(1).isdigit():continue
            try:
                d=date(int(start.group(8)),int(start.group(7)),int(start.group(6)))
                field=int(start.group(2));dist=int(start.group(4))
            except ValueError:continue
            if d>=day:c['nonprior_excluded']+=1;continue
            if not 3<=field<=40 or dist<=800:continue
            prior=(d,field,dist);c['eligible_prior_headers']+=1
        if 'In Running:' not in line:continue
        if prior is None:c['unlinked_or_ineligible_position_lines']+=1;continue
        d,field,dist=prior;prior=None
        match=RANK.search(line)
        if not match:c['invalid_position_layout']+=1;continue
        rank=match.group(2)
        if not rank or not 1<=int(rank)<=field:c['missing_800m_rank']+=1;continue
        races[race][runner].append((d,(int(rank)-1)/(field-1)));c['valid_800m_prior_records']+=1
    return races,c

def aggregate(races,c):
    by_race={};c['races']=len(races)
    for race,runners in sorted(races.items()):
        local=Counter(declarations=len(runners))
        for rows in runners.values():
            days=Counter(d for d,_ in rows)
            values=[v for d,v in sorted(rows) if days[d]==1][-4:]
            if len(values)>=2:
                # This produces a pace diagnostic, NOT a win or place probability.
                estimate=sum((i+1)*v for i,v in enumerate(values))/sum(range(1,len(values)+1))
                assert 0<=estimate<=1
                local['two_plus']=local['two_plus']+1
            elif values:local['one_prior']+=1
            else:local['none']+=1
        c.update(local);by_race[str(race)]=dict(local)
    return dict(counts=dict(c),by_race=by_race,source='RQ published future form guide',final_starter_certified=0,selection_weight_applied=False)

def main():
    sample='1 01:15PM TEST 1100M\n01. Sample  (1) 55 Rider\n1-8 TEST 1000 Good4 20/12/2026 BM60 (Race 1)\n prior details In Running: /2/3\n2-8 TEST 1000 Good4 19/12/2026 BM60 (Race 1)\n prior details In Running: /3/4\n1-8 TEST 1000 Good4 22/12/2026 BM60 (Race 1)\n In Running: /1/1'
    races,c=parse(sample,DAY)
    assert aggregate(races,c)['counts']['two_plus']==1 and c['nonprior_excluded']==1
    status,raw=get(URL,0)
    if status!=200:
        print(json.dumps({'source_http_status':status,'scope':'canonical RQ guide via existing acquisition client'}))
        sys.exit(1)
    if len(raw)>15_000_000 or not raw.startswith(b'%PDF'):raise ValueError('source format')
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'guide.pdf';p.write_bytes(raw)
        text=subprocess.run(['pdftotext','-layout',str(p),'-'],check=True,capture_output=True,timeout=30).stdout.decode('utf-8','replace')
    if 'Mackay Form Guide' not in text or not rq_form.is_race_meeting(text):raise ValueError('meeting source')
    races,c=parse(text,DAY)
    result=aggregate(races,c)
    result['guide_sha256']=hashlib.sha256(raw).hexdigest()
    result['expected_card_races']=8
    result['guide_complete_race_headers']=set(races)==set(range(1,9))
    print(json.dumps(result,sort_keys=True))

if __name__=='__main__':
    try:main()
    except Exception as e:
        print(json.dumps({'error_class':type(e).__name__}))
        raise SystemExit(1)
