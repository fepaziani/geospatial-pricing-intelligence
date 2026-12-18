"""Freeze June diagnostics and split conformal intervals before forward scoring."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from analysis import sp_model


def radius90(actual, prediction):
    """Finite-sample split conformal order statistic, in BRL."""
    residual = np.abs(np.asarray(actual, dtype=float) - prediction)
    n = len(actual)
    rank = (9 * (n + 1) + 9) // 10
    if rank > n or residual.shape != (n,) or not np.isfinite(residual).all():
        raise ValueError("Need at least nine finite calibration errors")
    return float(np.sort(residual)[rank - 1])


def interval(prediction, radius):
    point = np.asarray(prediction)
    return pd.DataFrame(
        {
            "point_brl": point,
            "lower_brl": np.maximum(0, point - radius),
            "upper_brl": point + radius,
        }
    )


def _partition(rows, split, name):
    assignments = split.loc[split.partition == name]
    matched = assignments.merge(rows, on=["snapshot", "id"], validate="1:1")
    if len(matched) != len(assignments) or not matched.eligible.all():
        raise ValueError(f"Missing or ineligible {name} listings")
    return matched


def freeze(rows, locked, out):
    """Rebuild spatial OOF errors and calibrate both fixed models on June."""
    import joblib
    from sklearn.base import clone

    split = pd.read_parquet(locked / "split.parquet")
    if not split.id.is_unique:
        raise ValueError("Repeated listing across partitions")
    lock = json.loads((locked / "lock.json").read_text())
    models = joblib.load(locked / "models.joblib")
    development = _partition(rows, split, "development")
    X = sp_model.forward_features(development)
    y = development.target_brl.astype(float)
    errors = pd.Series(index=X.index, dtype=float)
    for fold in range(sp_model.N_FOLDS):
        valid = development.fold == fold
        fitted = clone(models["winner"]).fit(X.loc[~valid], y.loc[~valid])
        errors.loc[valid] = (y.loc[valid] - fitted.predict(X.loc[valid])).abs()
    pooled = errors.mean()
    expected = lock["scores"][lock["winner"]]["mae_brl"]
    if not np.isfinite(errors).all() or not np.isclose(pooled, expected):
        raise ValueError("Development errors differ from lock")
    districts = errors.groupby(X.district).agg(["size", "mean"])

    calibration = _partition(rows, split, "calibration")
    features = sp_model.forward_features(calibration)
    radii = {
        name: radius90(calibration.target_brl, model.predict(features))
        for name, model in models.items()
    }
    reference = {
        field: X[field].mode().iloc[0]
        if field in sp_model.CATEGORICAL
        else X[field].median()
        for field in X
    }
    bundle = {
        "reference": reference,
        "models": models,
        "radii": radii,
        "districts": districts,
        "pooled": pooled,
        "minimum": 30,
        "lock": lock,
        "n_cal": len(calibration),
    }
    sp_model._private_directory(out)
    joblib.dump(bundle, out / "bundle.joblib")
    split.to_parquet(out / "split.parquet", index=False)


def predict(bundle, rows):
    """Return selected-model BRL bands and development support by district."""
    X = sp_model.forward_features(rows)
    model = bundle["models"]["winner"]
    result = interval(model.predict(X), bundle["radii"]["winner"])
    result.index = rows.index
    stats = bundle["districts"]
    count = X.district.map(stats["size"]).fillna(0).astype(int)
    local = count >= bundle["minimum"]
    result["support"] = count
    result["source"] = np.select([local, count == 0], ["district", "unseen"], "sparse")
    result["oof_mae_brl"] = X.district.map(stats["mean"]).where(local, bundle["pooled"])

    # Replace the development reference one field at a time in B order.
    path = pd.DataFrame(bundle["reference"], index=X.index)
    previous = model.predict(path)
    result["base_brl"] = previous
    for field in path:
        path[field] = X[field]
        current = (
            result.point_brl.to_numpy()
            if field == path.columns[-1]
            else model.predict(path)
        )
        result[f"delta_{field}"] = current - previous
        previous = current
    return result


def score(rows, frozen):
    """Score the same final listings with both previously calibrated pipelines."""
    import joblib

    split = pd.read_parquet(frozen / "split.parquet")
    pd.testing.assert_frame_equal(split, sp_model.forward_split(rows))
    bundle = joblib.load(frozen / "bundle.joblib")
    final = _partition(rows, split, "final")
    X = sp_model.forward_features(final)
    y = final.target_brl.astype(float)
    prior = rows.loc[rows.snapshot < final.snapshot.min(), "id"]
    groups = pd.DataFrame(
        {
            "snapshot": final.snapshot,
            "district": X.district,
            "history": np.where(final.id.isin(prior), "repeat", "new"),
        }
    )
    reports = []
    for name, model in bundle["models"].items():
        bands = interval(model.predict(X), bundle["radii"][name])
        error = (y - bands.point_brl).abs()
        if not np.isfinite(error).all():
            raise ValueError("Invalid final errors")
        data = groups.assign(
            error=error,
            squared=error**2,
            covered=y.between(bands.lower_brl, bands.upper_brl),
            width=bands.upper_brl - bands.lower_brl,
        )
        for frame in (data, data.assign(district="ALL")):
            for view in (frame, frame.assign(history="all")):
                summary = view.groupby(list(groups), as_index=False).agg(
                    n=("error", "size"),
                    mae_brl=("error", "mean"),
                    rmse_brl=("squared", "mean"),
                    coverage=("covered", "mean"),
                    width_brl=("width", "mean"),
                )
                summary["rmse_brl"] = np.sqrt(summary.rmse_brl)
                reports.append(summary.assign(model=name))
    return pd.concat(reports, ignore_index=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("--freeze", type=Path, metavar="LOCKED")
    args = parser.parse_args()
    path = args.cache / "snapshots.parquet"
    if args.freeze:
        june = pd.read_parquet(path, filters=[("snapshot", "==", "2026-06-14")])
        freeze(june, args.freeze, args.frozen)
    else:
        print(score(pd.read_parquet(path), args.frozen).to_csv(index=False), end="")


if __name__ == "__main__":
    main()
