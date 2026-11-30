"""Research only: paired frozen-engine ablation on the retained June 2025 archive."""
import csv
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd

MANIFEST = "99485842dc4d120f9c6f930889d42a6a317cfe9b6db2c6b5799a3e1063948c20"
V7_MODEL = "c7e42a414fc672539ed6a6403e9902f5cb3349d699b7d5d78547ba5c8db3f324"
PRIOR = ("days_since_run_log", "resuming_60d", "quick_backup_7d",
         "distance_change_km", "up_200m", "down_200m")
GROUPS = {
    "retained_form": ("observed_starts_log", "observed_win_rate", "observed_market_residual",
                      "year_starts_log", "year_win_rate", "year_market_residual",
                      "last3_win_rate", "last5_win_rate", "last3_market_residual",
                      "last5_market_residual"),
    "track_distance_going": ("track_win_residual", "distance_win_residual",
                             "track_distance_residual", "going_win_residual"),
    "connection_residuals": ("jockey_year_residual", "jockey_90d_residual",
                             "trainer_year_residual", "trainer_90d_residual",
                             "jockey_trainer_residual", "horse_jockey_residual"),
    "prior_start": PRIOR,
    "class_connection_changes": ("benchmark_class", "benchmark_class_change",
                                 "jockey_changed", "trainer_changed"),
}


