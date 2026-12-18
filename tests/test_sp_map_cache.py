"""Exercise the public chart with successive filters and geometries."""

import unittest
from importlib.util import find_spec
from unittest.mock import patch


@unittest.skipUnless(
    all(find_spec(pkg) for pkg in ("altair", "shapely")), "requires dashboard"
)
class MapTests(unittest.TestCase):
    def test_reuse_only_unchanged_geometry(self):
        import pandas as pd
        import shapely

        from sp_dashboard.maps import district_map

        shapes = pd.Series({"01": shapely.box(0, 0, 200, 200)})

        def chart(count):
            return district_map(
                shapes,
                pd.DataFrame({"Total": [count]}, index=["01"]),
                value="Total",
                title="Total",
                tooltips=["Total:Q"],
            )

        with patch.object(
            shapely, "coverage_simplify", wraps=shapely.coverage_simplify
        ) as simplify:
            first = chart(50)
            second = chart(30)
            self.assertEqual(second.data.values[0]["Total"], 30)
            self.assertEqual(first.data.values[0]["Total"], 50)
            self.assertEqual(simplify.call_count, 1)
            shapes["01"] = shapely.box(0, 0, 500, 500)
            self.assertNotEqual(
                chart(30).data.values[0]["geometry"], second.data.values[0]["geometry"]
            )
