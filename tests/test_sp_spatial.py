import importlib.util
import os
import unittest

import pandas as pd

if importlib.util.find_spec("shapely"):
    import shapely as sh

    from analysis import sp_spatial as spatial


def strip(n):
    return pd.Series([sh.box(i * 10, 0, i * 10 + 10, 10) for i in range(n)])


@unittest.skipUnless(importlib.util.find_spec("shapely"), "analysis dependency")
class SpatialTests(unittest.TestCase):
    def test_row_standardized_strip(self):
        result = spatial.moran(pd.Series([1, 1, 3, 3]), strip(4), permutations=99)
        self.assertEqual(result.global_i, 0.5)
        self.assertEqual(result.local.I.tolist(), [1, 0, 0, 1])
        self.assertEqual(result.local.quadrant.tolist(), ["LL", "tie", "tie", "HH"])

    def test_alternating_and_isolated(self):
        shapes = strip(7)
        x = pd.Series([1, 3, 1, 3, None, 100, None])
        result = spatial.moran(x.sort_index(ascending=False), shapes, permutations=99)
        self.assertEqual(result.global_i, -1)
        self.assertEqual(result.local.index.tolist(), [0, 1, 2, 3])
        self.assertEqual(result.islands, [5])
        with self.assertRaises(ValueError):
            spatial.moran(pd.Series([1] * 7), shapes)

    def test_permutation_ties_and_bh(self):
        # Two of six arrangements as extreme globally. Endpoint matches
        # one of three possible neighbors. Middle sites always as extreme.
        x = pd.Series([1, 1, 3, 3])
        a = spatial.moran(x, strip(4), seed=4)
        b = spatial.moran(x, strip(4), seed=4)
        pd.testing.assert_frame_equal(a.local, b.local)
        self.assertEqual(a.p, b.p)
        self.assertAlmostEqual(a.p, 1 / 3, delta=0.02)
        self.assertAlmostEqual(a.local.p[0], 1 / 3, delta=0.02)
        self.assertEqual(a.local.p[1], 1)
        self.assertAlmostEqual(a.local.q[0], 2 / 3, delta=0.04)

    def test_current_denominators(self):
        from test_sp_properties import fixture

        from analysis.sp_properties import assemble

        raw, layer = fixture()
        rows = assemble(
            raw,
            layer.assign(
                district_code="01",
                x_m="1",
                y_m="2",
                station_m="40",
                head_income_brl="5000",
                near=["False", "True", "False"],
            ),
        )
        shapes = pd.Series({"01": sh.box(0, 0, 2000, 2000)})
        summary = spatial.summarize(rows, shapes).loc["01"]
        self.assertEqual(summary.supply, 2)
        self.assertEqual(summary.priced, 1)
        self.assertEqual(summary.brl, 1234.56)
        self.assertEqual(summary.per_km2, 0.5)
        self.assertEqual(summary.peers, 1)
        self.assertEqual(spatial.summarize(rows, shapes, interior=True).supply.sum(), 1)

    def test_grid_reaggregates_prices(self):
        rows = pd.DataFrame(
            {
                "x_m": ["3999", "4000", "4100", "4500"],
                "y_m": ["1"] * 4,
                "target_brl": [10, 20, 40, None],
            }
        )
        prices, cells = spatial.grid(rows)
        self.assertEqual(prices.tolist(), [10, 30])
        self.assertEqual(cells.iloc[1].bounds, (4000, 0, 8000, 4000))

    @unittest.skipUnless(os.getenv("SP_PROPERTIES_CACHE"), "private snapshot")
    def test_snapshot(self):
        from pathlib import Path

        from analysis.sp_properties import load_properties

        cache = Path(os.environ["SP_PROPERTIES_CACHE"])
        districts = spatial.districts(cache)
        summary = spatial.summarize(load_properties(cache), districts)
        self.assertEqual(len(summary), 96)
        self.assertEqual(summary.supply.sum(), 45068)
        self.assertEqual(summary.priced.sum(), 44172)

    def test_maps(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from xml.etree import ElementTree

        summary = pd.DataFrame(
            {
                "name": ["A & B"],
                "supply": [20],
                "priced": [18],
                "brl": [310],
                "per_km2": [5],
                "q": [0.01],
                "quadrant": ["HH"],
                "p": [0.001],
            }
        )
        with TemporaryDirectory() as temp:
            spatial.maps(summary, strip(1), Path(temp))
            for layer in ["price", "supply", "lisa"]:
                root = ElementTree.parse(Path(temp) / f"{layer}.svg")
                label = root.find(".//{*}path/{*}title").text
                self.assertIn("A & B", label)
                self.assertIn("18 priced", label)
                self.assertIn("20 current", label)
