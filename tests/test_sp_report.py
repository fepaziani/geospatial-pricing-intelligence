import unittest
from importlib.util import find_spec

import pandas as pd

from analysis import sp_report as report


class ReportTests(unittest.TestCase):
    def test_pooled_brl_metrics(self):
        rows = pd.DataFrame({"target_brl": [10, 20, 30], "median": [10, 10, 20]})
        scores = report.metrics(rows, ["median"]).loc["median"]
        self.assertAlmostEqual(scores.mae, 6.666666667)
        self.assertAlmostEqual(scores.rmse, 8.164965809)
        self.assertEqual(scores.r2, 0)
        self.assertAlmostEqual(scores.mdape, 33.33333333)

    @unittest.skipUnless(find_spec("sklearn"), "requires requirements-model.txt")
    def test_match_holdouts_against_supply(self):
        from tests.test_sp_model import sample

        rows = sample().assign(district_code="01")
        folds = rows.loc[rows.is_current, ["id", "eligible"]].assign(
            random=[2, 1, 1, 1, 0, 0, 0, 2, 1, 2, 2, 0],
            host=[2, 2, 1, 1, 0, 0, 2, 2, 1, 1, 0, 0],
            spatial=[0] * 4 + [1] * 4 + [2] * 4,
        )
        priced = rows.loc[rows.eligible, ["id", "district", "room_type", "target_brl"]]
        pred = pd.concat(
            [
                priced.assign(scheme=k, fold=folds[k])
                for k in ("random", "host", "spatial")
            ],
            ignore_index=True,
        ).iloc[::-1]
        for name in report.MODELS:
            pred[name] = 10.0
        matched = report.match(rows, folds, pred)
        self.assertEqual(len(matched), 18)
        self.assertEqual(set(matched.district_code), {"01"})
        for bad in (
            pred.iloc[1:],
            pred.assign(id="0"),
            pred.assign(fold=2),
            pred.assign(target_brl=1),
            pred.assign(boost_C=float("nan")),
        ):
            with self.assertRaises(ValueError):
                report.match(rows, folds, bad)
        with self.assertRaises(ValueError):
            report.match(rows, folds.assign(host=0), pred)

    def test_paired_mae_changes(self):
        rows = pd.DataFrame(
            {
                "target_brl": [10, 20],
                "boost_A": [10, 30],
                "boost_B": [9, 19],
                "boost_C": [13, 17],
            }
        )
        changes = report.changes(rows, "boost")
        self.assertEqual(changes.to_dict(), {"B-A": -4, "C-B": 2, "C-A": -2})

    def test_district_support_and_signed_median(self):
        rows = pd.DataFrame(
            {
                "target_brl": [10, 20, 30, 10],
                "median": [10, 10, 10, 50],
                "district_code": ["a", "a", "a", "b"],
            }
        )
        table = report.groups(rows, "district_code", ["median"])
        self.assertEqual(table.n.tolist(), [3, 1])
        self.assertEqual(table["median"].mean(), 25)
        self.assertEqual(table["residual_median"].tolist(), [10, -40])

    def test_importance_requires_all_folds(self):
        data = pd.DataFrame(
            {
                "scheme": "spatial",
                "fold": [0, 1, 2],
                "model": "boost_C",
                "feature": "x_m",
                "n": 1024,
                "delta_mae_brl": [-5, 4, 7],
            }
        )
        scores = report.importance(data)
        self.assertEqual(scores.iloc[0]["mean"], 2)
        self.assertEqual(scores.iloc[0]["min"], -5)
        with self.assertRaises(ValueError):
            report.importance(data.assign(fold=1))

    @unittest.skipUnless(find_spec("shapely"), "requires requirements-analysis.txt")
    def test_block_report_uses_district_residuals(self):
        from tests.test_sp_spatial import strip

        rows = pd.DataFrame(
            {
                "target_brl": [11, 11, 13, 13],
                "district_code": [0, 1, 2, 3],
                "district": list("abcd"),
                "room_type": "Shared room",
                "fold": [0, 1, 1, 2],
            }
        )
        for name in report.MODELS:
            rows[name] = 10.0
        tables = report.diagnostics(rows, strip(4))
        self.assertEqual(tables["scores"].loc["boost_B", "I"], 0.5)
        self.assertEqual(tables["room_type"].loc["Shared room", "n"], 4)
