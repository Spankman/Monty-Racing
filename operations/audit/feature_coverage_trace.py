"""Aggregate feature coverage from receipt-verified private Monty evidence.

Use only in an authorised private recovery environment. No runner values,
race or run IDs, contribution magnitudes, or individual forecasts are emitted.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np


TOLERANCE = 1e-12


def summarize(arrays):
    models = defaultdict(lambda: defaultdict(Counter))
    schemas = {}
    for audit in arrays:
        model = audit["model"].upper()
        if model not in {"V6", "V7"}:
            raise ValueError("Unrecognized frozen model")
        names = tuple(audit["feature_names"])
        terms = tuple(audit["term_names"])
        supplied = np.asarray(audit["supplied_column_values"], dtype=float)
        values = np.asarray(audit["original_values"], dtype=float)
        observed = np.asarray(audit["observed"])
        weights = np.asarray(audit["term_weights"], dtype=float)
        center = np.asarray(audit["within_race_centered_contributions"], dtype=float)
        n = len(values)
        if (not n or len(set(names)) != len(names) or len(set(terms)) != len(terms)
                or supplied.shape != values.shape or values.shape != (n, len(names))
                or observed.dtype != np.bool_ or not np.array_equal(observed, np.isfinite(values))
                or weights.shape != (len(terms),) or center.shape != (n, len(terms))
                or not np.isfinite(weights).all() or not np.isfinite(center).all()):
            raise ValueError("Feature trace schema or observation mask mismatch")
        signature = (names, terms, tuple(weights))
        if schemas.setdefault(model, signature) != signature:
            raise ValueError("Mixed frozen feature contracts")
        indices = {term: i for i, term in enumerate(terms)}
        for col, name in enumerate(names):
            stats = models[model][name]
            value_term = indices.get(name)
            missing_term = indices.get(name + "_missing")
            associated = [i for i in (value_term, missing_term) if i is not None]
            weighted = [i for i in associated if abs(weights[i]) > TOLERANCE]
            finite = observed[:, col]
            present = np.isfinite(supplied[:, col])
            stats["races"] += 1
            stats["runner_rows"] += n
            stats["supplied_rows"] += int(present.sum())
            stats["derived_observed_rows"] += int((finite & ~present).sum())
            stats["observed_rows"] += int(finite.sum())
            stats["missing_rows"] += int((~finite).sum())
            stats["all_missing_races"] += int(not finite.any())
            stats["has_active_term"] = bool(associated)
            stats["is_separate_market_offset"] = name == "log_market_probability"
            stats["has_material_weight"] = bool(weighted)
            stats["imputed_active_rows"] += int((~finite).sum()) if associated else 0
            stats["nonconstant_weighted_races"] += int(
                bool(weighted) and np.any(np.ptp(center[:, weighted], axis=0) > TOLERANCE)
            )
    if not models:
        raise ValueError("No verified model trace arrays available")
    return {
        "schema": "monty.feature-coverage-trace.v1",
        "weight_and_center_tolerance": TOLERANCE,
        "ranking_scope": "within-race logit variation, not an ablation or proof of predictive value",
        "models": {model: {name: dict(stats) for name, stats in fields.items()}
                   for model, fields in models.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="+",
                        help="Private evidence directories opened by the existing verifier")
    args = parser.parse_args()
    from operations.research_interface import load_verified_evidence
    evidence = [load_verified_evidence(path) for path in args.directory]
    run_ids = [item["run_id"] for item in evidence]
    if len(run_ids) != len(set(run_ids)):
        raise ValueError("Duplicate evidence runs")
    print(json.dumps(summarize(audit for item in evidence for audit in item["arrays"]),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
