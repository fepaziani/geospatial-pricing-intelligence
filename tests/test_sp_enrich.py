import os
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from test_sp_base import BASE_INPUTS, CENSUS_INPUTS, URBAN_INPUTS, snapshot_copy

from analysis import sp_enrich


class EnrichmentTests(unittest.TestCase):
    def test_join_by_text_id_preserves_order_blanks_and_price_independence(self):
        rows = pd.DataFrame(
            {
                "id": ["9007199254740993", "2"],
                "price": ["", "$5.00"],
                "cents": ["", "500"],
            }
        )
        peers = pd.DataFrame({"id": ["2", "9007199254740993"], "count_500": ["1", "0"]})
        census = rows[["id"]].assign(tract=["", "355030842000772"])
        access = rows[["id"]].assign(station_m=["125", "0"])
        result = sp_enrich.combine(rows, peers, census, access)
        self.assertEqual(
            result.iloc[0].tolist(), ["9007199254740993", "", "", "0", "", "125"]
        )
        changed = sp_enrich.combine(
            rows.assign(price="$7.00", cents="700"), peers, census, access
        )
        pd.testing.assert_frame_equal(result.iloc[:, 3:], changed.iloc[:, 3:])

    def test_reject_duplicate_lost_extra_or_numeric_keys(self):
        base = pd.DataFrame({"id": ["1", "2"]})
        for ids in (["1", "1"], ["2"], ["1", "3"], ["1", "2", "3"], [1, 2]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                sp_enrich.combine(base, base, pd.DataFrame({"id": ids}), base)

    def test_reject_raw_drift_before_publishing(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            (cache / "listings.csv.gz").write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                sp_enrich.build(cache)
            self.assertFalse((cache / "enriched.csv.gz").exists())

    @unittest.skipUnless(
        os.environ.get("SP_ENRICH_CACHE"), "requires all nine cached inputs"
    )
    def test_snapshot_round_trip(self):
        cache = snapshot_copy(
            self, "SP_ENRICH_CACHE", BASE_INPUTS + CENSUS_INPUTS + URBAN_INPUTS
        )
        raw = pd.read_csv(
            cache / "listings.csv.gz",
            dtype="string",
            usecols=["id", "price"],
            keep_default_na=False,
        )
        result = sp_enrich.build(cache)
        pd.testing.assert_frame_equal(result[["id", "price"]], raw)
        self.assertEqual(result.shape, (46621, 53))
        self.assertEqual(result.id.nunique(), 46621)
        self.assertEqual(pd.to_numeric(result.cents).gt(0).sum(), 44492)
        self.assertEqual(result.district_code.nunique(), 96)
        self.assertEqual(result.near.eq("True").sum(), 10877)
        self.assertEqual(result.tract.eq("").sum(), 1)
        self.assertEqual(result.host_hhi_500.eq("").sum(), 196)
        self.assertEqual(result.station_m.eq("").sum(), 0)

    def test_district_samples_count_blanks_and_repeated_hosts(self):
        rows = pd.DataFrame(
            {
                "district_code": ["01", "01"],
                "district": ["A", "A"],
                "host_id": ["3", "3"],
                "cents": ["200", ""],
                "near": ["False", "True"],
                "source": ["city scrape", "previous scrape"],
                "id": ["1", "2"],
                "tract": ["", "355030842000772"],
            }
        )
        audit = sp_enrich.district_samples(rows)
        self.assertEqual(
            audit.loc[
                ("01", "A"),
                ["listings", "hosts", "priced", "near", "previous", "missing_tract"],
            ].tolist(),
            [2, 1, 1, 1, 1, 1],
        )

    def test_current_supply_ignores_carried_peers_and_all_prices(self):
        rows = pd.DataFrame(
            {
                "id": ["1", "2", "3"],
                "x_m": ["0", "10", "400"],
                "y_m": ["0"] * 3,
                "host_id": ["1", "2", "3"],
                "source": ["city scrape", "previous scrape", "city scrape"],
                "room_type": ["Private room"] * 3,
                "accommodates": ["2"] * 3,
                "price": ["", "$5.00", "$3.00"],
                "cents": ["", "500", "300"],
            }
        )
        result = sp_enrich.current_supply(rows)
        self.assertEqual(result.id.tolist(), ["1", "3"])
        self.assertEqual(result.count_250.tolist(), [0, 0])
        self.assertEqual(result.count_500.tolist(), [1, 1])
        pd.testing.assert_frame_equal(
            result, sp_enrich.current_supply(rows.drop(columns=["price", "cents"]))
        )

    def test_coverage_distinguishes_zero_from_blank(self):
        report = sp_enrich.coverage(
            pd.DataFrame({"count_250": ["0", "1"], "tract": ["", "355030842000772"]})
        )
        self.assertEqual(report.loc["count_250", "present"], 2)
        self.assertEqual(report.loc["tract", "missing"], 1)

    def test_build_command_requires_verified_inputs(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            self.assertRaises(FileNotFoundError),
        ):
            sp_enrich.main([folder])
