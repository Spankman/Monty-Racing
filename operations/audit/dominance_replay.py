"""Fixed-policy retrospective replay. No fitting or production imports."""
import argparse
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


def verified(raw, digest):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Evidence hash mismatch")
    return raw


def replay(archive, model_path):
    from v7.core import predict

    v7 = json.loads(verified(model_path.read_bytes(), V7_MODEL))
    with ZipFile(archive) as source, TemporaryDirectory() as directory:
        root = Path(directory)
        raw_manifest = verified(source.read("monty_v6/artifact_hashes.json"), MANIFEST)
        (root / "artifact_hashes.json").write_bytes(raw_manifest)
        manifest = json.loads(raw_manifest)
        for name, digest in manifest.items():
            target = (root / name).resolve()
            if not target.is_relative_to(root):
                raise ValueError("Unsafe archive path")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(verified(source.read("monty_v6/" + name), digest))
        sys.path.insert(0, str(root))
        from monty.scoring import score_features

        labels = pd.read_csv(root / "results/development_features.csv.gz", dtype={"market_id": str})
        field = pd.read_csv(root / "results/joined_development_runners.csv.gz", dtype={"WIN_MARKET_ID": str})
        with np.load(root / "results/frozen_feature_matrix.npz", allow_pickle=False) as matrix:
            names = matrix["names"].tolist()
            X = matrix["X"]
        left = labels[["date", "market_id", "runner", "outcome_y"]]
        right = field[["date", "WIN_MARKET_ID", "SELECTION_NAME", "y"]]
        right.columns = left.columns
        if not left.equals(right) or not np.allclose(labels[names], X, equal_nan=True):
            raise ValueError("Archive alignment mismatch")
        if names != v7["names"] or not v7["calibration_end"] < "2025-06-01":
            raise ValueError("Incompatible V7 schema or chronological cutoff")
        keep = labels.date.between("2025-06-01", "2025-06-15") & field.STATE_CODE.isin(
            ["ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA"])
        d = field.loc[keep].reset_index(drop=True).copy()
        inputs = X[keep.to_numpy()]
        race_ids = d.WIN_MARKET_ID.to_numpy()
        market = d.market_probability.to_numpy()
        d["V6"] = score_features(inputs, names, market, race_ids, root=root)
        d["V7"] = predict(v7, inputs, market, race_ids)
        for name in ("trainer_90d_residual", "jockey_90d_residual", "last3_win_rate",
                     "distance_change_km", "benchmark_class_change"):
            d[name] = inputs[:, names.index(name)]

    groups = d.groupby("WIN_MARKET_ID")
    if not (groups.size().ge(2).all() and groups.y.sum().eq(1).all()
            and np.allclose(groups.market_probability.sum(), 1)
            and np.allclose(groups.V6.sum(), 1) and np.allclose(groups.V7.sum(), 1)
            and np.isfinite(d.WIN_BSP).all() and d.WIN_BSP.gt(1).all()):
        raise ValueError("Incomplete or invalid matched race data")
    return d


def policies(data):
    output = {}
    data = data.assign(bsp_implied=1 / data.WIN_BSP)
    for name in ("market_probability", "bsp_implied", "V6", "V7"):
        ranked = data.sort_values([name, "SELECTION_ID"], ascending=[False, True])
        rank = ranked.groupby("WIN_MARKET_ID").cumcount()
        leaders = ranked.loc[rank.eq(0), ["date", "WIN_MARKET_ID", "y", "WIN_BSP", name]].copy()
        leaders = leaders.rename(columns={name: "p"})
        second = ranked.loc[rank.eq(1)].set_index("WIN_MARKET_ID")[name]
        leaders["gap"] = leaders.p - leaders.WIN_MARKET_ID.map(second)
        leaders["proxy_return"] = np.where(leaders.y.eq(1), .95 * (leaders.WIN_BSP - 1), -1)
        leaders["brier"] = (leaders.p - leaders.y) ** 2
        metrics = ("p", "gap") if name in ("V6", "V7") else ("p",)
        for metric in metrics:
            output[f"{name}_{metric}"] = leaders.sort_values(
                ["date", metric, "WIN_MARKET_ID"], ascending=[True, False, True]
            ).groupby("date").head(3)
    return output


