"""Reuse pinned official sectionals; inspect only RaceSummary start-tag metadata.
No rank, horse, finish, margin, time-series or result fields are inspected.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

DAY = re.compile(r"202[23]-\d{2}-\d{2}")
RATING = re.compile(r"(?i)\b(?:Firm|Good|Soft|Heavy)\s*\(?([1-9]|10)\)?\b")
CLOCK = re.compile(r"T\d{2}:\d{2}|\b\d{1,2}:\d{2}(?::\d{2})?\b")
RATING_KEYS = {"trackrating","trackcondition","going","trackconditionrating","goingrating","condition"}
ACTUAL_KEYS = {"actualstarttime","actualofftime","actualracestarttime","actualraceofftime","actualjump","actualjumptime"}
CANDIDATE_KEYS = {"eventdate","eventtime","racestart","racestarttime","starttime","offtime","jump","jumptime","raceofftime","scheduledtime","scheduledstarttime","racetime","date","datetime","startdatetime"}

def inspect_xml(raw):
    _,root=next(ET.iterparse(io.BytesIO(raw),events=("start",)))
    if root.tag.rsplit("}",1)[-1]!="RaceSummary":return None
    a={re.sub(r"[^a-z]","",k.lower()):str(v) for k,v in root.attrib.items()}
    rk=set(a)&RATING_KEYS; ck=set(a)&CANDIDATE_KEYS; ak=set(a)&ACTUAL_KEYS
    rating=any(RATING.search(a[k]) or re.fullmatch(r"(?:[1-9]|10)",a[k].strip()) for k in rk)
    return {"rating_key_present":bool(rk),"rating_value_candidate":rating,
        "clock_candidate":any(CLOCK.search(a[k]) for k in ck),
        "explicit_actual_clock_candidate":any(CLOCK.search(a[k]) for k in ak),
        "rating_and_explicit_actual_clock_candidate":rating and any(CLOCK.search(a[k]) for k in ak),
        "rating_keys":sorted(rk),"clock_keys":sorted(ck|ak)}

def main():
    p=argparse.ArgumentParser();p.add_argument("--manifest",required=True);p.add_argument("--archive",required=True);a=p.parse_args()
    m=json.loads(Path(a.manifest).read_text()); out=defaultdict(Counter); counts=defaultdict(set); rating_days=defaultdict(set); actual_days=defaultdict(set); key_counts=Counter()
    seen=set()
    for r in m["files"]:
        if r["kind"]!="zip" or not DAY.fullmatch(r["day"]):raise ValueError("invalid manifest scope")
        rel=Path(r["path"]); expected=Path("raw/rq-sectionals")/r["day"]
        if rel.parent!=expected or not rel.name.endswith(".zip.gz") or str(rel) in seen:raise ValueError("invalid archive path")
        seen.add(str(rel)); y=r["day"][:4]; s=out[y];s["manifest_zips"]+=1
        try: raw=gzip.decompress((Path(a.archive)/rel).read_bytes())
        except (OSError,EOFError):s["missing_or_invalid_zip"]+=1;continue
        if len(raw)!=r["bytes"] or hashlib.sha256(raw).hexdigest()!=r["sha256"]:s["hash_mismatch"]+=1;continue
        s["hash_verified_zips"]+=1;counts[y].add(r["day"])
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for member in z.infolist():
                if member.is_dir() or not member.filename.lower().endswith(".xml"):continue
                s["xml_members"]+=1
                if member.file_size>20_000_000:s["oversized_xml"]+=1;continue
                try: v=inspect_xml(z.read(member))
                except (ET.ParseError,StopIteration,ValueError):s["invalid_xml"]+=1;continue
                if v is None:s["not_racesummary"]+=1;continue
                s["racesummary_roots"]+=1
                for k in ("rating_key_present","rating_value_candidate","clock_candidate","explicit_actual_clock_candidate","rating_and_explicit_actual_clock_candidate"):s[k]+=int(v[k])
                if v["rating_value_candidate"]:rating_days[y].add(r["day"])
                if v["rating_and_explicit_actual_clock_candidate"]:actual_days[y].add(r["day"])
                key_counts.update("rating:"+k for k in v["rating_keys"])
                key_counts.update("clock:"+k for k in v["clock_keys"])
    report={y:{**dict(out[y]),"dates":len(counts[y]),"rating_candidate_dates":len(rating_days[y]),"rating_and_explicit_actual_clock_candidate_dates":len(actual_days[y]),"certified_preoff_races":0} for y in ("2022","2023")}
    print(json.dumps({"pin":m["pin"],"yearly":report,"root_metadata_key_counts":dict(key_counts),"status":"ROOT_METADATA_ONLY","note":"Neither root event clock nor final rating establishes preoff publication; no outcomes inspected."},sort_keys=True))
if __name__=="__main__":main()
