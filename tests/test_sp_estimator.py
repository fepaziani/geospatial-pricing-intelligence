"""Estimador pela navegação real do painel."""

import hashlib
import os
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from analysis import sp_model, sp_validation
from analysis.sp_predict import Predictor
from tests.sp_dashboard_fixtures import DashboardCase, listings
from tests.test_sp_model import history


class EstimatorTests(DashboardCase):
    def open_estimator(self):
        self.render().radio[0].set_value("Estimador de diária")
        return self.render()

    def test_same_profile_in_district_and_city(self):
        rows = pd.concat([listings().iloc[[0]]] * 6, ignore_index=True)
        rows["neighbourhood_cleansed"] = "Bela Vista"
        rows["property_type"] = "Entire rental unit"
        rows["latitude"] = -23.56
        rows["longitude"] = -46.65
        rows["target_brl"] = [100, 300, 900, 900, 900, 900]
        rows.loc[1, "neighbourhood_cleansed"] = "Sé"
        rows.loc[2, "bedrooms"] = 2
        rows.loc[3, "property_type"] = "Loft"
        rows.loc[4, "eligible"] = False
        rows.loc[5, "is_current"] = False
        self.use_listings(rows)
        os.environ["SP_BUNDLE"] = __file__
        model = self.enterContext(patch("sp_dashboard.estimator._model"))
        model.return_value.predict.return_value = {
            "level": 0.9, "lower_brl": 0, "point_brl": 150, "upper_brl": 350,
            "district": "Bela Vista", "source": "sparse", "support": 1,
            "oof_mae_brl": 100, "base_brl": 150,
        }
        app = self.open_estimator()
        self.assertEqual([m.value for m in app.metric[5:]], ["1", "R$ 100,00"])
        captions = " ".join(m.value for m in app.caption)
        for label in ("2 preços", "R$ 200,00", "88,24%", "intervalo de previsão"):
            self.assertIn(label, captions)
        app.checkbox(key="estimator_strict").uncheck()
        self.render()
        self.assertEqual(app.metric[5].value, "3")

    def test_modified_default_never_deserializes(self):
        path = Path(os.environ["SP_CACHE"]) / "bundle.joblib"
        path.write_bytes(b"not the pinned bundle")
        os.environ.pop("SP_BUNDLE", None)
        with (
            patch("sp_dashboard.estimator.default_bundle", return_value=path),
            patch("sp_dashboard.estimator.Predictor") as load,
        ):
            app = self.open_estimator()
        load.assert_not_called()
        self.assertIn("checksum", app.warning[0].value)
        self.assertFalse(app.metric)

    def test_missing_bundle(self):
        os.environ["SP_BUNDLE"] = ""
        app = self.open_estimator()
        self.assertIn("SP_BUNDLE", app.warning[0].value)
        self.assertFalse(app.metric)
        self.assertFalse(app.get("file_uploader"))


EXAMPLE = {
    "latitude": -23.56,
    "longitude": -46.65,
    "district": "Bela Vista",
    "property_type": "Entire rental unit",
    "room_type": "Entire home/apt",
    "accommodates": 2,
    "bedrooms": 1,
    "bathrooms": 1.5,
    "beds": 1,
    "minimum_nights": 2,
    "amenity_wifi": True,
}


