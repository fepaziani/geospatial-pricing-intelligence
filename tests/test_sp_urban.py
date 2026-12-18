import csv
import hashlib
import json
import os
import unittest
from pathlib import Path

import pandas as pd
from test_sp_base import BASE_INPUTS, URBAN_INPUTS, points, snapshot_copy

from analysis import sp_urban


class UrbanTests(unittest.TestCase):
    def test_transfers_and_duplicate_points_have_one_center_per_complex(self):
        stations = [
            ("PAULISTA", 0, 0),
            ("CONSOLAÇÃO", 100, 0),
            ("PAULISTA", 0, 0),
            ("LAPA (LINHA 7)", 200, 0),
            ("LAPA (LINHA 8)", 210, 0),
            ("PALMEIRAS-BARRA FUNDA", 0, 200),
            ("PALMEIRAS - BARRA FUNDA", 0, 300),
            ("SANTO AMARO", 400, 0),
            ("SANTO AMARO (LINHA 9)", 400, 200),
        ]
        self.assertCountEqual(
            sp_urban.complexes(stations),
            [
                (50, 0),
                (200, 0),
                (210, 0),
                (0, 250),
                (400, 100),
            ],
        )

    def test_unbounded_projected_distances_with_empty_layer_and_coincidence(self):
        rows = points(
            ("9007199254740993", 0, 0, "a", "", ""), ("2", 300, 400, "b", "", "")
        )
        result = sp_urban.access(rows, [("LUZ", 300, 400)], [], [(3000, 4000)])
        self.assertEqual(result.id.tolist(), rows.id.tolist())
        self.assertEqual(result.metro_m.tolist(), [500, 0])
        self.assertTrue(pd.isna(result.rail_m).all())
        self.assertEqual(result.station_m.tolist(), [500, 0])
        self.assertEqual(result.hospital_m.tolist(), [5000, 4500])


@unittest.skipUnless(os.environ.get("SP_CACHE"), "requires verified local snapshot")
class SnapshotTests(unittest.TestCase):
    def test_december_distances(self):
        cache = snapshot_copy(self, "SP_CACHE", BASE_INPUTS + URBAN_INPUTS)
        result = sp_urban.build(cache)
        manifest = json.loads((cache / "urban.manifest.json").read_bytes())
        published = Path(__file__).resolve().parents[1] / "docs/airbnb-sp/manifest.csv"
        expected = []
        with published.open(encoding="utf8") as file:
            for row in csv.DictReader(file):
                if row["file"] in BASE_INPUTS + URBAN_INPUTS:
                    # WFS may reorder features or change the export timestamp.
                    entry = {key: row[key] for key in ("file", "url", "vintage", "credit", "license")}
                    with (cache / row["file"]).open("rb") as raw:
                        entry["sha256"] = hashlib.file_digest(raw, "sha256").hexdigest()
                    expected.append(entry)
        self.assertEqual(len(expected), 6)
        self.assertCountEqual(manifest["sources"], expected)
        self.assertEqual((len(result), result.id.nunique()), (46621, 46621))
        self.assertFalse(result.isna().any().any())
        # Independent PROJ + scalar scan on the pinned order (urban.md).
        # Only aggregate reference values belong in Git.
        sample = result.iloc[::499]
        self.assertEqual(len(sample), 94)
        for column, total in {
            "metro_m": 83961.791705,
            "rail_m": 237777.628906,
            "station_m": 63541.924535,
            "hospital_m": 142419.263685,
        }.items():
            self.assertAlmostEqual(sample[column].sum(), total, delta=0.01)


class CoverageTests(unittest.TestCase):
    def test_coverage_includes_district_without_local_sites(self):
        rows = pd.DataFrame(
            {
                "district_code": ["01", "02"],
                "district": ["A", "B"],
                "id": ["1", "2"],
                "x_m": [0, 10],
                "y_m": [0, 0],
            }
        )
        stations = [("LUZ", 0, 0), ("LUZ", 2, 0)]
        hospitals = [(3, 0), (3, 0)]
        layer = sp_urban.access(rows, stations, [], hospitals)
        report = sp_urban.coverage(rows, layer, stations, hospitals, lambda x, y: "01")
        self.assertEqual(report.station_sites.tolist(), [1, 0])
        self.assertEqual(report.station_records.tolist(), [2, 0])
        self.assertEqual(report.hospital_sites.tolist(), [1, 0])
        self.assertEqual(report.complete.tolist(), [0, 0])
        self.assertEqual(report.station_measured.tolist(), [1, 1])
