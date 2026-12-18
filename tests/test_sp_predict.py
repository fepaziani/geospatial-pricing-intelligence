import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

import pandas as pd

from analysis import sp_model, sp_validation
from tests.test_sp_model import history

QUERY = {
    "latitude": -23.55,
    "longitude": -46.63,
    "district": "Source",
    "room_type": "Private room",
    "property_type": "Apartment",
    "accommodates": 2,
}


@unittest.skipUnless(find_spec("sklearn"), "requires requirements-model.txt")
class PredictionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from analysis.sp_predict import Predictor

        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        rows = history()
        cal = pd.concat(
            [
                rows.iloc[[4]].assign(id=k, target_brl=114)
                for k in ["1", "10", "22", "26", "3", "31", "33", "4", "43"]
            ]
        )
        rows = pd.concat([rows.iloc[:4], cal, rows.iloc[6:]], ignore_index=True)
        sp_model.tune(rows, root / "locked")
        sp_validation.freeze(rows.iloc[:13], root / "locked", root / "frozen")
        cls.path = root / "frozen" / "bundle.joblib"
        cls.predictor = Predictor(cls.path)

    def test_reload_sparse_and_missing_optional_fields(self):
        from analysis.sp_predict import Predictor

        other = Predictor(self.path)
        with tempfile.TemporaryDirectory() as tmp:
            moved = self.path.rename(Path(tmp) / "bundle.joblib")
            try:
                result = self.predictor.predict(QUERY)
                self.assertEqual(other.predict(QUERY), result)
            finally:
                moved.rename(self.path)
        self.assertAlmostEqual(result["point_brl"], 14.14213562)
        self.assertEqual(result["lower_brl"], 0)
        self.assertAlmostEqual(result["upper_brl"], 114)
        self.assertEqual(result["level"], 0.9)
        self.assertEqual(result["support"], 4)
        self.assertEqual(result["source"], "sparse")
        self.assertAlmostEqual(result["oof_mae_brl"], 141.6566535)

    def test_invalid_inputs(self):
        for key in QUERY:
            with self.subTest(missing=key), self.assertRaisesRegex(ValueError, key):
                self.predictor.predict({k: v for k, v in QUERY.items() if k != key})
        for key, value in [
            ("latitude", -46.63),
            ("longitude", float("inf")),
            ("district", " "),
            ("property_type", 1),
            ("room_type", "Other"),
            ("accommodates", True),
            ("accommodates", 0),
            ("beds", 1.5),
            ("bathrooms", -1),
            ("minimum_nights", 0),
            ("amenity_count", float("nan")),
            ("amenity_wifi", "false"),
            ("x_m", 1),
        ]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                self.predictor.predict({**QUERY, key: value})
        with self.assertRaisesRegex(ValueError, "maximum_nights"):
            self.predictor.predict(dict(QUERY, minimum_nights=5, maximum_nights=2))

    def test_unseen_label_and_parity_with_batch_scorer(self):
        import joblib

        from analysis.sp_predict import Predictor

        rows = pd.concat([history().iloc[[0]]] * 300, ignore_index=True)
        rows["id"] = rows.index.astype(str)
        rows["x_m"] = 333500 + rows.index
        rows["y_m"] = 7394647
        rows["target_brl"] = [
            100 if i < 140 else 200 if i < 200 else 400 for i in rows.index
        ]
        rows = pd.concat([rows, history().iloc[[-1]]], ignore_index=True)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sp_model.tune(rows, root / "locked")
            sp_validation.freeze(rows, root / "locked", root / "frozen")
            path = root / "frozen" / "bundle.joblib"
            listing = dict(
                QUERY, district="Unknown", bathrooms=1.5, amenity_wifi=True, beds=None
            )
            normalized = {key: listing.get(key) for key in sp_model.PROPERTY}
            normalized.update(
                neighbourhood_cleansed="Unknown", x_m=333624.18124, y_m=7394647.52213
            )
            expected = sp_validation.predict(
                joblib.load(path), pd.DataFrame([normalized])
            )
            actual = Predictor(path).predict(listing)
        self.assertEqual(actual["district"], "Unknown")
        self.assertEqual(actual["support"], 0)
        self.assertEqual(actual["source"], "unseen")
        self.assertLess(actual["delta_x_m"], -50)
        for key, value in expected.iloc[0].items():
            self.assertEqual(actual[key], value)
