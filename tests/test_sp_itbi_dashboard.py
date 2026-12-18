"""AppTest through both public entry points and optional private snapshot."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.sp_dashboard_fixtures import ROOT, DashboardCase

DIAGNOSTICS = os.getenv("ITBI_PUBLIC_TEST_DIAGNOSTICS")
HAS_DIAGNOSTICS = bool(DIAGNOSTICS) and all(
    (Path(DIAGNOSTICS) / f"model_{name}.csv").is_file()
    for name in ("scores", "districts")
)


class ITBIDashboardTests(DashboardCase):
    def setUp(self):
        super().setUp()
        if HAS_DIAGNOSTICS:
            import pandas as pd

            self.enterContext(patch(
                "sp_dashboard.itbi_data.diagnostics",
                side_effect=lambda name: pd.read_csv(Path(DIAGNOSTICS) / f"model_{name}.csv"),
            ))

    def test_switch_without_private_data(self):
        with patch.dict(os.environ, ITBI_DASHBOARD_CACHE=os.environ["SP_CACHE"]):
            app = self.render()
            app.radio[0].set_value("Desempenho do modelo")
            self.assertIn("Sprint 3", self.render().subheader[0].value)
            app.selectbox(key="dashboard_market").select("ITBI")
            self.assertIn("ITBI_DASHBOARD_CACHE", self.render().warning[0].value)
            self.assertFalse(app.dataframe)
            app.selectbox(key="dashboard_market").select("Airbnb")
            self.assertIn("SP_CACHE", self.render().warning[0].value)
            self.assertIn("Diárias anunciadas", app.markdown[0].value)

    def test_app_keeps_service_default(self):
        from streamlit.testing.v1 import AppTest

        self.app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
        app = self.render()
        self.assertEqual(app.metric[0].label, "Aggressive")
        app.selectbox(key="dashboard_market").select("ITBI")
        self.assertIn("ITBI", self.render().title[0].value)
        self.assertFalse(app.get("download_button"))
        app.selectbox(key="dashboard_market").select("Airbnb")
        self.assertIn("SP_CACHE", self.render().warning[0].value)
        app.selectbox(key="dashboard_market").select("Serviços")
        self.assertEqual(self.render().metric[0].label, "Aggressive")

    def use_sales(self):
        import pandas as pd

        rows = pd.DataFrame({
            "district_code": ["01"] * 29 + ["02"] * 34,
            "district": ["Centro"] * 29 + ["Sul"] * 34,
            "sql": range(63),
            "payment_month": ["2024-01"] * 62 + ["2025-02"],
            "use_code": [10] * 61 + [20, 10],
            "area_m2": [100] * 60 + [200, 100, 100],
            "declared_brl": [100000] * 29 + [300000] * 31 + [900000] * 3,
        })
        rows["brl_per_built_m2"] = rows.declared_brl / rows.area_m2
        self.enterContext(patch("sp_dashboard.itbi_data.sales", return_value=rows))
        self.enterContext(
            patch("sp_dashboard.itbi_data.districts", side_effect=FileNotFoundError)
        )
        return rows

    def test_city_benchmark_keeps_use_area_and_payment_window(self):
        self.use_sales()
        app = self.sales()
        app.multiselect(key="itbi_district").set_value(["Centro"])
        app.selectbox(key="itbi_use").select("Casa")
        app.slider(key="itbi_area").set_value((80, 120))
        app.select_slider(key="itbi_month").set_value(("2024-01", "2024-01"))
        self.render()
        self.assertEqual([m.value for m in app.metric], ["29", "29", "—", "—"])
        self.assertEqual(app.dataframe[0].value.iloc[0, -1], "—")
        captions = " ".join(m.value for m in app.caption)
        for label in ("60 declarações", "R$ 300.000,00", "R$ 3.000,00", "98,03%"):
            self.assertIn(label, captions)
        self.assertNotIn("R$ 100.000,00", captions)

    def sales(self):
        self.render().selectbox(key="dashboard_market").select("ITBI")
        return self.render()

    @unittest.skipUnless(os.getenv("ITBI_DASHBOARD_CACHE"), "private enriched ITBI")
    def test_published_districts_and_filters(self):
        plots = self.observe_charts()
        app = self.sales()
        self.assertEqual(app.metric[0].value, "213.901")
        self.assertEqual(len(plots.call_args.args[0].data.values), 96)
        app.multiselect(key="itbi_district").set_value(["ITAIM BIBI"])
        app.selectbox(key="itbi_map_metric").select("R$ por m² construído (IPTU)")
        self.assertEqual(
            [m.value for m in self.render().metric],
            ["8.545", "8.153", "R$ 900.000,00", "R$ 8.247,09"],
        )
        app.multiselect(key="itbi_district").set_value(["MARSILAC"])
        self.assertEqual([m.value for m in self.render().metric], ["1", "1", "—", "—"])
        self.assertEqual(app.dataframe[0].value.iloc[0, -1], "—")
        app.slider(key="itbi_area").set_value((10, 11))
        self.assertIn("Nenhuma", self.render().info[0].value)

    @unittest.skipUnless(HAS_DIAGNOSTICS, "requires local ITBI_PUBLIC_TEST_DIAGNOSTICS")
    def test_published_model_comparisons_without_private_data(self):
        with patch.dict(os.environ, ITBI_DASHBOARD_CACHE=os.environ["SP_CACHE"]):
            app = self.sales()
            app.radio[0].set_value("Desempenho do modelo")
            forward, spatial = self.render().dataframe
            geo = forward.value.set_index("Modelo").loc["Boost geográfico"]
            self.assertEqual(geo["MAE"], "R$ 212.394,92")
            self.assertEqual(geo["Erro > 30%"], "25,68%")
            self.assertEqual(
                spatial.value.set_index("Modelo").loc["Boost imóvel", "MAE"],
                "R$ 284.299,94",
            )
            self.assertFalse(app.warning)

    @unittest.skipUnless(HAS_DIAGNOSTICS, "requires local ITBI_PUBLIC_TEST_DIAGNOSTICS")
    def test_district_reliability_never_enables_inference(self):
        with patch.dict(os.environ, ITBI_DASHBOARD_CACHE=os.environ["SP_CACHE"]):
            app = self.sales()
            app.radio[0].set_value("Estimador de venda")
            self.render().selectbox(key="itbi_estimator_district").select("CAMBUCI")
            self.assertIn("desativada", self.render().warning[0].value)
            self.assertFalse(app.metric)
            table = app.dataframe[0].value
            self.assertEqual(table["SQLs no teste"].tolist(), [351, 1569])
            self.assertEqual(table["MAE"].tolist(), ["R$ 76.364,21", "R$ 93.352,63"])
            app.selectbox(key="itbi_estimator_district").select("PARELHEIROS")
            self.assertEqual(
                self.render().dataframe[0].value["MAE"].tolist(), ["—", "R$ 185.181,12"]
            )
            app.selectbox(key="itbi_estimator_district").select("MARSILAC")
            self.assertIn("Sem teste temporal", self.render().info[0].value)
            self.assertFalse(app.metric)

    @unittest.skipUnless(os.getenv("ITBI_DASHBOARD_CACHE"), "private enriched ITBI")
    @unittest.skipUnless(HAS_DIAGNOSTICS, "requires local ITBI_PUBLIC_TEST_DIAGNOSTICS")
    def test_historical_comparisons_validate_built_area(self):
        app = self.sales()
        app.radio[0].set_value("Estimador de venda")
        self.render().selectbox(key="itbi_estimator_district").select("CAMBUCI")
        self.assertEqual(
            {m.label: m.value for m in self.render().metric}["Mediana declarada"],
            "R$ 348.574,02",
        )
        app.number_input(key="itbi_area_min").set_value(100)
        app.number_input(key="itbi_area_max").set_value(90)
        self.assertIn("mínima", self.render().error[0].value)
        self.assertFalse(app.metric)
        app.number_input(key="itbi_area_max").set_value(110)
        app.selectbox(key="itbi_estimator_district").select("MARSILAC")
        self.assertFalse(self.render().metric)

    def test_base_install_explains_missing_dashboard_dependencies(self):
        from streamlit.testing.v1 import AppTest

        self.app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
        app = self.render()
        app.selectbox(key="dashboard_market").select("ITBI")
        with patch("importlib.util.find_spec", return_value=None):
            self.assertIn("requirements-dashboard.txt", self.render().warning[0].value)
            self.assertFalse(app.metric)

    @unittest.skipUnless(os.getenv("ITBI_DASHBOARD_CACHE"), "private enriched ITBI")
    def test_matched_property_type_and_payment_period(self):
        # docs/itbi-sp/spatial.md, Geography and selection
        app = self.sales()
        app.selectbox(key="itbi_use").select("Casa")
        self.assertEqual(self.render().metric[0].value, "46.065")
        app.selectbox(key="itbi_use").select("Apartamento")
        self.assertEqual(self.render().metric[0].value, "167.836")
        app.selectbox(key="itbi_use").select("Todos")
        app.select_slider(key="itbi_month").set_value(("2024-01", "2024-12"))
        self.assertEqual(self.render().metric[0].value, "72.983")

    @unittest.skipUnless(HAS_DIAGNOSTICS, "requires local ITBI_PUBLIC_TEST_DIAGNOSTICS")
    def test_history_matches_profile_without_enabling_estimate(self):
        rows = self.use_sales()
        rows["district"] = rows.district.replace({"Centro": "CAMBUCI", "Sul": "MORUMBI"})
        app = self.sales()
        app.radio[0].set_value("Estimador de venda")
        self.render().selectbox(key="itbi_estimator_district").select("MORUMBI")
        app.selectbox(key="history_use").select("Casa")
        app.select_slider(key="history_month").set_value(("2024-01", "2024-01"))
        app.number_input(key="itbi_area_max").set_value(120)
        self.render()
        self.assertIn("desativada", app.warning[0].value)
        self.assertEqual([m.value for m in app.metric], ["31", "R$ 300.000,00", "R$ 300.000,00", "R$ 300.000,00"])
        app.selectbox(key="itbi_estimator_district").select("CAMBUCI")
        self.render()
        self.assertFalse(app.metric)
        self.assertIn("29 declarações", app.info[-1].value)

    @unittest.skipUnless(HAS_DIAGNOSTICS, "requires local ITBI_PUBLIC_TEST_DIAGNOSTICS")
    def test_itbi_leaders_follow_mae_within_protocol(self):
        with patch.dict(os.environ, ITBI_DASHBOARD_CACHE=os.environ["SP_CACHE"]):
            app = self.sales()
            app.radio[0].set_value("Desempenho do modelo")
            forward, spatial = self.render().dataframe
            self.assertEqual(forward.value.Modelo.iloc[0], "Boost geográfico")
            self.assertEqual(spatial.value.Modelo.iloc[0], "Boost imóvel")
            content = " ".join(m.value for m in [*app.markdown, *app.caption])
            for label in ("146.350", "R$ 54.826", "R$ 16.996", "41,54%", "25,68%"):
                self.assertIn(label, content)

    @unittest.skipUnless(HAS_DIAGNOSTICS, "requires local ITBI_PUBLIC_TEST_DIAGNOSTICS")
    def test_profile_crosses_sections_and_reset_is_local(self):
        self.use_listings()
        rows = self.use_sales()
        rows["district"] = rows.district.replace({"Centro": "CAMBUCI", "Sul": "MORUMBI"})
        self.render().selectbox(key="market_guests").select("4")
        app = self.sales()
        app.multiselect(key="itbi_district").set_value(["MORUMBI"])
        app.selectbox(key="itbi_use").select("Casa")
        app.slider(key="itbi_area").set_value((80, 120))
        app.select_slider(key="itbi_month").set_value(("2024-01", "2024-01"))
        self.render().radio[0].set_value("Estimador de venda")
        self.assertEqual(self.render().selectbox(key="itbi_estimator_district").value, "MORUMBI")
        self.assertEqual(app.metric[0].value, "31")
        app.number_input(key="itbi_area_max").set_value(150)
        self.render().radio[0].set_value("Visão geral do mercado")
        self.assertEqual(tuple(self.render().slider(key="itbi_area").value), (80, 150))
        app.button(key="reset_itbi").click()
        self.assertEqual(self.render().metric[0].value, "63")
        app.selectbox(key="dashboard_market").select("Airbnb")
        self.assertEqual(self.render().selectbox(key="market_guests").value, "4")

    def test_city_map_suppresses_small_prices_and_separates_units(self):
        from tests.sp_dashboard_fixtures import districts

        self.use_sales()
        plots = self.observe_charts()
        with patch("sp_dashboard.itbi_data.districts", return_value=districts()):
            app = self.sales()
            app.multiselect(key="itbi_district").set_value(["Centro"])
            for metric, domain in [
                ("Valor declarado (R$)", [300000, 300000]),
                ("R$ por m² construído (IPTU)", [3000, 3000]),
                ("Declarações pagas", [29, 34]),
            ]:
                app.selectbox(key="itbi_map_metric").select(metric)
                self.render()
                plot = plots.call_args.args[0]
                centro, sul = plot.data.values
                self.assertTrue(centro["Selecionado"])
                self.assertIsNone(centro["Valor declarado (R$)"])
                self.assertIsNone(centro["R$ por m² construído (IPTU)"])
                self.assertEqual(sul["Declarações pagas"], 34)
                color = plot.to_dict()["encoding"]["color"]["condition"]
                self.assertEqual(color["scale"]["domain"], domain)
                self.assertEqual(app.dataframe[0].value.Distrito.tolist(), ["Centro"])

    def test_tooltips_use_brazilian_currency_counts_and_no_hidden_value(self):
        import pandas as pd

        from tests.sp_dashboard_fixtures import districts

        rows = self.use_sales()
        rows["declared_brl"] = rows.declared_brl.astype(float)
        rows.loc[29:, "declared_brl"] = 345678.25
        rows.loc[29:, "brl_per_built_m2"] = 3456.78

        repeated = pd.concat([rows.iloc[:29], *([rows.iloc[29:]] * 30)])
        plots = self.observe_charts()
        with patch("sp_dashboard.itbi_data.districts", return_value=districts()), patch(
            "sp_dashboard.itbi_data.sales", return_value=repeated
        ):
            self.sales()
        plot = plots.call_args.args[0]
        tips = plot.to_dict()["encoding"]["tooltip"]

        def shown(feature):
            return [feature[t["field"]] for t in tips]

        centro, sul = plot.data.values
        self.assertIn("—", shown(centro))
        self.assertIn("R$ 345.678,25", shown(sul))
        self.assertIn("R$ 3.456,78", shown(sul))
        self.assertIn("1.020", shown(sul))

    @unittest.skipUnless(HAS_DIAGNOSTICS, "requires local ITBI_PUBLIC_TEST_DIAGNOSTICS")
    def test_history_district_carries_back_to_a_compatible_selection(self):
        rows = self.use_sales()
        rows["district"] = rows.district.replace({"Centro": "CAMBUCI", "Sul": "MORUMBI"})
        app = self.sales()
        app.radio[0].set_value("Estimador de venda")
        self.render().selectbox(key="itbi_estimator_district").select("CAMBUCI")
        self.render().radio[0].set_value("Visão geral do mercado")
        self.assertEqual(self.render().multiselect(key="itbi_district").value, ["CAMBUCI"])
        self.assertEqual(app.metric[2].value, "—")

    def test_month_labels_read_in_calendar_order(self):
        self.use_sales()
        app = self.sales()
        self.assertEqual(app.select_slider(key="itbi_month").options, ["jan/2024", "fev/2025"])

    def test_empty_district_keeps_only_publishable_city_context(self):
        from tests.sp_dashboard_fixtures import districts

        self.use_sales()
        plots = self.observe_charts()
        with patch("sp_dashboard.itbi_data.districts", return_value=districts()):
            app = self.sales()
            plots.reset_mock()
            app.multiselect(key="itbi_district").set_value(["Centro"])
            app.selectbox(key="itbi_use").select("Apartamento")
            self.render()
        self.assertFalse(app.metric)
        self.assertEqual(plots.call_count, 1)
        centro, sul = plots.call_args.args[0].data.values
        self.assertTrue(centro["Selecionado"])
        self.assertEqual(sul["Declarações pagas"], 1)
        self.assertIsNone(sul["Valor declarado (R$)"])
