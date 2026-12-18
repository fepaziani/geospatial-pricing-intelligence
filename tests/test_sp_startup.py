"""Public launch command, stopping at the process boundary."""

import io
import os
import runpy
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, HOME=str(self.home), clear=True))
        self.errors = self.enterContext(redirect_stderr(io.StringIO()))
        self.process = self.enterContext(patch("os.execv"))

    def launch(self):
        runpy.run_module("sp_dashboard", run_name="__main__")
        self.process.assert_called_once()
        return self.process.call_args.args[1]

    def test_local_defaults(self):
        args = self.launch()
        self.assertEqual(args[:3], [sys.executable, "-m", "streamlit"])
        self.assertEqual(args[3], "run")
        self.assertEqual(
            Path(args[4]), Path(__file__).resolve().parents[1] / "dashboard.py"
        )
        self.assertIn("--server.address=127.0.0.1", args)
        self.assertIn("--browser.gatherUsageStats=false", args)
        base = self.home / ".local/share/service-pricing-portfolio"
        self.assertEqual(os.environ["SP_CACHE"], str(base / "sp-2026-12-02"))
        self.assertEqual(os.environ["ITBI_DASHBOARD_CACHE"], str(base / "itbi-7b0ec8c2"))
        self.assertNotIn("SP_BUNDLE", os.environ)

    def test_available_default_bundle_configures_path(self):
        bundle = self.home / ".local/share/service-pricing-portfolio/models/sp-aca03/frozen/bundle.joblib"
        bundle.parent.mkdir(parents=True)
        bundle.write_bytes(b"presence only; verification occurs before inference")
        self.launch()
        self.assertEqual(os.environ["SP_BUNDLE"], str(bundle))

    def test_missing_inputs_preserve_overrides_and_give_recovery_hints(self):
        os.environ.update(SP_CACHE=str(self.home), SP_BUNDLE=str(self.home / "missing"))
        self.launch()
        self.assertEqual(os.environ["SP_CACHE"], str(self.home))
        self.assertEqual(os.environ["SP_BUNDLE"], str(self.home / "missing"))
        errors = self.errors.getvalue()
        for label in (
            "SP_CACHE",
            "listings.csv.gz",
            "ITBI_DASHBOARD_CACHE",
            "itbi_geo.parquet",
            "distritos.geojson",
            "SP_BUNDLE",
        ):
            self.assertIn(label, errors)
        self.assertNotIn(str(self.home), errors)

    def test_unsafe_paths_do_not_fall_back_to_real_data(self):
        os.environ.update(
            SP_CACHE=".", ITBI_DASHBOARD_CACHE="", SP_BUNDLE="bundle.joblib"
        )
        self.launch()
        self.assertEqual(os.environ["SP_BUNDLE"], "")
        self.assertNotIn("ITBI_DASHBOARD_CACHE", os.environ)
        self.assertNotEqual(os.environ.get("SP_CACHE"), ".")
        self.assertIn("absoluto", self.errors.getvalue())

    def test_private_directories_and_single_thread_defaults(self):
        public = self.home / "shared"
        public.mkdir(mode=0o755)
        public.chmod(0o755)
        os.environ.update(SP_CACHE=str(public), ITBI_DASHBOARD_CACHE=str(public))
        self.launch()
        self.assertIn("700", self.errors.getvalue())
        self.assertEqual(os.environ["SP_CACHE"], "")
        self.assertNotIn("ITBI_DASHBOARD_CACHE", os.environ)
        for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
            self.assertEqual(os.environ[variable], "1")
