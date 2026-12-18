"""Audit São Paulo holdouts and print aggregate advertised-price diagnostics."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.sp_model import N_FOLDS, assign_folds

FAMILIES = ("ols", "ridge", "boost")
MODELS = ["median"] + [f"{family}_{level}" for family in FAMILIES for level in "ABC"]


def metrics(rows, models):
    """Pooled listing errors with median absolute percentage in percent."""
    y = rows.target_brl.astype(float)
    error = rows[models].sub(y, axis=0).abs()
    squared = error**2
    return pd.DataFrame(
        {
            "mae": error.mean(),
            "rmse": np.sqrt(squared.mean()),
            "r2": 1 - squared.sum() / ((y - y.mean()) ** 2).sum(),
            "mdape": error.div(y, axis=0).median() * 100,
        }
    )


def match(rows, folds, pred):
    """Verify complete assignments, then pair by scheme and decimal text ID."""
    split = assign_folds(rows)
    expected = rows.loc[split.index, ["id", "eligible"]].join(split)
    fields = ["id", "district", "room_type", "target_brl"]
    priced = rows.loc[rows.eligible, fields]
    held = pd.concat([priced.assign(scheme=k, fold=v) for k, v in split.items()])
    for left, right, keys in (
        (expected, folds, ["id"]),
        (held, pred, ["scheme", "id"]),
    ):
        if right.duplicated(keys).any() or not left.sort_values(
            keys, ignore_index=True
        ).equals(right[left.columns].sort_values(keys, ignore_index=True)):
            raise ValueError("Cohort or fold mismatch")
    values = pred[MODELS].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError("Invalid predictions")
    return pred.merge(rows[["id", "district_code"]], on="id", validate="many_to_one")


def changes(rows, family):
    """Mean paired changes in absolute error, negative for improvement."""
    a, b, c = [(rows[f"{family}_{level}"] - rows.target_brl).abs() for level in "ABC"]
    return pd.Series(
        {"B-A": (b - a).mean(), "C-B": (c - b).mean(), "C-A": (c - a).mean()}
    )


def groups(rows, field, models):
    """Support, MAE and median actual minus predicted for each group."""
    residual = rows[models].rsub(rows.target_brl.astype(float), axis=0)
    signed = residual.groupby(rows[field], dropna=False)
    mae = residual.abs().groupby(rows[field], dropna=False).mean()
    return pd.concat(
        [signed.size().rename("n"), mae, signed.median().add_prefix("residual_")],
        axis=1,
    )


def importance(data):
    """Equal-fold permutation MAE increases on 1,024 holdouts each."""
    wide = data.pivot(
        index=["scheme", "model", "feature"], columns="fold", values="delta_mae_brl"
    )
    if (
        set(wide.columns) != set(range(N_FOLDS))
        or not data.n.eq(1024).all()
        or not np.isfinite(wide.to_numpy()).all()
    ):
        raise ValueError("Incomplete permutation sample")
    return wide.agg(["mean", "min", "max"], axis=1).sort_values("mean", ascending=False)


def diagnostics(rows, polygons):
    """Summarize one scheme using each listing once and each district once."""
    from analysis.sp_spatial import moran

    areas = groups(rows, "district_code", MODELS)
    scores = metrics(rows, MODELS)
    scores["district_mae"] = areas[MODELS].mean()
    for name in MODELS:
        result = moran(areas["residual_" + name], polygons)
        scores.loc[name, ["I", "p", "areas"]] = (
            result.global_i,
            result.p,
            len(result.local),
        )
    areas.insert(0, "district", rows.groupby("district_code").district.first())
    return {
        "scores": scores,
        "changes": pd.DataFrame(
            {family: changes(rows, family) for family in FAMILIES}
        ).T,
        "fold": groups(rows, "fold", MODELS),
        "room_type": groups(rows, "room_type", MODELS),
        "district": areas,
    }


def main():
    from analysis.sp_properties import load_properties
    from analysis.sp_spatial import districts

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    rows = load_properties(args.cache)
    folds = pd.read_parquet(args.run / "folds.parquet")
    pred = match(rows, folds, pd.read_parquet(args.run / "oof.parquet"))
    scores = importance(pd.read_csv(args.run / "importance.csv"))
    polygons = districts(args.cache)
    print(
        "inventory", len(rows), "current", len(folds), "eligible", rows.eligible.sum()
    )
    for scheme in ("spatial", "host", "random"):
        held = pred.loc[pred.scheme == scheme]
        for label, table in diagnostics(held, polygons).items():
            print(scheme, label)
            print(table.to_csv(float_format="%.6f"), flush=True)
        print(scheme, "importance")
        print(scores.loc[scheme].to_csv(float_format="%.6f"))


if __name__ == "__main__":
    main()
