"""Compare advertised BRL/night across random, new-area and new-host folds."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.sp_properties import GROUPS, load_properties

SEED = 20261202
N_FOLDS = 3


def assign_folds(rows):
    """Partition the current supply before selecting priced centers."""
    from sklearn.model_selection import GroupKFold, KFold

    supply = rows.loc[rows.eligible | rows.unpriced_current]
    folds = pd.DataFrame(index=supply.index)
    folds["random"] = -1
    folds["host"] = -1
    for name, splitter, groups in (
        ("random", KFold(N_FOLDS, shuffle=True, random_state=SEED), None),
        ("host", GroupKFold(N_FOLDS), supply.host_id),
    ):
        for k, (_, valid) in enumerate(splitter.split(supply, groups=groups)):
            folds.loc[supply.index[valid], name] = k
    # West, center, east: boundaries use supply quantiles only, ties stay together.
    folds["spatial"] = pd.qcut(pd.to_numeric(supply.x_m), N_FOLDS, labels=False)
    return folds


def peer_features(rows, split, fold):
    """Query priced centers against only this fold's training inventory."""
    from scipy.spatial import cKDTree

    train = split.index[split != fold]
    centers = rows.index[rows.eligible]
    xy = rows.loc[split.index, ["x_m", "y_m"]].astype(float)
    tree = cKDTree(xy.loc[train])
    # Second nearest for training queries also handles ties at zero.
    distances, _ = tree.query(xy.loc[centers], k=2)
    features = pd.DataFrame(index=centers)
    features["distance_m"] = np.where(
        centers.isin(train), distances[:, 1], distances[:, 0]
    )

    def counts(index, pool):
        queries = xy.loc[index]
        own = index.isin(train)
        return np.column_stack(
            [
                pool.query_ball_point(queries, radius, return_length=True) - own
                for radius in (250, 500, 1000)
            ]
        )

    features[["supply_250", "supply_500", "supply_1000"]] = counts(centers, tree)
    similar = ["similar_250", "similar_500", "similar_1000"]
    features[similar] = 0
    for group in (
        rows.loc[split.index]
        .groupby(["room_type", "accommodates"], dropna=False)
        .groups.values()
    ):
        index = group.intersection(centers)
        reference = group.intersection(train)
        if len(index) and len(reference):
            features.loc[index, similar] = counts(index, cKDTree(xy.loc[reference]))
    return features


PROPERTY = list(GROUPS["property"])
LOCATION = ["district", "x_m", "y_m"]
CONTEXT = [
    "district_population_km2",
    "district_private_units_km2",
    "head_income_brl",
    "station_m",
    "hospital_m",
    "metro_m",
    "rail_m",
]
CATEGORICAL = ["property_type", "room_type", "district"]


def predictors(rows, split, fold):
    """Return the full C design before train-only imputation and encoding."""
    X = rows.loc[rows.eligible, PROPERTY + LOCATION + CONTEXT].join(
        peer_features(rows, split, fold)
    )
    return _prepare(X)


def _prepare(X):
    for field in X:
        if field in CATEGORICAL:
            X[field] = X[field].fillna("(missing)").astype(str)
        else:
            X[field] = pd.to_numeric(X[field]).astype(float)
            if (
                field in ("minimum_nights", "maximum_nights")
                or field.endswith("_m")
                and field not in LOCATION
                or field.startswith(("similar_", "supply_"))
            ):
                X[field] = np.log1p(X[field])
    return X


def _pipeline(fields, regressor, *, categorical=CATEGORICAL):
    """Train-only log-price pipeline shared by listing and declaration studies."""
    from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    cats = [c for c in fields if c in categorical]
    nums = [c for c in fields if c not in cats]
    transform = ColumnTransformer(
        [
            (
                "numeric",
                make_pipeline(
                    SimpleImputer(strategy="median", keep_empty_features=True),
                    StandardScaler(),
                ),
                nums,
            ),
            (
                "categorical",
                OneHotEncoder(
                    handle_unknown="ignore",
                    min_frequency=10,
                    sparse_output=False,
                ),
                cats,
            ),
        ]
    )
    return make_pipeline(
        transform,
        TransformedTargetRegressor(
            regressor=regressor, func=np.log, inverse_func=np.exp
        ),
    )