def summarize(picks):
    days = sorted(next(iter(picks.values())).date.unique())
    resamples = np.random.default_rng(20261201).integers(0, len(days), (20000, len(days)))
    output = {}
    for name, rows in picks.items():
        daily = rows.groupby("date")[["y", "proxy_return"]].mean().reindex(days)
        if daily.isna().any().any() or not rows.groupby("date").size().eq(3).all():
            raise ValueError("Daily stake budgets differ")
        boot = daily.to_numpy()[resamples].mean(axis=1)
        output[name] = {
            "bets": len(rows), "wins": int(rows.y.sum()), "strike": float(rows.y.mean()),
            "mean_p": float(rows.p.mean()), "leader_brier": float(rows.brier.mean()),
            "proxy_roi": float(rows.proxy_return.mean()),
            "descriptive_95pct": np.quantile(boot, [.025, .975], axis=0).T.tolist(),
            "bsp_bands": rows.assign(band=np.select(
                [rows.WIN_BSP.lt(4), rows.WIN_BSP.lt(10)], ["under_4", "4_to_under_10"], "10_plus"
            )).groupby("band").agg(bets=("y", "size"), wins=("y", "sum"),
                                   proxy_roi=("proxy_return", "mean")).to_dict("index"),
        }
    paired = {}
    # Six policy comparisons, with Bonferroni intervals across both endpoints.
    tail = .05 / (6 * 2 * 2)
    for version in ("V6", "V7"):
        baseline = ("market_probability_p", "bsp_implied_p", f"{version}_p")
        for name in baseline:
            a, b = (picks[key].groupby("date")[["y", "proxy_return"]].mean().reindex(days)
                    for key in (f"{version}_gap", name))
            diff = (a - b).to_numpy()
            paired[f"{version}_gap_vs_{name}"] = {
                "strike_and_proxy_roi_delta": diff.mean(axis=0).tolist(),
                "familywise_95pct_intervals": np.quantile(
                    diff[resamples].mean(axis=1), [tail, 1 - tail], axis=0).T.tolist(),
            }
    return dict(policies=output, paired=paired)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("v7_model", type=Path)
    args = parser.parse_args()
    data = replay(args.archive, args.v7_model)
    summary = summarize(policies(data))
    summary.update(races=int(data.WIN_MARKET_ID.nunique()), runners=len(data),
                   days=int(data.date.nunique()), bsp10_rows=int(data.WIN_BSP.ge(10).sum()),
                   bsp10_wins=int(data.loc[data.WIN_BSP.ge(10), "y"].sum()))
    longshots = data.WIN_BSP.ge(10)
    checks = {
        "trainer_and_jockey_90d": data.trainer_90d_residual.notna() & data.jockey_90d_residual.notna(),
        "recent_form_and_distance_change": data.last3_win_rate.notna() & data.distance_change_km.notna(),
        "class_and_distance_change": data.benchmark_class_change.notna() & data.distance_change_km.notna(),
        "first_after_gelding": data.first_after_gelding.eq(1),
        "first_blinkers": data.blinkers_first.eq(1),
        "first_blinkers_and_distance_move_200m": data.blinkers_first.eq(1) & data.distance_change_km.abs().ge(.2),
    }
    summary["bsp10_feature_support"] = {
        name: {"rows": int((longshots & mask).sum()), "wins": int(data.loc[longshots & mask, "y"].sum())}
        for name, mask in checks.items()
    }
    shortest = data.groupby("WIN_MARKET_ID").WIN_BSP.transform("min")
    market_fav = data.sort_values(["market_probability", "SELECTION_ID"], ascending=[False, True])
    summary["market_leader_is_shortest_bsp_races"] = int(
        market_fav.assign(shortest=shortest).groupby("WIN_MARKET_ID").head(1)
        .eval("WIN_BSP == shortest").sum()
    )
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
