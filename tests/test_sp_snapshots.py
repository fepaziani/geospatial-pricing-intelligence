import unittest

import pandas as pd

from analysis import airbnb_sp, sp_properties, sp_snapshots


def sample():
    fields = dict.fromkeys((*airbnb_sp.FIELDS, *sp_properties.RAW), "")
    fields.update(
        id="9007199254740993",
        price="$1,234.56",
        source="city scrape",
        scrape_id="20260614072545",
        last_scraped="2026-06-15",
        latitude="-23.55",
        longitude="-46.63",
    )
    return pd.DataFrame([fields], dtype="string")


class SnapshotTests(unittest.TestCase):
    def test_only_confirmed_current_prices_are_targets(self):
        raw = sample()
        rows = pd.concat(
            [
                raw,
                raw.assign(id="2", source="previous scrape"),
                raw.assign(id="3", source=""),
            ],
            ignore_index=True,
        )
        result = sp_snapshots.normalize(rows, "2026-06-14")
        self.assertEqual(result.target_brl.dropna().tolist(), [1234.56])
        self.assertEqual(result.eligible.tolist(), [True, False, False])

    def test_duplicate_in_same_snapshot(self):
        with self.assertRaisesRegex(ValueError, "Duplicate listing"):
            sp_snapshots.normalize(pd.concat([sample(), sample()]), "2026-06-14")

    def test_future_features_excluded(self):
        raw = sample().assign(
            estimated_revenue_l365d="123",
            district_code="35",
            price_quote_total_price="999",
            availability_365="12",
        )
        result = sp_snapshots.normalize(raw, "2026-06-14")
        self.assertFalse(set(raw.columns[-4:]).intersection(result))

    def test_wrong_collection_window(self):
        with self.assertRaisesRegex(ValueError, "collection"):
            sp_snapshots.normalize(
                sample().assign(last_scraped="2026-12-02"), "2026-06-14"
            )

    def test_unverified_cache(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as cache:
            (Path(cache) / "2026-06-14.gz").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                sp_snapshots.load_snapshot(Path(cache), "2026-06-14")

    def test_projected_coordinates(self):
        rows = sp_snapshots.normalize(sample(), "2026-06-14")
        self.assertAlmostEqual(rows.x_m.iloc[0], 333500, delta=500)
        self.assertAlmostEqual(rows.y_m.iloc[0], 7394500, delta=500)

    def test_cli_writes_dated_inventory(self):
        import os
        from pathlib import Path

        if "SP_SNAPSHOT_CACHE" not in os.environ:
            self.skipTest("Requires private listings")
        cache = Path(os.environ["SP_SNAPSHOT_CACHE"])
        sp_snapshots.main([str(cache)])
        rows = pd.read_parquet(cache / "snapshots.parquet")
        self.assertEqual(
            rows.groupby("snapshot").eligible.sum().tolist(), [41832, 0, 44172]
        )
        self.assertFalse(rows.duplicated(["snapshot", "id"]).any())
