"""Aggregate-only eligibility audit for A1/A2. No target prices or outcomes."""
from collections import Counter, defaultdict
from datetime import date, datetime
from zoneinfo import ZoneInfo

from research.astra_indices import Start, features


def local_day(value, zone):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        return None
    return value.astimezone(zone).date()


def inspect_runner(horse, starts, day, zone):
    if starts is None:
        return "missing_link", []
    recent, seen = [], set()
    for row in starts:
        when = local_day(row.get("started_at"), zone)
        if when is None or not 2020 <= when.year or when >= day:
            return "date", []
        if (day - when).days > 365:
            continue
        if row.get("ran") is False:
            continue
        if row.get("ran") is not True:
            return "unknown_start", []
        key = row.get("race_id")
        if (not key or key in seen or row.get("horse_id") != horse
                or row.get("identity_verified") is not True):
            return "identity", []
        seen.add(key)
        recent.append((when, row))
    if len({d for d, _ in recent}) != len(recent):
        return "ambiguous_day", []
    if len(recent) < 4:
        return "short_history", []
    selected = []
    for when, row in sorted(recent, key=lambda pair: pair[0])[-4:]:
        known = local_day(row.get("observed_at"), zone)
        if (known is None or known >= day
                or row["observed_at"].timestamp() < row["started_at"].timestamp()):
            return "availability", []
        pos, n = row.get("finish"), row.get("starters")
        if (row.get("result_verified") is not True or type(pos) is not int
                or type(n) is not int or n < 2 or not 1 <= pos <= n):
            return "rank_or_size", []
        selected.append(Start(when, known, pos, n))
    return "eligible", selected


def audit(fields, *, verified_manifest=False):
    """Input must contain all prior starts including missing ranks, never target results.
    Manifest certifies AU TB scope, history completeness and venue time zones.
    """
    if verified_manifest is not True:
        raise ValueError("development manifest required")
    years, seen = defaultdict(Counter), set()
    for field in fields:
        day = field["day"]
        if type(day) is not date or not 2020 <= day.year <= 2022:
            raise ValueError("development targets only")
        race = field["race_id"]
        if not race or race in seen:
            raise ValueError("duplicate or missing race")
        seen.add(race)
        zone = ZoneInfo(field["timezone"])
        counts = years[day.year]
        counts["fields"] += 1
        roster = tuple(field["roster"])
        if (field.get("roster_verified") is not True or len(roster) < 2
                or not all(roster) or len(set(roster)) != len(roster)):
            counts["fields_invalid_roster"] += 1
            continue
        counts["runners"] += len(roster)
        admitted = {}
        for horse in roster:
            reason, starts = inspect_runner(horse, field["history"].get(horse), day, zone)
            counts["runner_" + reason] += 1
            if reason == "eligible":
                admitted[horse] = starts
        if len(admitted) != len(roster):
            counts["fields_incomplete"] += 1
            continue
        features(day, roster, admitted, verified=True)
        counts["fields_eligible"] += 1
        counts["runners_in_eligible_fields"] += len(roster)
        counts["day_" + day.isoformat()] += 1
    result = {}
    for year, counts in years.items():
        result[year] = {k: v for k, v in counts.items() if not k.startswith("day_")}
        result[year]["eligible_days"] = sum(k.startswith("day_") for k in counts)
    return result

