"""Navegação, resultados publicados e verificação local opcional do estimador."""

import os
import unittest

from tests.sp_dashboard_fixtures import DashboardCase


class PerformanceTests(DashboardCase):
    def performance(self):
        self.render().radio[0].set_value("Desempenho do modelo")
        return self.render()

    def test_calibration_and_limits_of_published_evidence(self):
        app = self.performance()
        content = " ".join(m.value for m in [*app.markdown, *app.caption])
        for label in ("R$ 211,13", "SP_BUNDLE", "35 distritos", "Morumbi", "7.465", "1.110"):
            self.assertIn(label, content)

    def test_spatial_benchmark(self):
        app = self.performance()
        self.assertIn("Sprint 3", app.subheader[0].value)
        # modeling.md, Spatial
        scores = app.dataframe[0].value.set_index("Modelo")
        self.assertEqual(len(scores), 10)
        self.assertEqual(scores.loc["Boost B", "MAE"], "R$ 163,51")
        self.assertEqual(scores.loc["Boost C", "RMSE"], "R$ 1.057,27")
        self.assertEqual(scores.loc["OLS C", "MAE"], "R$ 1.864,29")

    def test_forward_selection_and_coverage(self):
        app = self.performance()
        # forward.md, December 2, 2026 holdout
        self.assertEqual(
            app.dataframe[1].value.values.tolist(),
            [
                ["B original", "R$ 137,08", "87,85%", "R$ 577,72", "R$ 414,14"],
                ["B selecionado", "R$ 137,89", "88,24%", "R$ 581,71", "R$ 416,56"],
            ],
        )
        content = " ".join(m.value for m in app.markdown)
        for label in ("8.575", "90%", "B selecionado", "estimador", "25.278"):
            self.assertIn(label, content)

    def test_permutation_importance_belongs_to_spatial_b(self):
        plots = self.observe_charts()
        app = self.performance()
        self.assertIn("Boost B · Sprint 3", app.subheader[-1].value)
        # modeling.md, Held-out importance
        chart = plots.call_args.args[0]
        changes = chart.data.set_index("Variável")["Aumento do MAE"]
        self.assertEqual(changes["Capacidade"], 22.75)
        self.assertEqual(changes["Distrito"], 1.69)
        self.assertEqual(changes["Coordenada leste"], 0.0)


@unittest.skipUnless(
    os.getenv("SP_SMOKE") == "1", "requer dados e pacote de junho confiável"
)
class LocalSmokeTests(DashboardCase):
    def setUp(self):
        self.cache = os.environ["SP_CACHE"]
        super().setUp()

    def test_recover_and_compare_june_example(self):
        bundle = os.environ["SP_BUNDLE"]
        os.environ["SP_BUNDLE"] = ""
        app = self.render()
        self.assertIn("SP_CACHE", app.warning[0].value)
        app.radio[0].set_value("Estimador de diária")
        self.assertIn("SP_BUNDLE", self.render().warning[0].value)
        os.environ.update(SP_CACHE=self.cache, SP_BUNDLE=bundle)
        self.render()
        self.assertIn("B selecionado", " ".join(c.value for c in app.caption))
        # A contagem publicada usa o perfil amplo, sem tipo e dormitórios.
        app.checkbox(key="estimator_strict").uncheck()
        self.render()
        # Compare the district proxy against direct inference, not the previous fixed point.
        from analysis.sp_predict import Predictor
        from sp_dashboard import data
        from sp_dashboard.estimator_inputs import district_point
        from tests.test_sp_estimator import EXAMPLE
        lat, lon = district_point(data.load_listings(), "Bela Vista")
        quote = Predictor(bundle).predict(dict(EXAMPLE, latitude=lat, longitude=lon))
        metrics = {m.label: m.value for m in app.metric}
        from sp_dashboard.ui import brl
        self.assertEqual(metrics["Diária anunciada estimada"], brl(quote["point_brl"]))
        self.assertEqual(metrics["Limite inferior · 90% nominal"], brl(quote["lower_brl"]))
        self.assertEqual(metrics["Limite superior · 90% nominal"], brl(quote["upper_brl"]))
        self.assertEqual(metrics["Comparáveis"], "1.071")
        self.assertEqual(metrics["Mediana"], "R$ 336,00")
        self.assertAlmostEqual(
            app.dataframe[0].value["Valor (R$)"].sum(), quote["point_brl"]
        )
