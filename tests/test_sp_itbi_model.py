from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

AVAILABLE = importlib.util.find_spec("sklearn") and importlib.util.find_spec("shapely")
if AVAILABLE:
    import numpy as np
    import pandas as pd

    from analysis import sp_itbi_geo
    from analysis import sp_itbi_model as model


@unittest.skipUnless(
    AVAILABLE and os.getenv("ITBI_MODEL_CACHE"), "requires enriched sales"
)
class ModelTests(unittest.TestCase):
    rows: pd.DataFrame

    @classmethod
    def setUpClass(cls):
        cls.rows = sp_itbi_geo.load(
            Path(os.environ["ITBI_MODEL_CACHE"]),
            columns=[
                "sql",
                "registry",
                "registration",
                "transaction_date",
                "payment_month",
                "district",
                "area_m2",
                "land_m2",
                "ideal_fraction",
                "standard_code",
                "acc",
                "x_m",
                "y_m",
                "district_population_km2",
                "district_private_units_km2",
                "declared_brl",
                "price_cents",
                "brl_per_built_m2",
                "station_m",
                "block",
            ],
        )

    def test_only_independent_features(self):
        # Even unexpected extra columns must never enter either design.
        rows = self.rows.head(50).assign(
            tax_base_brl=None, vvr_brl=None, district_mean=None
        )
        physical = ["area_m2", "land_m2", "ideal_fraction", "standard_code", "acc"]
        self.assertEqual(list(model.features(rows, False)), physical)
        self.assertEqual(
            list(model.features(rows, True)),
            physical
            + ["x_m", "y_m", "district_population_km2", "district_private_units_km2"],
        )

    def test_disjoint_groups_and_horizons(self):
        rows = self.rows
        folds = list(model.splits(rows))
        self.assertEqual(
            [name for name, *_ in folds], ["west", "center", "east", "forward"]
        )
        covered: set[int] = set()
        for name, train, test in folds:
            a, b = rows.loc[train], rows.loc[test]
            self.assertTrue(len(a) and len(b))
            self.assertFalse(a.sql.isin(b.sql).any())
            self.assertTrue(
                set(zip(a.registry, a.registration)).isdisjoint(
                    zip(b.registry, b.registration)
                )
            )
            self.assertFalse(a.district.isna().any() or b.district.isna().any())
            if name == "forward":
                self.assertLessEqual(a.payment_month.max(), "2025-12")
                self.assertGreaterEqual(b.transaction_date.min().isoformat(), "2026-03")
                self.assertLess(b.transaction_date.max().isoformat(), "2026-09")
            else:
                self.assertTrue(set(a.district).isdisjoint(b.district))
                self.assertTrue(covered.isdisjoint(b.index))
                covered.update(b.index)
        self.assertEqual(len(covered), 213901)

    def test_preprocessing_fits_training_rows_only(self):
        # Two real rows with distinct areas, grades and coordinates.
        rows = self.rows.iloc[:2]
        self.assertEqual(rows.area_m2.nunique(), 2)
        self.assertEqual(rows.standard_code.nunique(), 2)
        for name, fitted in model.fit(rows, rows.index[:1]):
            if name == "median":
                continue
            transformer = fitted[0]
            numeric = transformer.named_transformers_["numeric"]
            self.assertAlmostEqual(
                numeric[0].statistics_[0], np.log(rows.area_m2.iloc[0])
            )
            self.assertAlmostEqual(numeric[1].mean_[0], np.log(rows.area_m2.iloc[0]))
            self.assertEqual(
                transformer.named_transformers_["categorical"].categories_[0].tolist(),
                [rows.standard_code.iloc[0]],
            )

    def test_brl_scores(self):
        # Constant first declaration against R$450k and R$190k.
        y = self.rows.declared_brl.head(2)
        scores = model.metrics(y, np.repeat(y.iloc[0], 2))
        self.assertEqual(scores["mae_brl"], 130000)
        self.assertAlmostEqual(scores["rmse_brl"], 183847.7631, places=3)
        self.assertEqual(scores["r2"], -1)
        self.assertAlmostEqual(scores["medape_pct"], 68.42105, places=4)

    def test_matched_reports_suppress_small_districts(self):
        rows = self.rows.iloc[::100]
        scores, districts = model.evaluate(rows)
        self.assertEqual(len(scores), 25)
        self.assertEqual(
            set(scores.model),
            {"median", "ridge_property", "boost_property", "ridge_geo", "boost_geo"},
        )
        self.assertTrue(scores.groupby("split").n_test.nunique().eq(1).all())
        pooled = scores.loc[scores.split.eq("spatial")]
        self.assertTrue(pooled.n_test.eq(rows.district.count()).all())
        small = districts.test_sql < 30
        self.assertTrue(small.any() and (~small).any())
        self.assertTrue(districts.mae_brl.isna().equals(small))


@unittest.skipUnless(AVAILABLE, "requires modeling dependencies")
class IntegrityTests(unittest.TestCase):
    def test_changed_manifest_stops_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / "itbi_geo.manifest.json").touch()
            with self.assertRaisesRegex(ValueError, "manifest"):
                model.publish(cache, cache / "out")
            self.assertFalse((cache / "out").exists())
