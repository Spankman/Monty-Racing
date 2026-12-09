"""Trace frozen V6 coefficients and optional pre-imputation feature coverage."""
import argparse
import json
from math import isfinite
from pathlib import Path


def trace(model, rows=()):
    selected = model["models"][model["selected"]]
    if selected["kind"] != "linear":
        raise ValueError("Expected the frozen linear V6 artifact")
    names = model["input_feature_names"]
    design = model["numeric_feature_names"]
    linear = model["linear_feature_names"]
    if len(names) != len(set(names)) or set(linear) != set(design) - {"log_market_probability"}:
        raise ValueError("Unexpected V6 design")
    weights = dict(zip(linear, selected["weights"], strict=True))
    rows = list(rows)
    output = []
    for name in names:
        availability = []
        for row in rows:
            if not set(row) <= set(names):
                raise ValueError("Input must contain only raw feature columns")
            value = row.get(name)
            availability.append(type(value) in (int, float) and isfinite(value))
        if name == "log_market_probability":
            role = "market_offset"
        elif name in design:
            role = "trained_numeric"
        else:
            role = "excluded_from_design"
        output.append(dict(feature=name, role=role, coefficient=weights.get(name),
                           missing_indicator_coefficient=weights.get(name + "_missing"),
                           market_relative=role == "market_offset" or name.endswith("_residual"),
                           race_constant=name in {"log_field_size", "distance_km", "benchmark_class",
                               "going_good", "going_soft", "going_heavy", "going_firm",
                               "going_synthetic", "going_unknown"},
                           observed=sum(availability) if rows else None,
                           imputed=(len(rows) - sum(availability)
                                    if rows and role == "trained_numeric" else None)))
    return dict(runners=len(rows) if rows else None, features=output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--raw-features", type=Path, help="Private raw pre-imputation rows as JSONL")
    args = parser.parse_args()
    model = json.loads(args.model.read_text())
    if args.raw_features:
        with args.raw_features.open() as source:
            result = trace(model, (json.loads(line) for line in source))
    else:
        result = trace(model)
    print(json.dumps(result, indent=2, allow_nan=False))
