"""Scoped FORM-02 metadata coverage only; no result labels or model access."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import gzip
import hashlib
import json
import math
import os
import re
from zoneinfo import ZoneInfo

ARCHIVE = "be288c1d6e02cfce418fe2c1f85811fd73962634"
EARLIEST = date(2026, 8, 1)
STOP = date(2026, 12, 4)
BRISBANE = ZoneInfo("Australia/Brisbane")
PATH = re.compile(r"pe-results/(\d{4}-\d{2}-\d{2})\.json\.gz\.cms")


def present(row, name):
    value = row.get(name)
    return isinstance(value, str) and bool(value.strip())


def sectional(row):
    value = row.get("last_600m_s")
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def inspect(day, rows, counts, weeks, seen):
    if not isinstance(rows, list):
        raise ValueError("Invalid archive day shape")
    for race in rows:
        stamp = race.get("start_time")
        try:
            time = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        except (AttributeError, ValueError):
            counts["unresolved_race_time"] += 1
            continue
        if time.utcoffset() is None:
            counts["unresolved_race_time"] += 1
            continue
        d = time.astimezone(BRISBANE).date()
        if not EARLIEST <= d < STOP:
            counts["outside_scope"] += 1
            continue
        if race.get("country") != "AU" or race.get("category") not in ("horse", "thoroughbred"):
            counts["not_verified_au_thoroughbred"] += 1
            continue
        key = (str(d), race.get("venue_id") or str(race.get("venue","")).casefold().strip(),
               str(race.get("race_number") or ""))
        if not key[1] or not key[2] or key in seen:
            counts["duplicate_or_unkeyed_race"] += 1
            continue
        seen.add(key)
        week = weeks[str(d-timedelta(days=d.weekday()))]
        current = Counter(races=1)
        field = race.get("runners")
        if isinstance(field,list):
            active = [row for row in field if isinstance(row,dict) and row.get("status") == "ran"]
            current["unknown_status_rows"] = sum(isinstance(row,dict) and row.get("status") not in
                {"ran","scratched","late_scratching","withdrawn","reserve","non_runner"} for row in field)
        else:
            active = []
        current["starters"] = len(active)
        current["races_with_starters"] = bool(active)
        current["race_last600"] = sectional(race)
        if active:
            flags = {
                "jockey": [present(r,"jockey") for r in active],
                "trainer": [present(r,"trainer") for r in active],
                "last600": [sectional(r) for r in active],
                "gear": [bool(r.get("gear_changes") or r.get("gear")) for r in active],
            }
            flags["connections"] = [j and t for j,t in zip(flags["jockey"],flags["trainer"])]
            flags["joint"] = [b and s for b,s in zip(flags["connections"],flags["last600"])]
            for name, entries in flags.items():
                n = sum(entries)
                current[name+"_runners"] = n
                current[name+"_any_races"] = n > 0
                current[name+"_two_races"] = n >= 2
                current[name+"_all_observed_races"] = n == len(active)
                current[name+"_complete_races"] = (n == len(active) and n >= 2
                    and race.get("field_status") == "complete" and not current["unknown_status_rows"])
        counts.update(current)
        week.update(current)


def main():
    if os.getenv("GITHUB_ACTIONS") != "true":
        raise ValueError("Actions only")
    from operations.private_delivery import Sink
    from operations.recovery_check import decryptor

    sink = Sink(branch=ARCHIVE)
    manifest = json.loads(sink.read("pe-results/PROTECTED_COPIES.json"))
    roster = {}
    for row in manifest["files"]:
        match = PATH.fullmatch(row["encrypted_path"])
        if match:
            day = date.fromisoformat(match[1])
            if EARLIEST <= day < STOP:
                if day in roster:
                    raise ValueError("Duplicate archive day")
                roster[day] = row
    if not roster:
        raise ValueError("Missing scoped archive days")
    decrypt, cleanup = decryptor(os.environ["MONTY_RECOVERY_KEY"],os.environ["MONTY_RECOVERY_PASSPHRASE"])
    counts, weeks, seen = Counter(), defaultdict(Counter), set()
    try:
        for day,row in sorted(roster.items()):
            weeks[str(day-timedelta(days=day.weekday()))]["files"] += 1
            encrypted = sink.read(row["encrypted_path"])
            if hashlib.sha256(encrypted).hexdigest() != row["cipher_sha256"]:
                raise ValueError("Cipher digest mismatch")
            data = decrypt(encrypted)
            if hashlib.sha256(data).hexdigest() != row["plaintext_sha256"]:
                raise ValueError("Recovery digest mismatch")
            inspect(day,json.loads(gzip.decompress(data)),counts,weeks,seen)
    finally:
        cleanup()
    print(json.dumps(dict(archive=ARCHIVE, files=len(roster), first=str(min(roster)),last=str(max(roster)),
                          totals=dict(counts),weeks={k:dict(v) for k,v in sorted(weeks.items())})))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("FORM-02 coverage audit failed; restricted data withheld") from None
