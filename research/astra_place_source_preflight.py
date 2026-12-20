"""Owner-local source preflight. Existing pinned archives only; no Betfair API,
new data acquisition, historical outcomes, external outputs or eligibility grant.
Synthetic tests can execute anywhere. Live mode is local Windows console only.
"""
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

DAYS = ("2020-06-10", "2020-06-13", "2021-06-09", "2021-06-12",
        "2022-06-08", "2022-06-11")
BF = "c5a6aa27b90c3ae295473e848b2eba597f8e13ee"
KR = "46bab9ea8b27ee78ebcecda5d630415249b9d00f"
AU = frozenset("QLD NSW VIC SA WA TAS NT ACT".split())
REQUIRED = frozenset(("PLACE_MARKET_ID", "LOCAL_MEETING_DATE", "TRACK",
    "RACE_NO", "STATE_CODE", "SELECTION_NAME", "TAB_NUMBER", "SELECTION_ID"))
# Presence only, fixed possible field spellings. No value read or clock certification.
CLOCK_KEYS = frozenset(("actualoff", "actualofftime", "actualstart",
    "actualstarttime", "actualjumptime", "actualjump", "jumpedat",
    "offtime", "raceactualstart", "startedat"))
BRISBANE = timezone(timedelta(hours=10))
CSV_CAP = 8 * 1024 * 1024


def norm(x):
    return re.sub(r"[^a-z0-9]", "", x.lower()) if type(x) is str else ""


def horse(x):
    if type(x) is not str:
        return ""
    return norm(re.sub(r"\([A-Za-z]{2,3}\)\s*$", "", re.sub(r"^\s*\d+\.\s*", "", x)))


def positive(x):
    if type(x) not in (str, int):
        return None
    s = str(x).strip()
    return int(s) if re.fullmatch(r"[1-9][0-9]{0,14}", s) else None


