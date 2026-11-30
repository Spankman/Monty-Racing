"""Reconcile a saved Monty forecast against independently checked race counts."""

import argparse
import json
from pathlib import Path


def reconcile(forecast, card):
    coverage = forecast["coverage"]
    diagnostics = forecast["provider_acquisition_diagnostics"]
    race_keys = {
        f"{meeting} R{number}"
        for meeting, count in card.items()
        for number in range(1, count + 1)
    }
    board = {
        f"{row['meeting']} R{row['race']}"
        for row in diagnostics["discovered_races"]
    }
    omissions = {
        f"{row['meeting']} R{row['race']}": row["reason"]
        for row in diagnostics["omissions"]
    }
    policy = dict(item.split(": ", 1) for item in coverage["provider_skips"])
    rows = {}
    for race in sorted(race_keys):
        if race in omissions:
            rows[race] = {"stage": "acquisition", "reason": omissions[race]}
        elif race in policy:
            rows[race] = {"stage": "policy", "reason": policy[race]}
        elif race not in board:
            rows[race] = {"stage": "discovery", "reason": "Absent from recorded board"}
    remaining = race_keys - rows.keys()
    scored = coverage["scored_both"]
    return {
        "scheduled": len(race_keys),
        "reported_scored_both": scored,
        "unaccounted_count": len(remaining) - scored,
        "recorded_exceptions": rows,
        "board_outside_supplied_card": sorted(board - race_keys),
        "races_without_recorded_exception": sorted(remaining),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("forecast", type=Path)
    parser.add_argument("card", type=Path, help="JSON mapping meeting name to race count")
    args = parser.parse_args()
    print(json.dumps(reconcile(json.loads(args.forecast.read_text()),
                               json.loads(args.card.read_text())), indent=2))