@unittest.skipUnless(find_spec("sklearn"), "requer requirements-model.txt")
class QuoteTests(DashboardCase):
    @classmethod
    def setUpClass(cls):
        root = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        # Mesmo exemplo de três preços por número de camas de test_sp_validation.
        rows = pd.concat([history().iloc[[0]]] * 300, ignore_index=True)
        rows["id"] = rows.index.astype(str)
        rows["x_m"] = rows.index
        rows["beds"] = rows.index % 3 + 1
        rows["target_brl"] = 100 * rows.beds + rows.index % 7
        rows["neighbourhood_cleansed"] = "Bela Vista"
        rows.loc[0, "neighbourhood_cleansed"] = "Sé"
        rows = pd.concat([rows, history().iloc[[-1]]], ignore_index=True)
        sp_model.tune(rows, root / "locked")
        sp_validation.freeze(rows, root / "locked", root / "frozen")
        cls.path = root / "frozen" / "bundle.joblib"

    def setUp(self):
        super().setUp()
        os.environ["SP_BUNDLE"] = str(self.path)
        self.render().radio[0].set_value("Estimador de diária")
        self.rows = listings().assign(
            neighbourhood_cleansed=[
                "Bela Vista",
                "Bela Vista",
                "Sé",
                "Novo",
                "Novo",
                "Sé",
            ],
            property_type="Entire rental unit",
            latitude=-23.56,
            longitude=-46.65,
        )
        self.use_listings(self.rows)

    def test_point_and_interval(self):
        expected = Predictor(self.path).predict(EXAMPLE)
        app = self.render()
        self.assertEqual(
            [m.value for m in app.metric[:3]],
            [
                f"R$ {expected[key]:.2f}".replace(".", ",")
                for key in ("point_brl", "lower_brl", "upper_brl")
            ],
        )
        self.assertIn("90%", app.metric[1].label)

    def test_automatic_default_loads_only_verified_bytes(self):
        os.environ.pop("SP_BUNDLE", None)
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        with (
            patch("sp_dashboard.estimator.default_bundle", return_value=self.path),
            patch("sp_dashboard.estimator_inputs.BUNDLE_SHA256", digest),
        ):
            app = self.render()
        self.assertTrue(app.metric)
        self.assertIn("Diária anunciada estimada", app.metric[0].label)

    def test_incompatible_bundle(self):
        import joblib

        path = Path(os.environ["SP_CACHE"]) / "invalid.joblib"
        os.environ["SP_BUNDLE"] = str(path)
        partial = joblib.load(self.path)
        partial["radii"]["winner"] = float("nan")
        for payload in (None, b"invalid", {}, partial):
            with self.subTest(payload=type(payload)):
                if isinstance(payload, bytes):
                    path.write_bytes(payload)
                elif payload is not None:
                    joblib.dump(payload, path)
                app = self.render()
                self.assertIn("SP_BUNDLE", app.warning[0].value)
                self.assertFalse(app.metric)

    def test_invalid_fields_hide_quote(self):
        app = self.render()
        self.assertEqual(
            set(app.selectbox(key="estimator_district").options),
            {"Bela Vista", "Novo", "Sé"},
        )
        self.assertEqual(
            app.selectbox(key="estimator_property_type").options, ["Imóvel inteiro · apartamento"]
        )
        self.assertFalse(any(w.label in ("Latitude", "Longitude") for w in app.number_input))
        for key, bad in [

            ("accommodates", 0),
            ("beds", -1),
            ("maximum_nights", 1),
        ]:
            with self.subTest(key=key):
                widget = app.number_input(key="estimator_" + key)
                previous = widget.value
                widget.set_value(bad)
                self.render()
                self.assertTrue(app.error)
                self.assertFalse(app.metric)
                app.number_input(key="estimator_" + key).set_value(previous)

    def test_district_error_and_fallback(self):
        app = self.render()
        for district, support, source in [
            ("Bela Vista", "182", "do distrito"),
            ("Sé", "1", "amostra pequena"),
            ("Novo", "0", "sem exemplos"),
        ]:
            with self.subTest(district=district):
                app.selectbox(key="estimator_district").set_value(district)
                self.render()
                result = Predictor(self.path).predict(dict(EXAMPLE, district=district))
                self.assertEqual(app.metric[3].value, support)
                self.assertEqual(
                    app.metric[4].value,
                    f"R$ {result['oof_mae_brl']:.2f}".replace(".", ","),
                )
                description = " ".join(m.value for m in app.caption)
                self.assertIn(source, description)
                if district != "Bela Vista":
                    self.assertIn("erro agregado", description)

    def test_order_and_signed_reconstruction(self):
        app = self.render()
        for beds in (1, 3):
            app.number_input(key="estimator_beds").set_value(beds)
            self.render()
            quote = Predictor(self.path).predict(dict(EXAMPLE, beds=beds))
            path = app.dataframe[0].value
            deltas = {k[6:]: v for k, v in quote.items() if k.startswith("delta_")}
            self.assertEqual(path["Campo"].tolist(), ["Referência", *deltas])
            values = path["Valor (R$)"]
            self.assertEqual(values.tolist(), [quote["base_brl"], *deltas.values()])
            self.assertAlmostEqual(values.sum(), quote["point_brl"])
            if beds == 1:
                self.assertLess(deltas["beds"], -90)
            else:
                self.assertGreater(deltas["beds"], 90)
            self.assertIn("causa", " ".join(m.value for m in app.caption))

    def test_comparable_distribution(self):
        # Mesmo rótulo do Inside Airbnb, inclusive com distritos cartográficos distintos.
        rows = pd.concat([self.rows.iloc[[0]]] * 10, ignore_index=True)
        rows["target_brl"] = [100, 130, 200, 210, 700, 900, 900, 900, 900, None]
        rows.loc[1, "district"] = "Sul"
        rows.loc[5, "neighbourhood_cleansed"] = "Novo"
        rows.loc[6, "room_type"] = "Private room"
        rows.loc[7, "accommodates"] = 4
        rows.loc[8:, "eligible"] = False
        rows.loc[8, "is_current"] = False
        self.use_listings(rows)
        app = self.render()
        self.assertEqual(
            [m.value for m in app.metric[5:]],
            ["5", "R$ 130,00", "R$ 200,00", "R$ 210,00"],
        )
        app.number_input(key="estimator_accommodates").set_value(4)
        self.render()
        self.assertIn("Poucos", app.info[0].value)
        self.assertEqual(app.metric[5].value, "1")
        app.number_input(key="estimator_accommodates").set_value(3)
        self.render()
        self.assertIn("Nenhum", app.info[0].value)
        self.assertEqual(len(app.metric), 5)

    def test_missing_market_data(self):
        with patch("sp_dashboard.data.load_listings", side_effect=FileNotFoundError):
            app = self.render()
            self.assertIn("SP_CACHE", app.warning[0].value)
            self.assertFalse(app.metric)
        for field in ("neighbourhood_cleansed", "property_type"):
            with self.subTest(field=field):
                self.use_listings(self.rows.assign(**{field: " "}))
                app = self.render()
                self.assertIn("SP_CACHE", app.warning[0].value)
                self.assertFalse(app.metric)

    def test_custom_property_in_one_prediction(self):
        app = self.render()
        app.number_input(key="estimator_amenity_count").set_value(12)
        app.selectbox(key="estimator_amenity_ac").set_value("Não")
        app.selectbox(key="estimator_amenity_wifi").set_value("Não informado")
        app.number_input(key="estimator_maximum_nights").set_value(14)
        app.number_input(key="estimator_bathrooms").set_value(0.5)
        with patch.object(
            Predictor, "predict", autospec=True, side_effect=Predictor.predict
        ) as predict:
            self.render()
        predict.assert_called_once()
        supplied = predict.call_args.args[1]
        expected = dict(
            EXAMPLE,
            amenity_count=12,
            amenity_ac=False,
            amenity_wifi=None,
            maximum_nights=14,
            bathrooms=0.5,
        )
        self.assertEqual(
            {k: v for k, v in supplied.items() if v is not None},
            {k: v for k, v in expected.items() if v is not None},
        )