def fit_fold(X, target, split, fold):
    """Fit once per training set. Pipelines return BRL via exp(log prediction)."""
    from sklearn.dummy import DummyRegressor
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import LinearRegression, Ridge

    train = X.loc[split.loc[X.index] != fold]
    y = target.loc[train.index].astype(float)
    fitted = {"median": DummyRegressor(strategy="median").fit(train, y)}
    for level, fields in (("A", PROPERTY), ("B", PROPERTY + LOCATION), ("C", list(X))):
        for name, regressor in (
            ("ols", LinearRegression()),
            ("ridge", Ridge(alpha=10)),
            (
                "boost",
                HistGradientBoostingRegressor(
                    max_iter=80,
                    max_leaf_nodes=15,
                    early_stopping=False,
                    random_state=SEED,
                ),
            ),
        ):
            pipeline = _pipeline(fields, regressor)
            fitted[f"{name}_{level}"] = pipeline.fit(train[fields], y)
    return fitted


def _private_directory(out: Path):
    if out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Choose a private output path outside Git")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)


def compare(rows, out: Path):
    """Save trusted local fold pipelines and matched validation predictions."""
    import joblib
    from sklearn.inspection import permutation_importance
    from threadpoolctl import threadpool_limits

    _private_directory(out)
    folds = assign_folds(rows)
    rows.loc[folds.index, ["id", "eligible"]].join(folds).to_parquet(
        out / "folds.parquet", index=False
    )
    results = []
    scores = []
    with threadpool_limits(limits=1):
        for scheme, split in folds.items():
            for fold in range(N_FOLDS):
                X = predictors(rows, split, fold)
                valid = X.index[split.loc[X.index] == fold]
                test = rows.loc[
                    valid, ["id", "district", "room_type", "target_brl"]
                ].assign(scheme=scheme, fold=fold)
                fitted = fit_fold(X, rows.target_brl, split, fold)
                path = out / f"{scheme}-{fold}.joblib"
                joblib.dump(fitted, path)
                restored = joblib.load(path)
                sample = test.sample(n=min(len(test), 1024), random_state=SEED)
                for name, pipeline in fitted.items():
                    query = X.loc[valid, pipeline.feature_names_in_]
                    test[name] = pipeline.predict(query)
                    np.testing.assert_allclose(
                        restored[name].predict(query), test[name]
                    )
                    if not np.isfinite(test[name]).all() or (test[name] <= 0).any():
                        raise ValueError(f"Invalid predictions for {name}")
                    if name == "median":
                        continue
                    importance = permutation_importance(
                        pipeline,
                        query.loc[sample.index],
                        sample.target_brl.astype(float),
                        scoring="neg_mean_absolute_error",
                        random_state=SEED,
                        n_repeats=1,
                    )
                    scores.append(
                        pd.DataFrame(
                            {
                                "scheme": scheme,
                                "fold": fold,
                                "model": name,
                                "feature": query.columns,
                                "n": len(sample),
                                "delta_mae_brl": importance.importances_mean,
                            }
                        )
                    )
                results.append(test)
                print(
                    scheme,
                    fold,
                    "validation",
                    len(test),
                    "train",
                    len(X) - len(test),
                    flush=True,
                )
    predictions = pd.concat(results, ignore_index=True)
    predictions.to_parquet(out / "oof.parquet", index=False)
    pd.concat(scores).to_csv(out / "importance.csv", index=False)
    errors = predictions[list(fitted)].sub(predictions.target_brl, axis=0).abs()
    print(errors.groupby(predictions.scheme).mean().T.round(2))


