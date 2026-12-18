import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

if importlib.util.find_spec("shapely"):
    from analysis import sp_base
    from analysis import sp_itbi_geo as geo


@unittest.skipUnless(importlib.util.find_spec("shapely"), "analysis dependency")
class GeographyTests(unittest.TestCase):
    def test_reject_incomplete_wfs_page(self):
        cache = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (cache / "quadra-0.geojson").touch()
        with self.assertRaisesRegex(ValueError, "quadra"):
            geo.blocks(cache)

    @unittest.skipUnless(os.getenv("ITBI_GEO_CACHE"), "requires GeoSampa pages")
    def test_fiscal_parts(self):
        parts = geo.blocks(Path(os.environ["ITBI_GEO_CACHE"]))
        self.assertEqual(len(parts), 55462)
        self.assertEqual(
            parts.loc[parts.block.eq("001008"), "original"].tolist(), [8893739]
        )
        self.assertFalse(parts.block.eq("080080").any())

    @unittest.skipUnless(os.getenv("ITBI_GEO_CACHE"), "requires full local snapshot")
    def test_eligible_join(self):
        sales = geo.enrich(Path(os.environ["ITBI_GEO_CACHE"]))
        self.assertEqual(len(sales), 218192)
        self.assertFalse(sales.duplicated(["payment_month", "source_row"]).any())
        self.assertEqual(sales.geo_status.eq("missing").sum(), 21)
        self.assertEqual(sales.geo_status.eq("status").sum(), 699)
        first = sales.set_index(["payment_month", "source_row"]).loc[("2024-01", 1)]
        self.assertEqual(first.district_code, "9")
        self.assertEqual(first.district, "BOM RETIRO")
        self.assertAlmostEqual(first.x_m, 333766.76, places=2)
        self.assertEqual(sales.tract.notna().sum(), 79019)
        self.assertEqual(sales.geo_status.eq("unresolved").sum(), 3571)
        self.assertEqual(sales.district_code.dtype.name, "string")
        self.assertGreater(first.station_m, 0)
        self.assertGreater(first.district_population_km2, 0)

    @unittest.skipUnless(os.getenv("ITBI_GEO_CACHE"), "requires full local snapshot")
    def test_individual_rates_and_empty_district(self):
        import pandas as pd

        cache = Path(os.environ["ITBI_GEO_CACHE"])
        sales = pd.read_parquet(
            cache / "itbi.parquet",
            columns=[
                "declared_brl",
                "brl_per_built_m2",
                "sql",
            ],
            filters=[
                ("payment_month", "=", "2024-01"),
                ("source_row", "in", [1, 2, 3]),
            ],
        )
        # January rows 1–3 at blocks 001008/001011 in Bom Retiro.
        sales["district_code"] = "9"
        result = geo.summarize(sales, ["9", "88"])
        self.assertEqual(result.loc["9", "volume"], 3)
        self.assertEqual(result.loc["9", "value"], 260000)
        self.assertAlmostEqual(result.loc["9", "rate"], 4523.80952381)
        self.assertEqual(result.loc["88", "volume"], 0)
        self.assertTrue(pd.isna(result.loc["88", "rate"]))

    @unittest.skipUnless(os.getenv("ITBI_GEO_CACHE"), "requires full local snapshot")
    def test_private_publication(self):
        cache = Path(os.environ["ITBI_GEO_CACHE"])
        out = Path(self.enterContext(tempfile.TemporaryDirectory()))
        geo.publish(cache, out)
        rows = geo.load(out, columns=["district_code", "geo_status", "sql"])
        self.assertEqual(len(rows), 218192)
        self.assertEqual(
            sp_base.sha256(out / "itbi_geo.parquet"),
            sp_base.sha256(cache / "itbi_geo.parquet"),
        )
        self.assertEqual(
            rows.district_code.notna().sum(), rows.geo_status.eq("matched").sum()
        )
        self.assertRegex(rows.sql.iloc[0], "^001008")
        with (out / "itbi_geo.parquet").open("ab") as stream:
            stream.write(b"x")
        with self.assertRaisesRegex(ValueError, "digest"):
            geo.load(out)

    @unittest.skipUnless(os.getenv("ITBI_GEO_CACHE"), "requires private enrichment")
    def test_district_outputs(self):
        import xml.etree.ElementTree as ET

        import pandas as pd

        from analysis import sp_itbi_maps

        out = Path(self.enterContext(tempfile.TemporaryDirectory()))
        sp_itbi_maps.run(Path(os.environ["ITBI_GEO_CACHE"]), out)
        data = pd.read_csv(out / "districts.csv").set_index("district")
        self.assertEqual(data.volume.sum(), 213901)
        self.assertEqual(data.loc["MARSILAC", "volume"], 1)
        self.assertTrue(pd.isna(data.loc["MARSILAC", "rate"]))
        self.assertEqual(data.loc["ALTO DE PINHEIROS", "value"], 1600000)
        self.assertAlmostEqual(
            data.loc["JARDIM PAULISTA", "rate"], 8614.754108, places=5
        )
        for name in ("volume", "value", "rate"):
            chart = ET.parse(out / f"{name}.svg")
            self.assertEqual(len(chart.findall(".//{*}path")), 96)
            q = data[f"{name}_q"].dropna()
            self.assertEqual(len(q), 96 if name == "volume" else 95)
            self.assertTrue(q.between(data.loc[q.index, f"{name}_p"], 1).all())
