"""Retrospective validation only for eligible São Paulo ITBI declarations."""

import numpy as np
import pandas as pd

from analysis import sp_base, sp_itbi_geo, sp_model

PROPERTY = ["area_m2", "land_m2", "ideal_fraction", "standard_code", "acc"]
GEOGRAPHY = ["x_m", "y_m", "district_population_km2", "district_private_units_km2"]


def features(rows, geographic):
    """Fixed physical transforms for the December 2026 snapshot."""
    design = rows[PROPERTY + (GEOGRAPHY if geographic else [])].copy()
    for field in ("area_m2", "land_m2", "ideal_fraction"):
        design[field] = np.log(design[field])
    design.loc[design.acc > 2026, "acc"] = np.nan
    return design


def splits(rows):
    """Purge entire connected components, including links via unmatched sales."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import connected_components

    sql, keys = pd.factorize(rows.sql)
    title, titles = pd.factorize(
        pd.MultiIndex.from_frame(rows[["registry", "registration"]])
    )
    n = len(keys) + len(titles)
    graph = csr_matrix(
        (np.ones(len(rows), dtype=bool), (sql, title + len(keys))), shape=(n, n)
    )
    labels = connected_components(graph, directed=False)[1]
    groups = pd.Series(labels[sql], index=rows.index)
    matched = rows.district.notna()

    def partition(name, train, valid):
        test = matched & valid
        keep = matched & train & ~groups.isin(groups[test])
        return name, rows.index[keep], rows.index[test]

    centers = rows.groupby("district").x_m.transform("median")
    bands = pd.qcut(centers, sp_model.N_FOLDS, labels=False)
    for i, name in enumerate(("west", "center", "east")):
        yield partition(name, bands != i, bands == i)
    yield partition(
        "forward",
        (rows.payment_month <= "2025-12") & (rows.transaction_date < "2026-01-01"),
        rows.transaction_date.between("2026-03-01", "2026-09-01", inclusive="left"),
    )


def fit(rows, train):
    """Yield one disposable fitted pipeline at a time."""
    from sklearn.dummy import DummyRegressor
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import Ridge

    sample = rows.loc[train]
    target = sample.declared_brl
    yield "median", DummyRegressor(strategy="median").fit(sample[["area_m2"]], target)
    for level in ("property", "geo"):
        design = features(sample, level == "geo")
        for name, estimator in (
            ("ridge", Ridge(alpha=10)),
            (
                "boost",
                HistGradientBoostingRegressor(
                    max_iter=80,
                    max_leaf_nodes=15,
                    early_stopping=False,
                    random_state=sp_model.SEED,
                ),
            ),
        ):
            pipeline = sp_model._pipeline(
                list(design), estimator, categorical=["standard_code"]
            )
            yield f"{name}_{level}", pipeline.fit(design, target)


def metrics(actual, prediction):
    from sklearn.metrics import r2_score

    y = np.asarray(actual, dtype=float)
    error = np.abs(y - prediction)
    if not np.isfinite(error).all() or np.any(prediction <= 0):
        raise ValueError("Invalid predictions")
    return {
        "mae_brl": error.mean(),
        "rmse_brl": np.sqrt(np.mean(error**2)),
        "r2": r2_score(y, prediction),
        "medape_pct": 100 * np.median(error / y),
        "over30_pct": 100 * np.mean(error / y > 0.30),
    }


def evaluate(rows):
    """Pool out-of-fold predictions once per matched declaration."""

    scores = []
    districts = []
    pooled = pd.DataFrame(index=rows.index[rows.district.notna()])
    for split, train, test in splits(rows):
        valid = rows.loc[test]
        estimates = pd.DataFrame(index=test)
        for name, predictor in fit(rows, train):
            design = (
                valid[["area_m2"]]
                if name == "median"
                else features(valid, name.endswith("_geo"))
            )
            estimates[name] = predictor.predict(design)
            scores.append(
                dict(
                    split=split,
                    model=name,
                    n_train=len(train),
                    n_test=len(test),
                    **metrics(valid.declared_brl, estimates[name].to_numpy()),
                )
            )
            if split != "forward":
                pooled.loc[test, name] = estimates[name]

        support = rows.loc[train].groupby("district").sql.nunique()
        for district, group in valid.groupby("district"):
            count = group.sql.nunique()
            record = {
                "split": split,
                "district": district,
                "train_sql": support.get(district, 0),
                "n_test": len(group),
                "test_sql": count,
            }
            if count >= 30:
                record.update(
                    metrics(
                        group.declared_brl,
                        estimates.loc[group.index, "boost_geo"].to_numpy(),
                    )
                )
            districts.append(record)
    for name in pooled:
        scores.append(
            dict(
                split="spatial",
                model=name,
                n_train=None,
                n_test=len(pooled),
                **metrics(
                    rows.loc[pooled.index, "declared_brl"], pooled[name].to_numpy()
                ),
            )
        )
    return pd.DataFrame(scores).astype({"n_train": "Int64"}), pd.DataFrame(districts)


def publish(cache, output):
    """Verify both pins and write aggregate diagnostics only."""

    digest = "9bf357b73b02631a7b9cc33c9d6da43d7a7e85bc86f28c28e68383554db2287e"
    if sp_base.sha256(cache / "itbi_geo.manifest.json") != digest:
        raise ValueError("Unexpected enriched manifest")
    columns = (
        PROPERTY
        + GEOGRAPHY
        + [
            "sql",
            "registry",
            "registration",
            "district",
            "transaction_date",
            "payment_month",
            "declared_brl",
        ]
    )
    scores, districts = evaluate(sp_itbi_geo.load(cache, columns=columns))
    output.mkdir(parents=True, exist_ok=True)
    scores.to_csv(output / "model_scores.csv", index=False, float_format="%.5f")
    districts.to_csv(output / "model_districts.csv", index=False, float_format="%.5f")


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    publish(args.cache, args.output)
