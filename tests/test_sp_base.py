import math
import os
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import pandas as pd

from analysis import sp_base

BASE_INPUTS = ("listings.csv.gz", "distritos.geojson")
URBAN_INPUTS = (
    "estacao_metro.geojson",
    "estacao_metro_projetada.geojson",
    "estacao_trem.geojson",
    "equipamento_saude_hospital.geojson",
)
CENSUS_INPUTS = (
    "densidade.geojson",
    "2022_tracts_basico_v1.0.0.parquet",
    "2022_tracts_responsavelrenda_v1.0.0.parquet",
)


def snapshot_copy(test, variable, inputs):
    """Stage only raw inputs, so builds cannot reuse or replace durable layers."""
    source = Path(os.environ[variable])
    cache = Path(test.enterContext(tempfile.TemporaryDirectory()))
    for name in inputs:
        shutil.copyfile(source / name, cache / name)
    return cache


class SnapshotTests(unittest.TestCase):
    def test_reject_cache_drift_before_fetch(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            (cache / "listings.csv.gz").write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                sp_base.load_base(cache)

    @unittest.skipUnless(os.environ.get("SP_CACHE"), "requires verified local snapshot")
    def test_snapshot(self):
        rows = sp_base.load_base(Path(os.environ["SP_CACHE"]))
        self.assertEqual((len(rows), rows.id.nunique()), (46621, 46621))
        self.assertEqual(rows.host_id.nunique(), 16640)
        self.assertEqual(rows.cents.gt(0).sum(), 44492)
        self.assertEqual(rows.cents.isna().sum(), 2129)
        self.assertEqual(rows.district_code.nunique(), 96)
        self.assertEqual(rows.near.sum(), 10877)
        self.assertEqual(rows.scrape_id.unique().tolist(), ["20261202011417"])


def points(*records):
    """Projected metre fixtures, with opaque listing and host keys."""
    return pd.DataFrame(records, columns=[
        "id", "x_m", "y_m", "host_id", "room_type", "accommodates",
    ])


class CompetitionTests(unittest.TestCase):
    def test_inclusive_counts_and_colocated_peer(self):
        rows = points(
            ("9007199254740993", 0, 0, "a", "Private room", "2"),
            ("2", 0, 0, "a", "Private room", "2"),
            ("3", 150, 200, "b", "Private room", "1"),
            ("4", -500, 0, "a", "Entire home/apt", "2"),
            ("5", 1000, 0, "c", "Private room", "2"),
            ("6", 1001, 0, "c", "Private room", "2"),
        )
        result = sp_base.competition(rows).set_index("id").loc["9007199254740993"]
        self.assertEqual([result[f"count_{r}"] for r in (250, 500, 1000)], [2, 3, 4])
        self.assertAlmostEqual(result.density_500, 3.8197186342)

    def test_exact_comparables_host_concentration_and_unbounded_nearest(self):
        rows = points(
            ("1", 0, 0, "a", "Private room", "2"),
            ("2", 0, 0, "a", "Private room", "2"),
            ("3", 0, 40, "a", "Private room", "1"),
            ("4", 0, 90, "b", "Shared room", "2"),
            ("5", 0, 3500, "a", "Private room", "2"),
        )
        result = sp_base.competition(rows).set_index("id")
        self.assertAlmostEqual(result.loc["1", "comparable_density_500"], 1.2732395447)
        self.assertAlmostEqual(result.loc["1", "host_hhi_500"], 5 / 9)
        self.assertEqual(result.loc["1", "nearest_m"], 0)
        self.assertEqual(result.loc["5", "nearest_m"], 3410)
        self.assertTrue(pd.isna(result.loc["5", "host_hhi_1000"]))

    def test_invalid_coordinates_fail_closed(self):
        with self.assertRaises(ValueError):
            sp_base.competition(points(("1", math.nan, 0, "a", "Private room", "2")))

    def test_duplicate_key_fails_closed(self):
        row = ("1", 0, 0, "a", "Private room", "2")
        with self.assertRaises(ValueError):
            sp_base.competition(points(row, row))

    def test_price_independent_and_monotone(self):
        rows = points(
            ("1", 0, 0, "a", "Private room", "2"),
            ("2", 380, 0, "b", "Private room", "2"),
            ("3", 700, 0, "a", "Private room", "2"),
        )
        result = sp_base.competition(rows)
        pd.testing.assert_frame_equal(
            result, sp_base.competition(rows.assign(price=["", "$5.00", "$9.00"]))
        )
        for prefix in ("count_", "comparable_count_"):
            self.assertTrue((result[prefix+"250"] <= result[prefix+"500"]).all())
            self.assertTrue((result[prefix+"500"] <= result[prefix+"1000"]).all())


class CacheTests(unittest.TestCase):
    def test_acquire_verifies_cache_and_stays_offline_by_default(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            url = "https://example.invalid/input"
            with self.assertRaises(FileNotFoundError):
                sp_base.acquire(cache, "input", url, Path.read_bytes)
            (cache / "input").write_bytes(b"local")
            self.assertEqual(sp_base.acquire(cache, "input", url, Path.read_bytes), b"local")

    def test_feature_roundtrip_and_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            ids = ["9007199254740993", "2"]
            rows = pd.DataFrame({"id": ids[::-1], "n": [0, 7]})
            dictionary = {"id": "Listing ID", "n": "Peer count"}
            sp_base.write_features(cache, "demo", rows, ids, dictionary, [])
            result = sp_base.read_features(cache, "demo", ids)
            self.assertEqual(result.set_index("id").loc[ids[0], "n"], "7")
            with self.assertRaises(ValueError):
                sp_base.write_features(cache, "demo", rows, ids[:1], dictionary, [])
            with self.assertRaises(ValueError):
                sp_base.write_features(cache, "demo", rows, ids, {}, [])
            (cache / "demo.csv.gz").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                sp_base.read_features(cache, "demo", ids)

    @unittest.skipUnless(os.environ.get("SP_CACHE"), "requires verified local snapshot")
    def test_build_against_brute_force(self):
        cache = snapshot_copy(self, "SP_CACHE", BASE_INPUTS)
        rows = sp_base.build(cache)
        base = sp_base.read_features(cache, "base", rows.id)
        pd.testing.assert_frame_equal(base[list(sp_base.source.FIELDS)], rows[list(sp_base.source.FIELDS)])
        result = sp_base.read_features(cache, "competition", rows.id).set_index("id")
        coords = list(zip(rows.x_m, rows.y_m, strict=True))
        hosts = rows.host_id.tolist()
        scopes = list(zip(rows.room_type, rows.accommodates, strict=True))
        for i in range(0, 46621, 1999):
            distances = [math.dist(coords[i], p) for p in coords]
            distances[i] = math.inf
            row = result.loc[rows.id.iat[i]]
            self.assertAlmostEqual(float(row.nearest_m), min(distances))
            for r in (250, 500, 1000):
                peers = [j for j, d in enumerate(distances) if d <= r]
                self.assertEqual(int(row[f"count_{r}"]), len(peers))
                similar = sum(scopes[i] == scopes[j] for j in peers)
                self.assertEqual(int(row[f"comparable_count_{r}"]), similar)
                if peers:
                    sizes = Counter(hosts[j] for j in peers)
                    hhi = sum((n / len(peers))**2 for n in sizes.values())
                    self.assertAlmostEqual(float(row[f"host_hhi_{r}"]), hhi)

    def test_output_cannot_replace_raw_listings(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(ValueError):
            sp_base.write_features(
                Path(folder), "listings", pd.DataFrame({"id": ["1"]}),
                ["1"], {"id": "ID"}, [],
            )
