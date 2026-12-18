from tests.sp_dashboard_fixtures import DashboardCase


class SpatialTests(DashboardCase):
    def spatial(self):
        self.render().radio[0].set_value("Análise espacial")
        return self.render()

    def test_missing_inputs(self):
        self.assertIn("SP_CACHE", self.spatial().warning[0].value)

    def test_unavailable_local_test_keeps_price_map(self):
        self.use_listings()
        self.use_districts()
        self.render().radio[0].set_value("Análise espacial")
        plots = self.observe_charts()
        app = self.render()
        table = app.dataframe[0].value.set_index("Distrito")
        self.assertEqual(table.loc["Centro", "Mediana"], "R$ 100,00")
        self.assertEqual(table.loc["Sul", "LISA"], "Indisponível")
        self.assertEqual(plots.call_args_list[0].args[0].data.values[1]["BRL"], 1200)

    def test_published_lisa(self):
        import os

        from sp_dashboard.data import DEFAULT_CACHE

        if not all(
            (DEFAULT_CACHE / name).exists()
            for name in (
                "listings.csv.gz",
                "enriched.csv.gz",
                "enriched.manifest.json",
                "distritos.geojson",
            )
        ):
            self.skipTest("requer a base local de dezembro de 2026")
        self.render().radio[0].set_value("Análise espacial")
        os.environ["SP_CACHE"] = str(DEFAULT_CACHE)
        plots = self.observe_charts()
        app = self.render()
        table = app.dataframe[0].value.set_index("Distrito")
        self.assertEqual(table.LISA.value_counts().to_dict(), {"Não significativo": 96})
        app.checkbox(key="spatial_raw").check()
        table = self.render().dataframe[0].value.set_index("Distrito")
        # docs/airbnb-sp/spatial.md, indicadores locais
        self.assertEqual(
            table.LISA.value_counts().to_dict(),
            {"Não significativo": 91, "HH": 4, "LH": 1},
        )
        self.assertEqual(table.loc["PARELHEIROS", "p bruto"], "0,0048")
        self.assertEqual(table.loc["PARELHEIROS", "q BH"], "0,4608")
        self.assertEqual(table.loc["JOSE BONIFACIO", "LISA"], "LH")
        self.assertEqual(app.metric[0].value, "0,359")
        self.assertEqual(app.metric[-1].value, "0")
        self.assertEqual(
            plots.call_args_list[1].args[0].to_dict()["encoding"]["color"]["field"],
            "LISA",
        )

    def test_compare_only_changes_table(self):
        self.use_listings()
        self.use_districts()
        app = self.spatial()
        app.multiselect(key="spatial_compare").set_value(["Sul"])
        plots = self.observe_charts()
        self.render()
        self.assertEqual(app.dataframe[0].value.Distrito.tolist(), ["Sul"])
        self.assertEqual(len(plots.call_args_list[1].args[0].data.values), 2)

    def test_adjusted_map_and_exploratory_switch(self):
        from unittest.mock import patch

        import pandas as pd
        from shapely import box

        from tests.sp_dashboard_fixtures import listings

        rows = pd.concat([listings().iloc[[0]]] * 12, ignore_index=True)
        rows["district_code"] = rows["district"] = list("ABCDEFGHIJKL")
        rows.loc[4:6, "target_brl"] = 900
        self.use_listings(rows)
        shapes = pd.Series([box(i * 10, 0, i * 10 + 10, 10) for i in range(12)], index=rows.district)
        self.enterContext(patch("sp_dashboard.data.load_districts", return_value=shapes))
        plots = self.observe_charts()
        app = self.spatial()
        self.assertEqual(app.dataframe[0].value.set_index("Distrito").loc["F", "LISA"], "Não significativo")
        self.assertEqual(plots.call_args.args[0].data.values[5]["Amostra"], "Pequena")
        app.checkbox(key="spatial_raw").check()
        self.render()
        self.assertEqual(plots.call_args.args[0].data.values[5]["LISA"], "HH")
        self.assertIn("exploratório", app.checkbox(key="spatial_raw").label)
