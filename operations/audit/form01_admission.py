"""FORM-01 training-date coverage audit. GitHub Actions only for real data."""
import gzip
import hashlib
import json
import os
import re
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ARCHIVE = "be288c1d6e02cfce418fe2c1f85811fd73962634"
FIRST = date(2026, 7, 1)
STOP = date(2026, 11, 1)
BRISBANE = ZoneInfo("Australia/Brisbane")
DATE_PATH = re.compile(r"pe-results/(\d{4}-\d{2}-\d{2})\.json\.gz\.cms")

RUNNER_FIELDS = {
    "horse_ref": ("horse_ref",), "trainer": ("trainer",), "jockey": ("jockey",),
    "barrier": ("barrier", "box"), "weight": ("weight_kg", "carried_kg"),
    "position": ("position", "finish_position"), "margin": ("margin", "margin_l"),
    "runner_last_600": ("last_600m_s",), "sp": ("sp",),
}
RACE_FIELDS = {
    "distance": ("distance_m",), "class": ("race_class",), "going": ("track_condition",),
    "race_last_600": ("last_600m_s",), "result_publication": ("result_published_at", "resulted_at"),
    "distinct_predecision_card": ("predecision_card", "card_snapshot"),
}


def roster(manifest):
    allowed = {}
    for entry in manifest["files"]:
        path = entry["encrypted_path"]
        match = DATE_PATH.fullmatch(path)
        if not match:
            continue
        day = date.fromisoformat(match[1])
        if FIRST <= day < STOP:
            if day in allowed:
                raise ValueError("Duplicate training-date archive entry")
            allowed[day] = entry
    return dict(sorted(allowed.items()))


def summed_fields(item, specs, counts):
    for key, aliases in specs.items():
        if any(item.get(name) not in (None, "") for name in aliases):
            counts[key] += 1


def observe(rows, counts, races, runners, history):
    if not isinstance(rows, list):
        raise ValueError("Unexpected daily results format")
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Unexpected race record")
        stamp = row.get("start_time") or row.get("scheduled_start")
        if not isinstance(stamp, str):
            counts["missing_start_timestamp"] += 1
            continue
        try:
            start = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        except ValueError:
            counts["invalid_start_timestamp"] += 1
            continue
        if start.utcoffset() is None:
            counts["unknown_start_timezone"] += 1
            continue
        if not FIRST <= start.astimezone(BRISBANE).date() < STOP:
            counts["outside_training_boundary"] += 1
            continue
        counts["in_range_results"] += 1
        summed_fields(row, RACE_FIELDS, races)
        field = row.get("runners")
        if not isinstance(field, list):
            counts["missing_runner_list"] += 1
            continue
        for runner in field:
            if isinstance(runner, dict):
                counts["result_runner_records"] += 1
                summed_fields(runner, RUNNER_FIELDS, runners)
                horse = runner.get("horse_ref")
                race_id = row.get("race_id")
                position = runner.get("position", runner.get("finish_position"))
                if (not isinstance(horse, str) or not horse or not race_id
                        or runner.get("status") in {"scratched", "withdrawn"}
                        or not isinstance(position, int) or isinstance(position, bool) or position < 1):
                    continue
                result = row.get("result_published_at") or row.get("resulted_at")
                try:
                    published = datetime.fromisoformat(result.replace("Z", "+00:00"))
                    if published.utcoffset() is None or published <= start:
                        published = None
                except (AttributeError, ValueError):
                    published = None
                history[horse][race_id].append((start, published))


def depth(history):
    output = Counter()
    for races in history.values():
        records = [entries[0] for entries in races.values() if len(entries) == 1]
        output["duplicate_runner_race_rows_excluded"] += sum(len(x) for x in races.values() if len(x) > 1)
        published = sorted(stamp for _, stamp in records if stamp is not None)
        for advertised, _ in records:
            prior = bisect_right(published, advertised - timedelta(seconds=60))
            output["candidate_result_runners"] += 1
            for n in (1, 3, 5):
                output[f"at_least_{n}_earlier_timestamped_results"] += prior >= n
    return dict(output)


def main():
    if os.getenv("GITHUB_ACTIONS") != "true":
        raise SystemExit("Real archive access is restricted to GitHub Actions")
    from operations.private_delivery import Sink
    from operations.recovery_check import decryptor

    sink = Sink(branch=ARCHIVE)
    manifest = json.loads(sink.read("pe-results/PROTECTED_COPIES.json"))
    allowed = roster(manifest)
    if not allowed:
        raise ValueError("No eligible encrypted development dates")
    decrypt, cleanup = decryptor(os.environ["MONTY_RECOVERY_KEY"], os.environ["MONTY_RECOVERY_PASSPHRASE"])
    counts, races, runners = Counter(), Counter(), Counter()
    history = defaultdict(lambda: defaultdict(list))
    try:
        for entry in allowed.values():
            blob = sink.read(entry["encrypted_path"])
            if hashlib.sha256(blob).hexdigest() != entry["cipher_sha256"]:
                raise ValueError("Ciphertext digest mismatch")
            raw = decrypt(blob)
            if hashlib.sha256(raw).hexdigest() != entry["plaintext_sha256"]:
                raise ValueError("Recovered data digest mismatch")
            observe(json.loads(gzip.decompress(raw)), counts, races, runners, history)
    finally:
        cleanup()
    print(json.dumps({
        "status": "coverage_only", "archive": ARCHIVE, "development_dates": len(allowed),
        "first_file_date": str(min(allowed)), "last_file_date": str(max(allowed)),
        "counts": dict(counts), "name_key_history_proxy": depth(history), "race_field_presence": {k: races[k] for k in RACE_FIELDS},
        "result_runner_field_presence": {k: runners[k] for k in RUNNER_FIELDS},
    }, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Do not disclose raw fields, examples, output paths or subprocess stderr.
        raise SystemExit("FORM-01 archive audit failed; restricted data withheld") from None
