import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

import pandas as pd

from analysis import sp_model as model
from analysis import sp_properties
from tests.test_sp_properties import fixture


def sample():
    base = sp_properties.assemble(*fixture())
    rows = pd.concat([base] * 6, ignore_index=True)
    rows["id"] = rows.index.astype(str)
    rows["host_id"] = (rows.index // 3).astype(str)
    rows["x_m"] = ((rows.index // 3) * 100).astype(str)
    rows["y_m"] = "0"
    rows["room_type"] = "Private room"
    rows["property_type"] = "Apartment"
    rows["district"] = "West"
    for field in (
        "bedrooms",
        "beds",
        "minimum_nights",
        "maximum_nights",
        "district_population_km2",
        "district_private_units_km2",
        "head_income_brl",
        "station_m",
        "hospital_m",
        "metro_m",
        "rail_m",
    ):
        rows[field] = 1
    rows.loc[rows.eligible, "target_brl"] = [1, 2, 100, 200, 300, 400]
    return rows


@unittest.skipUnless(find_spec("sklearn"), "requires requirements-model.txt")
class ModelTests(unittest.TestCase):
    def test_folds_cover_current_supply_and_keep_groups(self):
        rows = sample()
        rows.loc[15, "host_id"] = "0"
        folds = model.assign_folds(rows)
        self.assertEqual(
            folds.index.tolist(), [0, 1, 3, 4, 6, 7, 9, 10, 12, 13, 15, 16]
        )
        pd.testing.assert_frame_equal(folds, model.assign_folds(rows))
        for scheme in ["random", "host", "spatial"]:
            self.assertEqual(set(folds[scheme]), {0, 1, 2})
        self.assertEqual(folds.spatial.tolist(), [0] * 4 + [1] * 4 + [2] * 4)
        self.assertEqual(folds.groupby(rows.host_id).host.nunique().max(), 1)

    def test_only_training_supply_counts(self):
        rows = sample()
        rows["count_500"] = 999
        rows["nearest_m"] = -10
        split = model.assign_folds(rows).spatial
        peers = model.peer_features(rows, split, 0)
        self.assertEqual(peers.index.tolist(), [0, 3, 6, 9, 12, 15])
        # Training locations 200..500 each have one priced and one unpriced.
        self.assertEqual(peers.loc[0, "supply_250"], 2)
        self.assertEqual(peers.loc[0, "similar_500"], 4)
        self.assertEqual(peers.loc[0, "distance_m"], 200)
        self.assertEqual(peers.loc[6, "distance_m"], 0)
        self.assertEqual(peers.loc[6, "supply_500"], 7)
        self.assertEqual(peers.loc[6, "similar_500"], 3)
        rows.loc[[0, 1, 3, 4], "x_m"] = "200"
        rows.loc[[0, 1, 3, 4], "accommodates"] = 9
        rows["count_500"] = -1
        changed = model.peer_features(rows, split, 0)
        pd.testing.assert_frame_equal(peers.loc[6:], changed.loc[6:])

    def test_holdout_does_not_fit_preprocessing_or_models(self):
        rows = sample()
        split = model.assign_folds(rows).spatial
        X = model.predictors(rows, split, 0)
        fitted = model.fit_fold(X, rows.target_brl, split, 0)
        self.assertEqual(len(fitted), 10)
        self.assertEqual(fitted["median"].predict(X).tolist(), [250] * 6)
        rows.loc[[0, 3], "target_brl"] = 9999
        rows.loc[[0, 3], "district"] = "Unseen"
        rows.loc[[0, 3], "beds"] = 999
        changed = model.predictors(rows, split, 0)
        refit = model.fit_fold(changed, rows.target_brl, split, 0)
        banned = {
            "price",
            "target_brl",
            "eligible",
            "id",
            "host_id",
            "cents",
            *sp_properties.GROUPS["snapshot_peers"],
        }
        self.assertFalse(banned.intersection(X))
        for name in ["ols", "ridge", "boost"]:
            for level in "ABC":
                key = f"{name}_{level}"
                pipeline = fitted[key]
                fields = set(pipeline.feature_names_in_)
                self.assertEqual("district" in fields, level != "A")
                self.assertEqual("station_m" in fields, level == "C")
                self.assertEqual("similar_500" in fields, level == "C")
                self.assertIn("beds", fields)
                query = changed.loc[[0, 3], pipeline.feature_names_in_]
                self.assertEqual(
                    pipeline.predict(query).tolist(), refit[key].predict(query).tolist()
                )
                self.assertTrue((pipeline.predict(query) > 0).all())

    def test_comparison_round_trip(self):
        import joblib

        rows = sample()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "private"
            model.compare(rows, out)
            folds = pd.read_parquet(out / "folds.parquet")
            self.assertEqual(len(folds), 12)
            predictions = pd.read_parquet(out / "oof.parquet")
            self.assertEqual(len(predictions), 18)
            self.assertFalse(predictions.duplicated(["scheme", "id"]).any())
            valid = predictions.query("scheme == 'spatial' and fold == 0")
            self.assertEqual(valid.id.tolist(), ["0", "3"])
            self.assertEqual(valid["median"].tolist(), [250, 250])
            fitted = joblib.load(out / "spatial-0.joblib")
            X = model.predictors(rows, model.assign_folds(rows).spatial, 0)
            self.assertEqual(
                fitted["boost_C"].predict(X.loc[[0, 3]]).tolist(),
                valid.boost_C.tolist(),
            )
            importance = pd.read_csv(out / "importance.csv")
            self.assertEqual(set(importance.model), set(fitted) - {"median"})
            self.assertIn("district", set(importance.feature))


def history():
    rows = sample()
    rows = rows.loc[rows.eligible].reset_index(drop=True)
    rows["id"] = ["0", "2", "6", "9", "1", "5"]
    rows["neighbourhood_cleansed"] = "Source"
    return pd.concat(
        [rows.assign(snapshot=d) for d in ("2026-06-14", "2026-12-02")],
        ignore_index=True,
    )


@unittest.skipUnless(find_spec("sklearn"), "requires requirements-model.txt")
class ForwardTests(unittest.TestCase):
    def test_partition_is_by_id_and_as_of_date(self):
        rows = history()
        split = model.forward_split(rows)
        self.assertTrue(split.id.is_unique)
        dev = split.query("partition == 'development'")
        self.assertEqual(dev.id.tolist(), ["0", "2", "6", "9"])
        self.assertEqual(dev.fold.tolist(), [0, 0, 1, 2])
        self.assertEqual(set(dev.snapshot), {"2026-06-14"})
        self.assertEqual(
            split.query("partition != 'development'").values.tolist(),
            [["2026-06-14", "1", "calibration", -1], ["2026-12-02", "5", "final", -1]],
        )
        rows.loc[6:10, "eligible"] = False
        rows.loc[6:, "x_m"] = "0"
        pd.testing.assert_frame_equal(split, model.forward_split(rows.iloc[::-1]))

    def test_lock_uses_only_development_and_breaks_ties_by_grid_order(self):
        import joblib

        rows = history()
        with tempfile.TemporaryDirectory() as tmp:
            for run in ("first", "repeat"):
                out = Path(tmp) / run
                model.tune(rows, out)
                split = pd.read_parquet(out / "split.parquet")
                pd.testing.assert_frame_equal(split, model.forward_split(rows))
                lock = json.loads((out / "lock.json").read_text())
                self.assertEqual(lock["winner"], 0)
                self.assertLessEqual(len(lock["scores"]), 12)
                self.assertGreater(len(lock["scores"]), 1)
                # At most three training rows. Each tree stays at the root,
                # predicting the geometric mean of the other two strips.
                for score in lock["scores"]:
                    self.assertAlmostEqual(score["mae_brl"], 141.6566535)
                models = joblib.load(out / "models.joblib")
                self.assertEqual(set(models), {"baseline", "winner"})
                query = model.forward_features(rows.iloc[:1])
                self.assertEqual(query.district.item(), "Source")
                self.assertEqual(list(query), model.PROPERTY + model.LOCATION)
                for pipeline in models.values():
                    self.assertAlmostEqual(pipeline.predict(query).item(), 14.14213562)
                if run == "first":
                    expected = lock
                    rows.loc[4:, "target_brl"] = float("nan")
                    rows.loc[4:, "beds"] = 999
                    rows = rows.iloc[::-1].reset_index(drop=True)
                else:
                    self.assertEqual(lock, expected)
