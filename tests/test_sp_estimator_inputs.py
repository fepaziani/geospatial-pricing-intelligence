"""Regression cases independent of Streamlit and private snapshots."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from sp_dashboard.estimator_inputs import (
    district_point,
    property_label,
    verified_bundle,
)


class EstimatorInputTests(unittest.TestCase):
    def test_verified_bytes_and_rejected_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bundle.joblib"
            payload = b"synthetic test: not a serialized object"
            path.write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            with patch("sp_dashboard.estimator_inputs.BUNDLE_SHA256", digest):
                self.assertEqual(verified_bundle(path).read(), payload)
                path.write_bytes(b"modified")
                with self.assertRaises(ValueError):
                    verified_bundle(path)

    def test_district_proxy_is_current_observed_pair(self):
        rows = pd.DataFrame({
            "neighbourhood_cleansed": ["A", "A", "A", "A", "B", "A"],
            "is_current": [True, True, True, False, True, True],
            "latitude": [-23.51, -23.52, -23.53, -23.99, -23.7, "bad"],
            "longitude": [-46.61, -46.62, -46.63, -46.9, -46.8, -46.6],
        })
        self.assertEqual(district_point(rows, "A"), (-23.52, -46.62))
        self.assertEqual(district_point(rows.sample(frac=1, random_state=1), "A"), (-23.52, -46.62))
        self.assertEqual(district_point(rows, "B"), (-23.7, -46.8))
        with self.assertRaises(ValueError):
            district_point(rows, "C")

    def test_labels_keep_exact_category_in_model(self):
        self.assertEqual(property_label("Entire rental unit"), "Imóvel inteiro · apartamento")
        self.assertEqual(property_label("Private room in home"), "Quarto privativo · casa")
        self.assertIn("Unusual type", property_label("Unusual type"))