def day_text(x):
    if type(x) is not str:
        return ""
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(x, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def csv_groups(raw, manifest, year):
    """Check source bytes then project only explicit identity columns.
    Never address WIN_RESULT, PLACE_RESULT, odds or finishing positions.
    """
    if year not in (2020, 2021, 2022) or type(raw) is not bytes or len(raw) > CSV_CAP:
        raise ValueError("CSV_SCOPE")
    if (hashlib.sha256(raw).hexdigest() != manifest.get("sha256")
            or len(raw) != manifest.get("bytes") or raw.count(b"\n") != manifest.get("rows")):
        raise ValueError("CSV_MANIFEST")
    rd = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    headers = rd.fieldnames or []
    if not REQUIRED <= set(headers) or len(headers) != len(set(headers)):
        raise ValueError("CSV_IDENTITY_SCHEMA")
    groups = defaultdict(list)
    for row in rd:
        if None in row or None in row.values():
            raise ValueError("CSV_ROW_WIDTH")
        d = day_text(row["LOCAL_MEETING_DATE"])
        if d not in DAYS or not d.startswith(str(year)):
            continue
        if row["STATE_CODE"].upper() not in AU:
            continue
        if row.get("RACING_TYPE") not in ("Thoroughbred", "", None):
            continue
        mid, track, race = row["PLACE_MARKET_ID"].strip(), norm(row["TRACK"]), positive(row["RACE_NO"])
        if not re.fullmatch(r"1\.[0-9]+", mid) or not track or not race:
            continue
        groups[(d, track, race, mid)].append((positive(row["TAB_NUMBER"]),
            horse(row["SELECTION_NAME"]), positive(row["SELECTION_ID"])))
    return groups


def inspect_day(day, groups, results, meetings):
    """Diagnostic counts only: a candidate is never a verified crosswalk or field."""
    if day not in DAYS:
        raise ValueError("DATE_SCOPE")
    result_index = defaultdict(list)
    count = Counter()
    for r in results:
        if (type(r) is not dict or day_text(r.get("local_date") or r.get("date")) != day
                or str(r.get("race_type", "")).lower() not in ("t", "thoroughbred")):
            continue
        key = (norm(r.get("track")), positive(r.get("race_no")))
        if not all(key):
            continue
        result_index[key].append(r)
        count["result_race_candidates"] += 1
        count["result_clock_key_present"] += int(any(norm(k) in CLOCK_KEYS for k in r))
    for m in meetings:
        if type(m) is not dict:
            continue
        for r in m.get("races") or []:
            if type(r) is not dict:
                continue
            count["meeting_race_candidates"] += 1
            count["meeting_clock_key_present"] += int(any(norm(k) in CLOCK_KEYS for k in r))
            count["meeting_dated_roster_key_present"] += int(
                all(k in r for k in ("declared_at", "runners", "scheduled_start")))
    market_counts = Counter(k[3] for k in groups if k[0] == day)
    race_counts = Counter(k[1:3] for k in groups if k[0] == day)
    for (d, track, race, mid), members in groups.items():
        if d != day:
            continue
        count["place_market_candidates"] += 1
        if market_counts[mid] != 1 or race_counts[(track,race)] != 1:
            count["ambiguous_market_or_race"] += 1
            continue
        hits = result_index.get((track,race), [])
        if len(hits) != 1:
            count["missing_or_ambiguous_race"] += 1
            continue
        count["unique_venue_number_candidates"] += 1
        r = hits[0]
        if not r.get("id"):
            count["missing_race_identity"] += 1
            continue
        # Exact full tab/name agreement, stable source horse ID and explicit
        # scratch status required. Do not infer absent horses or use result rank.
        board = {}
        for tab, nm, sid in members:
            if not tab or not nm or not sid or tab in board:
                board = {}
                break
            board[tab] = (nm, sid)
        roster = {}
        for h in r.get("runners") or []:
            if type(h) is not dict:
                roster = {}
                break
            tab, nm = positive(h.get("tab_number")), horse(h.get("name"))
            hid, scratch = h.get("horse_id"), h.get("is_scratched")
            if not tab or not nm or not hid or type(scratch) is not bool or tab in roster:
                roster = {}
                break
            roster[tab] = (nm, scratch)
        if (not board or not roster or set(board) != set(roster)
                or len({v[1] for v in board.values()}) != len(board)
                or any(board[t][0] != roster[t][0] for t in board)):
            count["roster_not_exact"] += 1
            continue
        count["exact_tab_name_roster_candidates"] += 1
        count["active_roster_gt_three_candidates"] += int(sum(not x[1] for x in roster.values()) > 3)
    # No supplied schema proves actual off, event ID, pre-off declarations,
    # selection-ID applicability to PLACE, or official prior completion.
    return dict(count, verified_actual_off=0, verified_market_event_rosters=0,
                eligible_fields=0, download_authorised=False)


def checked_head(path, expected):
    if subprocess.check_output(["git","-C",str(path),"rev-parse","HEAD"],
                               text=True, stderr=subprocess.DEVNULL).strip() != expected:
        raise ValueError("SOURCE_PIN")


def checked_paths(path, paths):
    output = subprocess.check_output(["git","-C",str(path),"status","--porcelain",
        "--untracked-files=all","--",*paths], stderr=subprocess.DEVNULL)
    if output:
        raise ValueError("SOURCE_WORKTREE_DIRTY")


def local_run(root):
    # No network or file checkout: owner supplies existing local pinned copies.
    from research.astra_extract import read_day
    from operations.recovery_check import decryptor
    kr,bf=root/"kr",root/"bf"
    checked_head(kr, KR)
    checked_head(bf, BF)
    checked_paths(kr, [f"krok/{day}" for day in DAYS])
    checked_paths(bf, [p for year in (2020,2021,2022) for p in (
        f"betfair/ANZ_Thoroughbreds_{year}_06.csv.gz",f"betfair/manifest/{year}-06.json")])
    decrypt,cleanup = decryptor(os.environ["MONTY_RECOVERY_KEY"],
                                os.environ["MONTY_RECOVERY_PASSPHRASE"])
    try:
        report={}
        for year in (2020,2021,2022):
            base=bf/"betfair"
            path=base/f"ANZ_Thoroughbreds_{year}_06.csv.gz"
            meta=base/"manifest"/f"{year}-06.json"
            if path.resolve()!=path or meta.resolve()!=meta:
                raise ValueError("SOURCE_PATH")
            manifest=json.loads(meta.read_bytes())
            with gzip.open(path,"rb") as f:
                raw=f.read(CSV_CAP+1)
            groups=csv_groups(raw,manifest,year)
            for day in DAYS:
                if not day.startswith(str(year)):
                    continue
                results,meetings=read_day(root,date.fromisoformat(day),decrypt,Counter())
                report[day]=inspect_day(day,groups,results,meetings)
        return report
    finally:
        cleanup()


def main():
    # No Actions logs or external agents; print only locally to owner console.
    # After-hours window, no scheduled jobs, no automatic dispatch.
    if (sys.platform!="win32" or os.environ.get("GITHUB_ACTIONS")
            or os.environ.get("MONTY_ASTRA_OWNER_LOCAL")!="on"
            or not sys.stdout.isatty() or len(sys.argv)!=2
            or not 21<=datetime.now(BRISBANE).hour<=23):
        print("BLOCKED: OWNER_LOCAL_AFTER_HOURS_ONLY")
        return 1
    try:
        print(json.dumps(local_run(Path(sys.argv[1]).resolve()),sort_keys=True))
    except Exception:
        print("BLOCKED: LOCAL_SOURCE_OR_SCHEMA_CHECK")
        return 1
    return 0


class Tests(unittest.TestCase):
    def setUp(self):
        self.day=DAYS[0]
        self.key=(self.day,"testtrack",1,"1.123")
        self.groups={self.key:[(i,"horse"+str(i),i+100) for i in range(1,6)]}
        self.race=dict(local_date=self.day,track="Test Track",race_no=1,
            race_type="thoroughbred",id="R1",actual_start_time="DO NOT READ",
            runners=[dict(tab_number=i,name="Horse "+str(i),horse_id=str(i),
                is_scratched=False,finish_position="DO NOT READ") for i in range(1,6)])
    def test_candidate_not_verified(self):
        out=inspect_day(self.day,self.groups,[self.race],[])
        self.assertEqual(out["exact_tab_name_roster_candidates"],1)
        self.assertEqual(out["result_clock_key_present"],1)
        self.assertEqual(out["verified_actual_off"],0)
        self.assertFalse(out["download_authorised"])
        self.assertNotIn("DO NOT READ",repr(out))
    def test_ambiguous_race(self):
        out=inspect_day(self.day,self.groups,[self.race,self.race],[])
        self.assertEqual(out["missing_or_ambiguous_race"],1)
    def test_unknown_scratching(self):
        self.race["runners"][0]["is_scratched"]=None
        self.assertEqual(inspect_day(self.day,self.groups,[self.race],[])["roster_not_exact"],1)
    def test_duplicate_market(self):
        self.groups[(self.day,"othertrack",1,"1.123")]=self.groups[self.key]
        self.assertEqual(inspect_day(self.day,self.groups,[self.race],[])["ambiguous_market_or_race"],2)
    def test_no_target_day(self):
        with self.assertRaisesRegex(ValueError,"DATE_SCOPE"):
            inspect_day("2023-01-01",{},[],[])
    def test_csv_no_outcome_access(self):
        cols=list(sorted(REQUIRED))+["WIN_RESULT","PLACE_RESULT"]
        row=dict(PLACE_MARKET_ID="1.123",LOCAL_MEETING_DATE=self.day,TRACK="Test Track",
            RACE_NO="1",STATE_CODE="QLD",SELECTION_NAME="1. Horse 1",TAB_NUMBER="1",
            SELECTION_ID="101",WIN_RESULT="DO NOT READ",PLACE_RESULT="DO NOT READ")
        raw=(",".join(cols)+"\n"+",".join(row[k] for k in cols)+"\n").encode()
        meta=dict(sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),rows=2)
        self.assertEqual(csv_groups(raw,meta,2020)[self.key],[(1,"horse1",101)])
        with self.assertRaisesRegex(ValueError,"CSV_MANIFEST"):
            csv_groups(raw,dict(meta,rows=3),2020)
    def test_approx_clock_not_certified(self):
        self.race.pop("actual_start_time")
        self.race["scheduled_start"]="DO NOT READ"
        out=inspect_day(self.day,self.groups,[self.race],[])
        self.assertEqual(out["result_clock_key_present"],0)
        self.assertEqual(out["verified_actual_off"],0)


if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    else:
        raise SystemExit(main())
