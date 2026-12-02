"""Aggregate the existing six-day trial's digest-verified receipts."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


def check(raw, expected):
    if hashlib.sha256(raw).hexdigest() != expected.removeprefix("sha256:"):
        raise ValueError("Receipt or archive checksum mismatch")


def audit(folder):
    days = defaultdict(Counter)
    races = defaultdict(list)
    blockers = Counter()
    verified = []
    for path in sorted(folder.glob("*.json")):
        if not path.stem.isdigit():
            continue
        for artifact in json.loads(path.read_text())["artifacts"]:
            aid = str(artifact["id"])
            with (folder / (aid + ".zip")).open("rb") as raw:
                if hashlib.file_digest(raw, "sha256").hexdigest() != artifact["digest"].split(":")[1]:
                    raise ValueError(f"Artifact checksum mismatch: {aid}")
            with ZipFile(folder / (aid + ".zip")) as source:
                receipt, = [name for name in source.namelist() if name.endswith("receipt.json")]
                raw = source.read(receipt)
                check(raw, source.read(receipt.removesuffix(".json") + ".sha256").decode().split()[0])
                row = json.loads(raw)
                if row["trial_id"] != "PE-AU-20261126-6D":
                    raise ValueError("Incorrect trial")
            day = days[row["date"]]
            day[row["phase"]] += 1
            day[row["status"]] += 1
            day["measured_pe_credits"] += row.get("usage", {}).get("measured_credits", 0)
            day["unknown_cost_attempts"] += row.get("usage", {}).get("unknown_cost_attempts", 0)
            day["official_settlements"] += row.get("official_settlements", 0)
            day["provider_final_inventory"] += row.get("inventory", {}).get("statuses", {}).get("final", 0)
            verified.append({"artifact_id": aid, "run_id": int(path.stem), "digest": artifact["digest"]})
            if row["phase"] != "capture":
                continue
            pair_lag = row.get("pair_request_start_delay_seconds")
            race = row["race"]
            before_jump = datetime.fromisoformat(artifact["created_at"]) < datetime.fromisoformat(race["start_time"])
            timely = type(pair_lag) in (int, float) and 0 <= pair_lag <= 30 and before_jump
            day["timely"] += int(timely)
            day["finished_before_jump"] += int(row.get("pre_jump_finished") is True)
            day["krok_http_200"] += int(row.get("krok", {}).get("status") == 200)
            for source, key in (("first", "pe"), ("second", "krok")):
                matched = row.get("comparison", {}).get(source, {}).get("clocks", {}).get("observation_at", {})
                day[key + "_paired_observed"] += matched.get("count", 0)
                day[key + "_paired_under_300"] += matched.get("under_300_seconds", 0)
            day["verified_direct_book_entries"] += sum(x.get("race_parse_verified") is True
                                                       for x in row.get("direct_bookmakers", []))
            day["provider_identity_reconciled"] += int(row.get("acceptance_reconciliation", {}).get("reconciled") is True)
            day["authority_verified"] += int(row.get("authority", {}).get("verified") is True)
            day["admitted"] += sum(r.get("cohort_admitted", False) for r in row.get("prospective_records", []))
            for record in row.get("prospective_records", []):
                blockers.update(record.get("blockers", []))
            for model, result in row.get("models", {}).items():
                day[model + "_" + result["status"]] += 1
            prices = row.get("puntersedge_prices", {})
            for book in ("tab", "sportsbet"):
                day[book + "_windows"] += int(book in prices.get("bookmakers", {}))
            observations = prices.get("clocks", {}).get("observation_at", {})
            day["observed_under_300"] += observations.get("under_300_seconds", 0)
            day["observations"] += observations.get("count", 0)
            races[(row["date"], race["venue"], race["race_number"])].append(
                [row["minutes_before_jump"], timely, row["status"], row.get("pre_jump_finished")])
    return {"by_day": dict(days), "races": [{"date": k[0], "venue": k[1], "race": k[2], "windows": sorted(v)}
                                            for k, v in sorted(races.items())],
            "prospective_blockers": dict(blockers), "verified_artifacts": verified}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("artifact_directory", type=Path)
    print(json.dumps(audit(p.parse_args().artifact_directory), indent=2))