def run(archive, v7_model, register):
    from v7.core import predict
    model_bytes = Path(v7_model).read_bytes()
    if hashlib.sha256(model_bytes).hexdigest() != V7_MODEL:
        raise ValueError("V7 model hash mismatch")
    v7 = json.loads(model_bytes)
    with Path(register).open(newline="") as source:
        rows = list(csv.DictReader(source))
    root_prefix = "monty_v6/"
    with ZipFile(archive) as source, TemporaryDirectory() as work:
        raw = source.read(root_prefix + "artifact_hashes.json")
        if hashlib.sha256(raw).hexdigest() != MANIFEST:
            raise ValueError("V6 manifest hash mismatch")
        manifest = json.loads(raw)
        root = Path(work)
        (root / "artifact_hashes.json").write_bytes(raw)
        for name, expected in manifest.items():
            raw = source.read(root_prefix + name)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError(f"V6 artifact hash mismatch: {name}")
            target = (root / name).resolve()
            if not target.is_relative_to(root):
                raise ValueError("Unsafe artifact path")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        sys.path.insert(0, str(root))
        from monty.scoring import score_features
        with np.load(root / "results/frozen_feature_matrix.npz", allow_pickle=False) as matrix:
            X, names = matrix["X"], matrix["names"].tolist()
        labels = pd.read_csv(root / "results/development_features.csv.gz",
                             dtype={"market_id": str})
        joined = pd.read_csv(root / "results/joined_development_runners.csv.gz",
                             dtype={"WIN_MARKET_ID": str})
        left = labels[["date", "market_id", "runner", "outcome_y"]]
        right = joined[["date", "WIN_MARKET_ID", "SELECTION_NAME", "y"]]
        right.columns = left.columns
        if not left.equals(right) or not np.allclose(labels[names], X, equal_nan=True):
            raise ValueError("Archive matrix and labels are not aligned")
        if len(rows) != 55 or {r["feature"] for r in rows} != set(names) or v7["names"] != names:
            raise ValueError("Feature schema mismatch")
        if not v7["calibration_end"] < "2025-06-01":
            raise ValueError("Replay period does not follow V7 calibration")
        keep = labels.date.between("2025-06-01", "2025-06-15") & joined.STATE_CODE.isin(
            ["ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA"])
        data = labels.loc[keep].reset_index(drop=True)
        X = X[keep.to_numpy()]
        races = data.market_id.to_numpy()
        base = joined.loc[keep, "market_probability"].to_numpy()
        y = data.outcome_y.to_numpy()
        group = pd.factorize(races)[0]
        if (not np.isin(y, [0, 1]).all() or
                not np.allclose(np.bincount(group, weights=y), 1) or
                not np.allclose(np.bincount(group, weights=base), 1)):
            raise ValueError("Incomplete or ambiguous race")
        observed = {r["feature"] for r in rows if r["live_snapshot_observed"] == "True"}
        all_seven = (*PRIOR, "benchmark_class")
        predictions = {"market": base}
        seen_counts = {}
        model6 = json.loads((root / "results/frozen_model.json").read_text())
        active6 = model6["numeric_feature_names"][:43]
        missing = [feature for fields in GROUPS.values() for feature in fields]
        expected = {row["feature"] for row in rows
                    if row["v6_active"] == "True" and row["live_snapshot_observed"] == "False"}
        if len(missing) != len(set(missing)) or set(missing) != expected:
            raise ValueError("Active missing feature groups do not match register")
        experiments = {
            "sparse": (), "prior": PRIOR, "seven": all_seven, "all_missing": missing,
            **{f"block_{name}": fields for name, fields in GROUPS.items() if fields != PRIOR},
            **{f"only_{name}": (name,) for name in all_seven},
        }
        # Joint masks test complementarity of existing frozen inputs, without
        # adding interaction terms or selecting a new fit on this cohort.
        joint_blocks = {
            "joint_horse_suitability": ("block_retained_form", "block_track_distance_going"),
            "joint_connections_class": ("block_connection_residuals", "block_class_connection_changes"),
            "joint_prior_class": ("prior", "block_class_connection_changes"),
        }
        for name, (first, second) in joint_blocks.items():
            experiments[name] = (*experiments[first], *experiments[second])
        for name, additions in experiments.items():
            fields = observed.union(additions)
            inputs = np.where([f in fields for f in names], X, np.nan)
            seen_counts[name] = float(np.isfinite(inputs[:, [names.index(f) for f in active6]]).sum(axis=1).mean())
            predictions[f"v6_{name}"] = score_features(inputs, names, base, races, root=root)
            predictions[f"v7_{name}"] = predict(v7, inputs, base, races)
        wins = y == 1
        per_race_loss = {}
        scores = {}
        for name, probabilities in predictions.items():
            series = pd.Series(probabilities)
            top = series.groupby(races, sort=False).idxmax()
            winners_rank = series.groupby(races, sort=False).rank(method="average", ascending=False)[wins]
            losses = -np.log(probabilities[wins])
            per_race_loss[name] = losses
            scores[name] = dict(log_loss=float(losses.mean()),
                brier_per_race=float(np.square(probabilities - y).sum() / wins.sum()),
                top_pick_strike=float(y[top.to_numpy()].mean()),
                average_winner_rank=float(winners_rank.mean()))
        dates = data.loc[wins, "date"].to_numpy()
        blocks = np.unique(dates)
        rng = np.random.default_rng(20261130)
        samples = rng.integers(len(blocks), size=(5000, len(blocks)))
        intervals = {}
        for name in predictions:
            if name == "market" or name.endswith("_sparse"):
                continue
            engine = name.split("_", 1)[0]
            experiment = name.removeprefix(f"{engine}_")
            comparators = ["market", f"{engine}_sparse"]
            comparators.extend(f"{engine}_{part}" for part in joint_blocks.get(experiment, ()))
            for comparator in comparators:
                delta = per_race_loss[name] - per_race_loss[comparator]
                sums = np.array([delta[dates == day].sum() for day in blocks])
                counts = np.array([(dates == day).sum() for day in blocks])
                boot = sums[samples].sum(axis=1) / counts[samples].sum(axis=1)
                intervals[f"{name}_minus_{comparator}"] = [float(delta.mean()), *np.quantile(boot, [.025, .975]).tolist()]
        return dict(races=int(wins.sum()), runners=len(y), days=len(blocks),
                    v6_hashes=len(manifest), mean_observed_v6_active=seen_counts,
                    archive_finite={f: int(np.isfinite(X[:, names.index(f)]).sum()) for f in missing},
                    scores=scores, log_loss_delta_day_bootstrap=intervals,
                    benchmark_increment_max={v: float(np.abs(predictions[v+"_prior"]-predictions[v+"_seven"]).max()) for v in ("v6", "v7")})


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), indent=2))