def forward_split(rows):
    """Reserve ID buckets independently of future supply and price levels."""
    keys = ["snapshot", "id"]
    if rows.duplicated(keys).any() or rows[keys].isna().any().any():
        raise ValueError("Expected unique nonmissing snapshot and listing IDs")
    current = rows.loc[rows.eligible, keys + ["x_m"]].sort_values(
        keys, ignore_index=True
    )
    bucket = current.id.map(
        lambda key: int(hashlib.sha256(f"{SEED}:{key}".encode()).hexdigest(), 16) % 5
    )
    june = current.snapshot == "2026-06-14"
    december = current.snapshot == "2026-12-02"
    dev = current.loc[june & (bucket >= 2), keys].assign(partition="development")
    dev["fold"] = pd.qcut(
        pd.to_numeric(current.loc[dev.index, "x_m"]), N_FOLDS, labels=False
    )
    cal = current.loc[june & (bucket == 1), keys].assign(
        partition="calibration", fold=-1
    )
    final = current.loc[december & (bucket == 0), keys].assign(
        partition="final", fold=-1
    )
    if cal.empty or final.empty or set(dev.fold) != set(range(N_FOLDS)):
        raise ValueError("Incomplete forward partitions")
    return pd.concat([dev, cal, final], ignore_index=True)


def forward_features(rows):
    """Construct B from same-export labels, without later GeoSampa joins."""
    frame = rows[PROPERTY + ["neighbourhood_cleansed", "x_m", "y_m"]]
    return _prepare(frame.rename(columns={"neighbourhood_cleansed": "district"}))


# Original first, then vary tree size and boosting duration at fixed rate.
GRID = ((80, 15), (80, 7), (80, 31), (160, 7), (160, 15), (160, 31))


def tune(rows, out: Path):
    """Freeze assignments before searching. Only access development outcomes."""
    import joblib
    from sklearn.ensemble import HistGradientBoostingRegressor
    from threadpoolctl import threadpool_limits

    _private_directory(out)
    split = forward_split(rows)
    split.to_parquet(out / "split.parquet", index=False)
    dev = split.loc[split.partition == "development"]
    index = pd.MultiIndex.from_frame(dev[["snapshot", "id"]])
    training = rows.set_index(["snapshot", "id"]).loc[index]
    X = forward_features(training)
    y = training.target_brl.astype(float)
    folds = dev.fold.to_numpy()

    def fit(i, train):
        iterations, leaves = GRID[i]
        regressor = HistGradientBoostingRegressor(
            max_iter=iterations,
            max_leaf_nodes=leaves,
            early_stopping=False,
            random_state=SEED,
        )
        return _pipeline(list(X), regressor).fit(X.loc[train], y.loc[train])

    scores = []
    with threadpool_limits(limits=1):
        for i, (iterations, leaves) in enumerate(GRID):
            errors = np.empty(len(X))
            block_mae = []
            for k in range(N_FOLDS):
                valid = folds == k
                prediction = fit(i, ~valid).predict(X.loc[valid])
                errors[valid] = np.abs(y.loc[valid].to_numpy() - prediction)
                block_mae.append(float(errors[valid].mean()))
            if not np.isfinite(errors).all():
                raise ValueError("Nonfinite development error")
            scores.append(
                {
                    "max_iter": iterations,
                    "max_leaf_nodes": leaves,
                    "mae_brl": float(errors.mean()),
                    "blocks": block_mae,
                }
            )
        winner = int(np.argmin([score["mae_brl"] for score in scores]))
        lock = {"seed": SEED, "baseline": 0, "winner": winner, "scores": scores}
        all_dev = folds >= 0
        baseline = fit(0, all_dev)
        models = {
            "baseline": baseline,
            "winner": fit(winner, all_dev) if winner else baseline,
        }
        joblib.dump(models, out / "models.joblib")
        (out / "lock.json").write_text(json.dumps(lock, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--tune", action="store_true", help="lock B from cache/snapshots.parquet"
    )
    args = parser.parse_args()
    if args.tune:
        tune(pd.read_parquet(args.cache / "snapshots.parquet"), args.out)
        return
    compare(load_properties(args.cache), args.out)


if __name__ == "__main__":
    main()
