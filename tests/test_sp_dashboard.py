"""Comportamento do painel e da visão geral do mercado."""

from tests.sp_dashboard_fixtures import DashboardCase, listings


class DashboardTests(DashboardCase):
    def test_navigation_without_files(self):
        app = self.render()
        self.assertEqual(
            app.radio[0].options,
            [
                "Visão geral do mercado",
                "Estimador de diária",
                "Análise espacial",
                "Desempenho do modelo",
            ],
        )
        self.assertIn("SP_CACHE", app.warning[0].value)
        self.assertFalse(app.metric)

    def test_current_supply_and_linked_filters(self):

        self.use_listings()
        app = self.render()
        self.assertEqual([m.value for m in app.metric], ["5", "4", "R$ 200,50", "2"])
        app.multiselect(key="market_district").set_value(["Centro"])
        app.multiselect(key="market_room").set_value(["Imóvel inteiro"])
        self.render()
        self.assertEqual([m.value for m in app.metric], ["2", "2", "R$ 200,50", "1"])
        app.multiselect(key="market_district").set_value(["Sul"])
        self.render()
        self.assertEqual([m.value for m in app.metric], ["2", "1", "R$ 1.200,00", "1"])

    def test_empty_intersection(self):

        self.use_listings()
        app = self.render()
        app.multiselect(key="market_district").set_value(["Sul"])
        app.multiselect(key="market_room").set_value(["Quarto privativo"])
        self.render()
        self.assertFalse(app.metric)
        self.assertIn("Nenhum anúncio", app.info[0].value)

    def test_unpriced_supply(self):

        rows = listings()
        self.use_listings(rows.loc[~rows.eligible])
        app = self.render()
        self.assertEqual([m.value for m in app.metric], ["1", "0", "—", "1"])
        self.assertIn("sem diária", app.info[0].value)

    def test_comparison_and_distribution_without_geometry(self):

        self.use_listings()
        charts = self.observe_charts()
        app = self.render()
        self.assertIn("distritos.geojson", app.warning[0].value)
        self.assertEqual(
            app.dataframe[0].value.values.tolist(),
            [["Centro", 3, 3, "R$ 100,00", "Pequena"], ["Sul", 2, 1, "R$ 1.200,00", "Pequena"]],
        )
        self.assertEqual(charts.call_count, 2)
        self.assertIn("R$ 87,50", " ".join(m.value for m in app.markdown))
        charts.reset_mock()
        app.multiselect(key="market_room").set_value(["Imóvel inteiro"])
        self.render()
        self.assertEqual(
            app.dataframe[0].value.values.tolist(),
            [["Centro", 2, 2, "R$ 200,50", "Pequena"], ["Sul", 2, 1, "R$ 1.200,00", "Pequena"]],
        )
        histogram = next(
            call.args[0]
            for call in charts.call_args_list
            if call.kwargs["key"] == "market_hist"
        )
        self.assertEqual(histogram.data["Anúncios"].sum(), 3)

    def test_map_uses_filtered_prices_and_counts(self):

        self.use_listings()
        self.use_districts()
        charts = self.observe_charts()
        app = self.render()
        charts.reset_mock()
        app.multiselect(key="market_room").set_value(["Imóvel inteiro"])
        self.render()
        maps = [
            call.args[0]
            for call in charts.call_args_list
            if call.kwargs["key"] == "market_map"
        ]
        self.assertEqual(len(maps), 1)
        spec = maps[0].to_dict()
        self.assertEqual(spec["projection"], {"type": "identity", "reflectY": True})
        self.assertIn("tooltip", spec["encoding"])
        features = maps[0].data.values
        self.assertEqual(
            [
                (f["Distrito"], f["Mediana"], f["Preços"], f["Anúncios"])
                for f in features
            ],
            [("Centro", 200.5, 2, 2), ("Sul", 1200, 1, 2)],
        )

    def test_map_preserves_context_for_excluded_districts(self):

        self.use_listings()
        self.use_districts()
        charts = self.observe_charts()
        app = self.render()
        charts.reset_mock()
        app.multiselect(key="market_district").set_value(["Centro"])
        self.render()
        plot = next(
            call.args[0]
            for call in charts.call_args_list
            if call.kwargs["key"] == "market_map"
        )
        excluded = plot.data.values[1]
        self.assertEqual(excluded["Distrito"], "Sul")
        self.assertEqual(excluded["Mediana"], 1200)
        self.assertEqual(excluded["Preços"], 1)
        self.assertTrue(plot.data.values[0]["Selecionado"])
        self.assertFalse(excluded["Selecionado"])
        encoding = plot.to_dict()["encoding"]
        self.assertIn("Selecionado", str(encoding["stroke"]))
        self.assertEqual(encoding["color"]["condition"]["scale"]["domain"], [100, 1200])

    def test_capacity_and_bedrooms(self):

        self.use_listings()
        app = self.render()
        app.selectbox(key="market_guests").select("4")
        self.render()
        self.assertEqual([m.value for m in app.metric], ["3", "2", "R$ 750,50", "2"])
        app.selectbox(key="market_bedrooms").select("2")
        self.render()
        self.assertEqual([m.value for m in app.metric], ["1", "1", "R$ 301,00", "1"])

    def test_price_range_by_room_type(self):

        self.use_listings()
        app = self.render()
        self.assertEqual(
            app.dataframe[-1].value.values.tolist(),
            [
                ["Imóvel inteiro", 3, "R$ 200,50", "R$ 301,00", "R$ 750,50", "Pequena"],
                ["Quarto privativo", 1, "R$ 50,00", "R$ 50,00", "R$ 50,00", "Pequena"],
            ],
        )
        app.multiselect(key="market_district").set_value(["Centro"])
        self.render()
        self.assertEqual(
            app.dataframe[-1].value.values.tolist()[0],
            ["Imóvel inteiro", 2, "R$ 150,25", "R$ 200,50", "R$ 250,75", "Pequena"],
        )
        self.assertIn("R$ 100,50", " ".join(m.value for m in app.markdown))

    def test_ranking_uses_selected_measure_across_all_priced_districts(self):
        import pandas as pd

        rows = pd.concat([listings().iloc[[0]]] * 31, ignore_index=True)
        rows.loc[0, ["district_code", "district", "target_brl"]] = ["02", "Sul", 950]
        self.use_listings(rows)
        plots = self.observe_charts()
        app = self.render()
        app.selectbox(key="market_rank").select("Maior diária mediana")
        plots.reset_mock()
        self.render()
        top = next(c.args[0] for c in plots.call_args_list if c.kwargs["key"] == "market_top")
        self.assertEqual(top.data.Distrito.tolist(), ["Sul", "Centro"])
        self.assertEqual(top.data.Amostra.tolist(), ["Pequena", "30 ou mais"])
        self.assertEqual(top.to_dict()["encoding"]["y"]["sort"], ["Sul", "Centro"])
        app.selectbox(key="market_rank").select("Mais preços")
        plots.reset_mock()
        self.render()
        top = next(c.args[0] for c in plots.call_args_list if c.kwargs["key"] == "market_top")
        self.assertEqual(top.data.Distrito.tolist(), ["Centro", "Sul"])
        self.assertEqual(top.to_dict()["encoding"]["x"]["field"], "Preços")

    def test_filtered_city_reference_and_sample_flags(self):
        self.use_listings()
        app = self.render()
        app.multiselect(key="market_district").set_value(["Centro"])
        app.multiselect(key="market_room").set_value(["Imóvel inteiro"])
        app.selectbox(key="market_guests").select("4")
        self.render()
        content = " ".join(m.value for m in [*app.markdown, *app.caption])
        for label in ("R$ 750,50", "2 preços", "inclui o recorte", "intervalo de previsão"):
            self.assertIn(label, content)
        self.assertEqual(app.dataframe[0].value.Amostra.tolist(), ["Pequena"])
        self.assertEqual(app.dataframe[-1].value.Amostra.tolist(), ["Pequena"])

    def test_lowest_median_includes_district_outside_ten_largest_samples(self):
        import pandas as pd

        rows = pd.concat([listings().iloc[[0]]] * 21, ignore_index=True)
        rows["district_code"] = rows["district"] = list("AABBCCDDEEFFGGHHIIJJZ")
        rows.loc[20, "target_brl"] = 50
        self.use_listings(rows)
        plots = self.observe_charts()
        app = self.render()
        app.selectbox(key="market_rank").select("Menor diária mediana")
        plots.reset_mock()
        self.render()
        top = next(c.args[0] for c in plots.call_args_list if c.kwargs["key"] == "market_top")
        self.assertEqual(top.data.Distrito.tolist(), list("ZABCDEFGHI"))
        self.assertEqual(app.dataframe[0].value.Distrito.tolist(), list("ZABCDEFGHIJ"))

    def test_section_memory_and_market_reset(self):
        self.use_listings()
        self.use_districts()
        app = self.render()
        app.multiselect(key="market_district").set_value(["Centro"])
        app.selectbox(key="market_guests").select("4")
        self.render().radio[0].set_value("Análise espacial")
        self.assertEqual(self.render().multiselect(key="spatial_compare").value, ["Centro"])
        app.radio[0].set_value("Visão geral do mercado")
        self.assertEqual(self.render().metric[2].value, "R$ 301,00")
        app.button(key="reset_airbnb").click()
        self.assertEqual(self.render().metric[0].value, "5")
        self.assertFalse(app.multiselect(key="market_district").value)

    def test_table_counts_use_grouping_and_sort_as_numbers(self):
        from unittest.mock import patch

        import pandas as pd
        import streamlit as st

        self.use_listings(pd.concat([listings().iloc[[0]]] * 1200, ignore_index=True))
        with patch.object(st, "dataframe", wraps=st.dataframe) as tables:
            table = self.render().dataframe[0]
        self.assertEqual(table.value["Preços"].iloc[0], 1200)
        self.assertIn(">1.200<", tables.call_args_list[0].args[0].to_html())

    def test_empty_selection_keeps_city_map_without_local_prices(self):
        self.use_listings()
        self.use_districts()
        charts = self.observe_charts()
        app = self.render()
        charts.reset_mock()
        app.multiselect(key="market_district").set_value(["Sul"])
        app.multiselect(key="market_room").set_value(["Quarto privativo"])
        self.render()
        self.assertFalse(app.metric)
        self.assertEqual([c.kwargs["key"] for c in charts.call_args_list], ["market_map"])
        centro, sul = charts.call_args.args[0].data.values
        self.assertEqual(centro["Mediana"], 50)
        self.assertTrue(sul["Selecionado"])
        self.assertIsNone(sul["Mediana"])
