import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

import pandas as pd

from analysis import sp_model, sp_validation
from tests.test_sp_model import history


@unittest.skipUnless(find_spec("sklearn"), "requires requirements-model.txt")
class ValidationTests(unittest.TestCase):
    def test_calibration_rank_and_nonnegative_bounds(self):
        # n=19, rank 18. The largest residual must not enter.
        actual = pd.Series([100 + i for i in range(1, 20)])
        radius = sp_validation.radius90(actual, [100] * 19)
        self.assertEqual(radius, 18)
        self.assertEqual(
            sp_validation.interval([10, 100], radius).values.tolist(),
            [[10, 0, 28], [100, 82, 118]],
        )
        with self.assertRaises(ValueError):
            sp_validation.radius90(actual[:8], [100] * 8)

    def test_freeze_and_reload_without_final_labels(self):
        import joblib

        rows = history()
        cal = pd.concat(
            [
                rows.iloc[[4]].assign(id=key, target_brl=114)
                for key in ["1", "10", "22", "26", "3", "31", "33", "4", "43"]
            ]
        )
        rows = pd.concat([rows.iloc[:4], cal, rows.iloc[6:]], ignore_index=True)
        with tempfile.TemporaryDirectory() as tmp:
            locked = Path(tmp) / "locked"
            out = Path(tmp) / "frozen"
            sp_model.tune(rows, locked)
            sp_validation.freeze(rows.iloc[:13], locked, out)
            bundle = joblib.load(out / "bundle.joblib")
            query = rows.iloc[-2:].drop(columns="target_brl").copy()
            query.iloc[1, query.columns.get_loc("neighbourhood_cleansed")] = "New"
            result = sp_validation.predict(bundle, query)
            self.assertEqual(result.index.tolist(), query.index.tolist())
            self.assertAlmostEqual(result.point_brl.iloc[0], 14.14213562)
            self.assertAlmostEqual(result.upper_brl.iloc[0], 114)
            self.assertEqual(result.support.tolist(), [4, 0])
            self.assertEqual(result.source.tolist(), ["sparse", "unseen"])
            for error in result.oof_mae_brl:
                self.assertAlmostEqual(error, 141.6566535)

    def test_local_brl_steps_and_district_support(self):
        import joblib

        # Three price levels determined by beds alone, repeated across space.
        rows = pd.concat([history().iloc[[0]]] * 300, ignore_index=True)
        rows["id"] = rows.index.astype(str)
        rows["x_m"] = rows.index
        rows["beds"] = rows.index % 3 + 1
        rows["target_brl"] = 100 * rows.beds
        rows.loc[0, "neighbourhood_cleansed"] = "Rare"
        rows = pd.concat([rows, history().iloc[[-1]]], ignore_index=True)
        with tempfile.TemporaryDirectory() as tmp:
            locked = Path(tmp) / "locked"
            out = Path(tmp) / "frozen"
            sp_model.tune(rows, locked)
            sp_validation.freeze(rows, locked, out)
            bundle = joblib.load(out / "bundle.joblib")
            query = rows.iloc[[3, 5]]
            result = sp_validation.predict(bundle, query)
            self.assertEqual(result.source.tolist(), ["district", "district"])
            # IDs 1..299 include 182 development keys. ID 0 is in Rare.
            self.assertEqual(result.support.tolist(), [182, 182])
            self.assertAlmostEqual(result.base_brl.iloc[0], 200, delta=1)
            self.assertAlmostEqual(result.delta_beds.iloc[0], -100, delta=1)
            self.assertAlmostEqual(result.delta_beds.iloc[1], 100, delta=1)
            total = result.base_brl + result.filter(regex="^delta_").sum(axis=1)
            pd.testing.assert_series_equal(total, result.point_brl, check_names=False)
            pd.testing.assert_frame_equal(
                result, sp_validation.predict(joblib.load(out / "bundle.joblib"), query)
            )

    def test_matched_final_metrics_and_history(self):
        rows = history()
        june = rows.iloc[:4].assign(target_brl=100)
        cal = pd.concat(
            [
                rows.iloc[[4]].assign(id=key, target_brl=110)
                for key in ["1", "10", "22", "26", "3", "31", "33", "4", "43"]
            ]
        )
        # Two final bucket IDs, one seen only in September.
        final = rows.iloc[[-1]].assign(target_brl=100)
        other = final.assign(id="15", target_brl=120, neighbourhood_cleansed="Other")
        prior = final.assign(snapshot="2026-09-14", eligible=False)
        rows = pd.concat([june, cal, prior, final, other], ignore_index=True)
        with tempfile.TemporaryDirectory() as tmp:
            locked = Path(tmp) / "locked"
            out = Path(tmp) / "frozen"
            sp_model.tune(rows, locked)
            sp_validation.freeze(rows, locked, out)
            scores = sp_validation.score(rows, out)
            self.assertEqual(set(scores.model), {"baseline", "winner"})
            self.assertEqual(set(scores.snapshot), {"2026-12-02"})
            pooled = scores.query("district == 'ALL' and history == 'all'")
            self.assertEqual(pooled.n.tolist(), [2, 2])
            for row in pooled.itertuples():
                self.assertAlmostEqual(row.mae_brl, 10)
                self.assertAlmostEqual(row.rmse_brl, 14.14213562)
                self.assertEqual(row.coverage, 0.5)
                self.assertAlmostEqual(row.width_brl, 20)
            self.assertEqual(
                scores.query(
                    "district == 'Other' and history == 'new'"
                ).coverage.tolist(),
                [0, 0],
            )
            self.assertEqual(
                scores.query(
                    "district == 'Source' and history == 'repeat'"
                ).coverage.tolist(),
                [1, 1],
            )
