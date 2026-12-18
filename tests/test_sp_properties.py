import os
import unittest
from pathlib import Path

import pandas as pd

from analysis import sp_properties as sp


def fixture():
    raw = pd.DataFrame(
        {
            "id": ["9007199254740993", "02", "3"],
            "price": ["$1,234.56", "", "$3.00"],
            "bathrooms": ["2", "", ""],
            "bathrooms_text": ["1 bath", "Shared half-bath", "Shared bathroom"],
            "amenities": ['["Wifi", "Kitchen"]', "[]", ""],
            "host_is_superhost": ["t", "f", ""],
        },
        dtype="string",
    )
    enriched = raw[["id", "price"]].assign(
        cents=["123456", "", "300"],
        source=["city scrape", "city scrape", "previous scrape"],
        accommodates=["2", "1", "3"],
        host_id=["7", "7", "8"],
    )
    return raw, enriched.iloc[::-1]


class PropertyTests(unittest.TestCase):
    def test_inventory_and_targets(self):
        rows = sp.assemble(*fixture())
        self.assertEqual(rows.id.tolist(), ["9007199254740993", "02", "3"])
        self.assertEqual(rows.is_current.tolist(), [True, True, False])
        self.assertEqual(rows.eligible.tolist(), [True, False, False])
        self.assertEqual(rows.unpriced_current.tolist(), [False, True, False])
        self.assertEqual(rows.target_brl.dropna().tolist(), [1234.56])

    def test_rejects_partial_or_inconsistent_layers(self):
        raw, layer = fixture()
        for changed in (
            layer.iloc[:2],
            layer.assign(id=["3", "2", "9007199254740993"]),
            layer.assign(cents="0"),
            layer.assign(price=""),
            layer.assign(id=5),
        ):
            with self.assertRaises(ValueError):
                sp.assemble(raw, changed)

    def test_property_unknowns_and_fallback(self):
        raw, layer = fixture()
        rows = sp.assemble(raw.assign(beds=["0", "", "1"]), layer)
        self.assertEqual(rows.bathrooms.dropna().tolist(), [2, 0.5])
        self.assertEqual(rows.beds.dropna().tolist(), [0, 1])
        self.assertEqual(rows.amenity_count.dropna().tolist(), [2, 0])
        self.assertEqual(rows.amenity_wifi.dropna().tolist(), [True, False])
        self.assertEqual(rows.host_is_superhost.dropna().tolist(), [True, False])
        raw["bathrooms_text"] = ["", "No bathroom", "1.5 private baths"]
        self.assertEqual(sp.assemble(raw, layer).bathrooms.tolist(), [2, 0, 1.5])

    @unittest.skipUnless(os.getenv("SP_PROPERTIES_CACHE"), "private snapshot")
    def test_snapshot(self):
        rows = sp.load_properties(Path(os.environ["SP_PROPERTIES_CACHE"]))
        self.assertEqual(len(rows), 46621)
        self.assertEqual(rows.eligible.sum(), 44172)
        self.assertEqual(rows.unpriced_current.sum(), 896)
        self.assertEqual(rows.district_code.nunique(), 96)
        fields = [field for group in sp.GROUPS.values() for field in group]
        self.assertCountEqual(fields, rows.columns)

    def test_report(self):
        report = sp.summary(sp.assemble(*fixture()))
        self.assertEqual(report["previous"], 1)
        self.assertEqual(report["eligible"], 1)
        self.assertEqual(report["unpriced_current"], 1)
        self.assertEqual(report["missing"]["bathrooms"], 1)
        self.assertEqual(report["missing_eligible"]["bathrooms"], 0)
