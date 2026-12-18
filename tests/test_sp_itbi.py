import os
import tempfile
import unittest
from pathlib import Path

from analysis import sp_itbi


class WorkbookTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("ITBI_CACHE"), "requires municipal workbooks")
    def test_january_2024_header_after_data(self):
        jan = next(sp_itbi.months(Path(os.environ["ITBI_CACHE"])))
        self.assertEqual(len(jan), 12151)
        first = jan.iloc[0]
        self.assertRegex(first.sql, r"^001[0-9]{8}$")
        self.assertEqual(first.payment_month, "2024-01")
        self.assertEqual(first.source_row, 1)
        self.assertEqual(str(first.transaction_date.date()), "2024-01-16")
        self.assertEqual(first.declared_brl, 450000)
        self.assertEqual(first.vvr_brl, 190531)
        self.assertEqual(first.land_m2, 72)
        self.assertEqual(first.built_m2, 120)

    def test_changed_cache_stops_before_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / "2024.xlsx").touch()
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                sp_itbi.build(cache)

    @unittest.skipUnless(os.getenv("ITBI_CACHE"), "requires municipal workbooks")
    def test_complete_snapshot_keeps_unexplained_cells(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        cache = Path(directory)
        for year in (2024, 2025, 2026):
            name = f"{year}.xlsx"
            (cache / name).symlink_to(Path(os.environ["ITBI_CACHE"]).resolve() / name)
        sp_itbi.publish(cache)
        rows = sp_itbi.load(cache)
        self.assertEqual(rows.price_cents.iloc[0], 45000000)
        self.assertFalse(rows.loc[rows.extra_cell, "price_cents"].notna().any())
        self.assertEqual(rows.payment_month.nunique(), 34)
        self.assertEqual(rows.extra_ac.count(), 8)
        self.assertEqual(
            rows.query(
                "payment_month == '2025-04' and source_row == 15119"
            ).extra_ac.item(),
            1986,
        )
        bad = rows.query("payment_month == '2024-02' and source_row == 7877")
        self.assertEqual(len(bad), 1)
        self.assertTrue(bad.sql.isna().all())


@unittest.skipUnless(os.getenv("ITBI_CACHE"), "requires municipal workbooks")
class SalesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jan = next(sp_itbi.months(Path(os.environ["ITBI_CACHE"])))

    def test_price_uses_declaration_and_built_area(self):
        rows = sp_itbi.classify(self.jan).set_index("source_row")
        self.assertEqual(rows.loc[5, "tax_base_brl"], 211008)
        self.assertEqual(rows.loc[5, "price_cents"], 17000000)
        self.assertEqual(rows.loc[5, "area_m2"], 35)
        self.assertAlmostEqual(rows.loc[5, "brl_per_built_m2"], 4857.14285714)
        self.assertEqual(rows.loc[1, "brl_per_built_m2"], 3750)

    def test_only_full_residential_sales_in_window_receive_targets(self):
        rows = sp_itbi.classify(self.jan).set_index("source_row")
        self.assertEqual(rows.loc[12151, "share_pct"], 50)
        self.assertEqual(
            rows.loc[[4, 6, 12, 12151], "decision"].tolist(),
            ["other_use", "date_outside", "other_nature", "not_full"],
        )
        targets = ["price_cents", "area_m2", "brl_per_built_m2"]
        self.assertTrue(rows.loc[[4, 6, 12, 12151], targets].isna().all().all())

    def test_quarantine_ambiguous_groups_and_extremes(self):
        rows = sp_itbi.classify(self.jan).set_index("source_row")
        self.assertTrue(rows.loc[46, "exact_repeat"])
        self.assertTrue(rows.loc[46, "multiple_sql"])
        self.assertTrue(rows.loc[[990, 991], "sql_day_repeat"].all())
        self.assertTrue(rows.loc[506, "rate_tail"])
        self.assertTrue(rows.loc[[46, 506, 990, 991], "price_cents"].isna().all())


class ManifestTests(unittest.TestCase):
    def test_modified_output_stops_offline_read(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / "itbi.parquet").touch()
            (cache / "itbi.manifest.json").write_text('{"sha256": "invalid"}')
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                sp_itbi.load(cache)

    def test_incomplete_manifest_stops_before_parquet_read(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / "itbi.parquet").touch()
            (cache / "itbi.manifest.json").write_text(
                '{"rows": 0, "sha256": "e3b0c44298fc1c149afbf4c8996fb924'
                '27ae41e4649b934ca495991b7852b855"}'
            )
            with self.assertRaisesRegex(ValueError, "incomplete"):
                sp_itbi.load(cache)
