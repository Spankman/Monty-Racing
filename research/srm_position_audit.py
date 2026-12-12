"""Aggregate-only matched SRM replay of receipt-verified historical selections."""
from collections import Counter, defaultdict
import argparse
import json
import math
from pathlib import Path
import random

MATRIX = {
    2: [(2, 2), (3, 3), (4, 4), (2, 3), (2, 4)],
    3: [(3, 3, 3), (4, 4, 4), (5, 5, 5), (2, 3, 4), (3, 4, 4)],
    4: [(4, 4, 4, 4), (5, 5, 5, 5), (6, 6, 6, 6), (2, 3, 4, 5)],
}


def distinct(rows):
    unique = {}
    for row in rows:  # input already ordered by publication time
        key = row["race"], tuple(sorted(row["numbers"]))
        unique.setdefault(key, row)
    return list(unique.values())


def first(rows, strict):
    slots = {}
    counts = Counter()
    for r in sorted(rows, key=lambda r: (r["publication"] or r["t"], r["race"])):
        if strict and not r["publication"]:
            counts["publication_unknown"] += 1
            continue
        if r["publication"] and r["publication"] >= r["jump"]:
            counts["published_after_scheduled_start"] += 1
            continue
        key = r["race"], r["model"], r["source"], r["kind"]
        earlier = slots.setdefault(key, r)
        if earlier is not r:
            counts["repeat" if earlier["numbers"] == r["numbers"] else "revision"] += 1
    return list(slots.values()), dict(counts)


def wilson(won, n):
    if not n:
        return None
    z = 1.959964
    p = won / n
    den = 1 + z*z/n
    mid = (p + z*z/(2*n))/den
    half = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n))/den
    return [max(0, mid-half), min(1, mid+half)]


def paired_days(days):
    if len(days) < 3:
        return None
    rng = random.Random(20261213)
    values = list(days.values())
    stats = []
    for _ in range(4000):
        sample = rng.choices(values, k=len(values))
        stats.append(sum(gain for gain, _ in sample)/sum(n for _, n in sample))
    stats.sort()
    return [stats[99], stats[3899]]


def test(rows, limits):
    outcomes = Counter()
    worst = streak = 0
    days = defaultdict(lambda: [0, 0])
    for row in sorted(rows, key=lambda r: (r["jump"], r["race"])):
        if len(row["numbers"]) != len(limits):
            continue
        if row["why"]:
            outcomes[row["why"]] += 1
            continue
        if row["field"] <= max(limits):
            outcomes["automatic_qualifier"] += 1
            continue
        positions = row["positions"]
        hit = all(pos <= cap for pos, cap in zip(positions, limits))
        base_hit = all(pos <= len(limits) for pos in positions)
        outcomes["tested"] += 1
        outcomes["won"] += int(hit)
        outcomes["lost"] += int(not hit)
        outcomes["benchmark_won"] += int(base_hit)
        streak = 0 if hit else streak + 1
        worst = max(worst, streak)
        days[row["day"]][0] += int(hit) - int(base_hit)
        days[row["day"]][1] += 1
    n, won, base = (outcomes.pop(k, 0) for k in ("tested", "won", "benchmark_won"))
    return dict(limits=limits, tested=n, won=won, lost=outcomes.pop("lost", 0), benchmark_won=base,
                additional_wins=won-base, strike=won/n if n else None,
                improvement=(won-base)/n if n else None, longest_losing_sequence=worst,
                wilson_95=wilson(won,n), paired_day_95=paired_days(days), excluded_and_unverified=dict(outcomes))


def report(rows, strict):
    admitted, removed = first(rows, strict)
    primary = [r for r in admitted if r["source"] != "baseline"]
    groups = {"Consolidated": distinct(primary),
              "V6": distinct([r for r in primary if r["model"] == "V6"]),
              "V7": distinct([r for r in primary if r["model"] == "V7"]),
              "Daily": distinct([r for r in primary if r["source"] != "individual"]),
              "Individual": distinct([r for r in primary if r["source"] == "individual"]),
              "Baseline diagnostics": distinct([r for r in admitted if r["source"] == "baseline"])}
    strategies = sum(MATRIX.values(), [])
    tables = {name: [test(group, limits) for limits in strategies] for name, group in groups.items()}
    cohorts = groups["Consolidated"]
    breakdown = {}
    for label, bucket in {
        "period": lambda r: r["day"][:7],
        "class": lambda r: r["class_name"] or "unknown",
        "qualification": lambda r: r["qualification"] or "unknown",
        "field": lambda r: "unknown" if not r["field"] else "2–6" if r["field"] <= 6 else
                          "7–10" if r["field"] <= 10 else "11+",
    }.items():
        bins = defaultdict(list)
        for row in cohorts:
            bins[bucket(row)].append(row)
        breakdown[label] = {k: [test(v, limits) for limits in strategies] for k,v in bins.items()}
    singles = {}
    for label, take in {
        "Best bet": lambda r: r["source"] != "sweet_spot" and r["kind"] == "best",
        "Roughie": lambda r: r["kind"] == "roughie",
        "Sweet Spot": lambda r: r["source"] == "sweet_spot",
    }.items():
        leaders = distinct([dict(r, numbers=r["numbers"][:1], positions=r["positions"][:1])
                            for r in primary if take(r)])
        singles[label] = [test(leaders, (cap,)) for cap in range(1,6)]
    return dict(tables=tables, singles=singles, breakdown=breakdown, removals=removed,
                strict_publication=strict, first_slots=len(admitted))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("verified_join", type=Path)
    cli.add_argument("--capture-time-sensitivity", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(json.loads(args.verified_join.read_text()), not args.capture_time_sensitivity),
                     indent=2, sort_keys=True))
