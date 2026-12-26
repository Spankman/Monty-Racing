"""Wet-track historical source gate. Aggregate metadata only, no target/runner output."""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
from research.rq_stewards import ReportHTML, lines, RACE

DAY = re.compile(r"202[0-3]-\d{2}-\d{2}")
RATING = re.compile(r"(?i)\b(Firm|Good|Soft|Heavy)\s*\(?([1-9]|10)\)?\b")
CLOCK = re.compile(r"(?i)\b(?:[01]?\d|2[0-3])[:.]\d{2}\s*(?:a\.?m\.?|p\.?m\.?)?\b")
UPDATE = re.compile(r"(?i)last track rating update|track conditions? update")
CONDITION = re.compile(r"(?i)track\s*(?:rating|condition)")
CHANGE = re.compile(r"(?i)\b(?:upgraded|downgraded|changed|rated|declared)\b")
BEFORE = re.compile(r"(?i)\b(?:prior to (?:the )?(?:commencement|start) of racing|before (?:the )?first race|prior to race\s*1)\b")

def markers(raw):
    html=ReportHTML()
    html.feed(raw.decode("utf-8","replace"))
    page=lines(html.page)
    report=lines(html.body)
    first=next((i for i,line in enumerate(report) if RACE.fullmatch(line)),len(report))
    header=report[:min(first,35)]
    # Header-only; page lines restricted to explicitly labeled update markers.
    update_lines=[line for line in page if UPDATE.search(line)]
    timed_update=any(CLOCK.search(line) for line in update_lines)
    # Some layouts put timestamp in the next line. Count only a potential marker, not preoff proof.
    for i,line in enumerate(page[:-1]):
        if UPDATE.search(line) and CLOCK.search(page[i+1]):
            timed_update=True
    condition_lines=[line for line in header if CONDITION.search(line) or CHANGE.search(line)]
    timed_rating=any(RATING.search(line) and CLOCK.search(line) for line in condition_lines)
    explicitly_before=any(RATING.search(line) and BEFORE.search(line) for line in condition_lines)
    return timed_update,timed_rating,explicitly_before

def run(root):
    root=Path(root).resolve()
    stats=defaultdict(Counter); dates=defaultdict(set); wet_dates=defaultdict(set)
    if not (root/"stewards").is_dir(): raise ValueError("missing archive prefix")
    for folder in sorted((root/"stewards").iterdir()):
        if not folder.is_dir(): continue
        if not DAY.fullmatch(folder.name): raise ValueError("unadmitted date")
        year=folder.name[:4]
        for p in sorted(folder.glob("*.json")):
            doc=json.loads(p.read_bytes())
            if doc.get("date")!=folder.name: raise ValueError("metadata date mismatch")
            s=stats[year]; s["reports"]+=1;dates[year].add(folder.name)
            rating=RATING.fullmatch(str(doc.get("header",{}).get("track_rating","")).strip())
            if rating:
                s["numeric_turf_header"]+=1
                s["historical_header_"+rating[1].lower()]+=1
                n=int(rating[2])
                if n>=5:
                    s["soft5_plus_header"]+=1;wet_dates[year].add(folder.name)
                if n>=6:s["soft6_plus_header"]+=1
            if doc.get("source_published_at"): s["source_publication_field_present"]+=1
            # Race keys count is only rough upper bound: sparse commented races, NOT a certified roster.
            s["commented_race_keys"]+=len(doc.get("races",{}))
            rel=Path(str(doc.get("raw_path","")))
            expected=Path("raw/rq-stewards")/folder.name
            if rel.parent!=expected or not rel.name.endswith(".html.gz"):
                s["raw_path_missing_or_invalid"]+=1;continue
            try:raw=gzip.decompress((root/rel).read_bytes())
            except (OSError,EOFError):
                s["raw_unreadable"]+=1;continue
            if hashlib.sha256(raw).hexdigest()!=doc.get("sha256"):
                s["hash_mismatch"]+=1;continue
            s["hash_verified"]+=1
            for key,valid in zip(("candidate_update_clock","candidate_timed_rating","candidate_explicit_pre_racing_rating"),markers(raw)):
                s[key]+=int(valid)
    out={}
    for year in ("2020","2021","2022","2023"):
        out[year]={**dict(stats[year]),"reports":stats[year]["reports"],"distinct_dates":len(dates[year]),
                   "soft5_plus_dates":len(wet_dates[year]),"certified_preoff_races":0}
    print(json.dumps({"yearly":out,"status":"SOURCE_GATE_ONLY","attribution":"Source: Racing Queensland / Queensland Racing Integrity Commission, State of Queensland.","note":"Retrospective markers are not certified preoff; no market or outcomes opened."},sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",required=True);a=p.parse_args();run(a.archive)
