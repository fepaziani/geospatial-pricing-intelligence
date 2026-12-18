import importlib.util
import os
import unittest
from pathlib import Path

import pandas as pd
from test_sp_base import BASE_INPUTS, CENSUS_INPUTS, points, snapshot_copy

from analysis import sp_base, sp_ibge


class CensusTests(unittest.TestCase):
    def test_private_stock_and_occupied_denominators(self):
        basic = pd.DataFrame(
            {
                "area_km2": [2, 1, 3],
                "V0001": [50, 6, 0],
                "V0003": [20, 0, 3],
                "V0007": [15, 0, 0],
                "V0005": [3, 0, 0],
            }
        )
        result = sp_ibge.indicators(basic)
        self.assertEqual(result.population_km2.tolist(), [25, 6, 0])
        self.assertEqual(result.private_units_km2.tolist(), [10, 0, 1])
        self.assertEqual(result.occupied_share.iloc[0], 0.75)
        self.assertTrue(pd.isna(result.occupied_share.iloc[1]))
        self.assertEqual(result.occupied_share.iloc[2], 0)
        self.assertEqual(result.residents_per_occupied.iloc[0], 3)
        self.assertTrue(result.residents_per_occupied.iloc[1:].isna().all())

    def test_reject_invalid_area(self):
        basic = pd.DataFrame(
            {"area_km2": [0], "V0001": [1], "V0003": [1], "V0007": [1], "V0005": [1]}
        )
        with self.assertRaises(ValueError):
            sp_ibge.indicators(basic)

    def test_tract_cardinality_and_missing_income(self):
        polygons = pd.DataFrame({"tract": ["355030801000001", "355030801000002"]})
        basic = polygons.iloc[::-1].assign(V0001=[0, 5])
        income = polygons.iloc[:1].assign(V06004=[1234])
        result = sp_ibge.combine(polygons, basic, income)
        self.assertEqual(result.V0001.tolist(), [5, 0])
        self.assertTrue(pd.isna(result.V06004.iloc[1]))
        for frames in (
            (polygons, basic.iloc[:1], income),
            (polygons, basic, pd.concat([income, income])),
            (polygons, basic, pd.DataFrame({"tract": ["355030801000003"]})),
            (pd.concat([polygons, polygons]), basic, income),
        ):
            with self.assertRaises(ValueError):
                sp_ibge.combine(*frames)


@unittest.skipUnless(importlib.util.find_spec("shapely"), "optional spatial analysis")
class SpatialTests(unittest.TestCase):
    def test_shared_edge_overlap_outside_and_inclusive_distance(self):
        import shapely as sh

        polygons = pd.DataFrame(
            {
                "tract": ["a", "b", "c"],
                "geometry": [
                    sh.box(0, 0, 500, 500),
                    sh.box(500, 0, 900, 500),
                    sh.box(600, 0, 800, 500),
                ],
            }
        )
        rows = points(*[(str(x), x, 250, "1", "room", "2") for x in (500, 700, -1, 150, 200, 900)])
        result = sp_ibge.assign(rows, polygons)
        self.assertEqual(
            result.tract_status.tolist(),
            ["ambiguous", "ambiguous", "outside", "matched", "matched", "boundary"],
        )
        self.assertTrue(result.tract.iloc[[0, 1, 2, 5]].isna().all())
        self.assertEqual(result.tract.iloc[3:5].tolist(), ["a", "a"])
        self.assertEqual(result.tract_near.iloc[3:5].tolist(), [True, False])

    def test_district_crossings_exclude_touches_and_tiny_slivers(self):
        import shapely as sh

        tracts = pd.DataFrame(
            {"tract": ["a", "b", "c"], "geometry": [sh.box(0, 0, x, 10) for x in (100, 101, 150)]}
        )
        districts = [sh.box(0, 0, 100, 10), sh.box(100, 0, 200, 10)]
        result = sp_ibge.crossings(tracts, districts)
        self.assertEqual(result.tolist(), [False, False, True])


@unittest.skipUnless(os.environ.get("SP_IBGE_CACHE"), "local census inputs")
class SnapshotTests(unittest.TestCase):
    def test_verified_snapshot(self):
        cache = snapshot_copy(self, "SP_IBGE_CACHE", CENSUS_INPUTS)
        tracts = sp_ibge.load_tracts(cache)
        self.assertEqual(tracts.tract.nunique(), 27301)
        self.assertEqual(tracts.V0001.sum(), 11451999)
        self.assertEqual(tracts.V0002.sum(), 4996529)
        self.assertEqual(tracts.V06004.isna().sum(), 629)
        self.assertEqual(tracts.district.nunique(), 96)

    def test_id_layer_and_district_context(self):
        cache = snapshot_copy(self, "SP_IBGE_CACHE", BASE_INPUTS + CENSUS_INPUTS)
        audit = sp_ibge.build(cache)
        rows = pd.read_csv(cache / "listings.csv.gz", usecols=["id"], dtype=str)
        result = sp_base.read_features(cache, "ibge", rows.id)
        published = Path(__file__).resolve().parents[1] / "docs/airbnb-sp/ibge-districts.csv"
        self.assertEqual(audit.to_csv(), published.read_text(encoding="utf8"))
        self.assertEqual(len(audit), 96)
        self.assertEqual(audit.listings.sum(), 46621)
        self.assertEqual(audit.matched.sum(), 46620)
        self.assertEqual(audit.loc["VILA SONIA", "excluded"], 1)
        self.assertEqual(audit.tract_near.sum(), 46524)
        self.assertEqual(audit.disagrees.sum(), 243)
        self.assertEqual(audit.income_null.sum(), 1030)
        self.assertEqual(result.district_population_km2.eq("").sum(), 0)
        self.assertEqual(result.district_private_units_km2.nunique(), 96)
        self.assertEqual(result.head_income_brl.eq("").sum(), audit.income_null.sum())
        self.assertEqual(result.population_km2.eq("").sum(), audit.excluded.sum())
