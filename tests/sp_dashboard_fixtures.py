"""Testes do painel com o mesmo ponto de entrada usado pelo Streamlit."""

import os
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(
    all(find_spec(pkg) for pkg in ("streamlit", "altair", "shapely")),
    "requer requirements-dashboard.txt",
)
class DashboardCase(unittest.TestCase):
    def setUp(self):
        from streamlit.testing.v1 import AppTest

        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, SP_CACHE=directory))
        self.app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=30)

    def render(self):
        self.app.run()
        self.assertFalse(self.app.exception)
        return self.app

    def use_listings(self, rows=None):
        source = listings() if rows is None else rows
        self.enterContext(patch("sp_dashboard.data.load_listings", return_value=source))

    def use_districts(self):
        self.enterContext(
            patch("sp_dashboard.data.load_districts", return_value=districts())
        )

    def observe_charts(self):
        import streamlit as st

        return self.enterContext(
            patch.object(st, "altair_chart", wraps=st.altair_chart)
        )


def listings():
    rows = pd.DataFrame(
        [
            ("01", "Centro", "Entire home/apt", 100, True),
            ("01", "Centro", "Entire home/apt", 301, True),
            ("01", "Centro", "Private room", 50, True),
            ("02", "Sul", "Entire home/apt", 1200, True),
            ("02", "Sul", "Entire home/apt", None, True),
            ("02", "Sul", "Private room", None, False),
        ],
        columns=["district_code", "district", "room_type", "target_brl", "is_current"],
    )
    rows["accommodates"] = [2, 4, 1, 6, 5, 2]
    rows["bedrooms"] = [1, 2, 1, 3, None, 1]
    rows["eligible"] = rows.target_brl.notna()
    return rows


def districts():
    from shapely import box

    return pd.Series({"01": box(0, 100, 100, 200), "02": box(0, 0, 100, 100)})
