"""Score the independently frozen Plan B holdout, offline and aggregate-only."""
import argparse
from collections import defaultdict
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import mean

ARMS = ("form", "form_market", "market", "v6")
START, END = date(2026, 9, 1), date(2026, 11, 30)


def checked_json(path, expected_sha):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("Frozen input hash mismatch")
    return json.loads(raw)


def rows_for(races, winners):
    if len(races) < 1000 or set(races) != set(winners):
        raise ValueError("Holdout roster mismatch or fewer than 1000 settled races")
    days = set()
    for race_id, race in sorted(races.items()):
        day = date.fromisoformat(race["day"])
        if not START <= day <= END:
            raise ValueError("Race is outside the registered holdout")
        field = sorted(race["runners"].items())
        winner = winners[race_id]
        if len(field) < 2 or winner not in race["runners"]:
            raise ValueError("Incomplete field or incorrect winner identity")
        scores = {}
        for arm in ARMS:
            ps = [(runner_id, row[arm]) for runner_id, row in field]
            if (any(type(p) not in (float, int) or not 0 < p < 1 for _, p in ps)
                    or not math.isclose(sum(p for _, p in ps), 1, rel_tol=0, abs_tol=1e-6)):
                raise ValueError("Invalid whole-field probability vector")
            pick = max(ps, key=lambda item: item[1])[0]
            scores[arm] = (
                -math.log(dict(ps)[winner]),
                sum((p - int(runner_id == winner)) ** 2 for runner_id, p in ps),
                int(pick == winner),
                ps,
            )
        days.add(day)
        yield day, winner, scores
    if len(days) < 60:
        raise ValueError("Fewer than 60 settled Brisbane racing days")


def interval(by_day, alpha, draws=10000):
    """Percentile day-cluster interval, weighting each resample by its races."""
    pairs = [by_day[day] for day in sorted(by_day)]
    rng = random.Random(20261212)
    values = []
    for _ in range(draws):
        sample = rng.choices(pairs, k=len(pairs))
        values.append(sum(s for s, _ in sample) / sum(n for _, n in sample))
    values.sort()
    return [values[int((draws - 1) * q)] for q in (alpha / 2, 1 - alpha / 2)]


def report(races, winners):
    totals = {arm: [] for arm in ARMS}
    calibration = {arm: defaultdict(lambda: [0, 0.0, 0]) for arm in ARMS}
    diffs = {arm: defaultdict(lambda: [0.0, 0]) for arm in ("market", "v6")}
    strike_diffs = {arm: defaultdict(lambda: [0.0, 0]) for arm in ("market", "v6")}
    for day, winner, scores in rows_for(races, winners):
        for arm, (loss, brier, strike, ps) in scores.items():
            totals[arm].append((loss, brier, strike))
            for runner_id, p in ps:
                cell = calibration[arm][min(9, int(p * 10))]
                cell[0] += 1
                cell[1] += p
                cell[2] += int(runner_id == winner)
        for arm in diffs:
            cell = diffs[arm][day]
            cell[0] += scores["form"][0] - scores[arm][0]
            cell[1] += 1
            cell = strike_diffs[arm][day]
            cell[0] += scores["form"][2] - scores[arm][2]
            cell[1] += 1
    loss_intervals = {arm: interval(days, 0.025) for arm, days in diffs.items()}
    if all(bounds[1] < 0 for bounds in loss_intervals.values()):
        verdict = "PRIMARY_PASS"
    elif all(bounds[0] >= 0 for bounds in loss_intervals.values()):
        verdict = "FUTILITY"
    else:
        verdict = "INCONCLUSIVE"
    return {
        "races": len(races),
        "days": len(diffs["market"]),
        "arms": {arm: dict(zip(("log_loss", "brier", "top_pick_win_strike"), map(mean, zip(*values))))
                 for arm, values in totals.items()},
        "calibration": dict(calibration),
        "form_minus_baseline_log_loss_97_5": loss_intervals,
        "form_minus_baseline_strike_95": {arm: interval(days, 0.05) for arm, days in strike_diffs.items()},
        "primary_verdict": verdict,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("predictions", help="Private sorted whole-field forecast map by canonical race ID")
    cli.add_argument("predictions_sha256", help="Previously frozen SHA-256 from #560")
    cli.add_argument("winners", help="Separately verified and released winner map by race ID")
    cli.add_argument("winners_sha256", help="Evaluator's reconciled outcome map SHA-256")
    args = cli.parse_args()
    forecasts = checked_json(args.predictions, args.predictions_sha256)
    winners = checked_json(args.winners, args.winners_sha256)
    print(json.dumps(report(forecasts, winners), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
