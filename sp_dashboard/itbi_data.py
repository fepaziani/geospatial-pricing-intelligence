"""Leitura privada da versão ITBI de dezembro de 2026."""

import os
from pathlib import Path

import pandas as pd
import streamlit as st

from analysis import sp_base, sp_itbi_geo, sp_spatial

MANIFEST = "9bf357b73b02631a7b9cc33c9d6da43d7a7e85bc86f28c28e68383554db2287e"


def _cache() -> Path:
    cache = Path(os.environ["ITBI_DASHBOARD_CACHE"]).expanduser().resolve(strict=True)
    if cache.stat().st_mode & 0o077:
        raise ValueError("Use a private directory")
    return cache


@st.cache_data(max_entries=1, show_spinner="Verificando declarações…")
def _sales(cache: Path, signature: tuple[int, ...]) -> pd.DataFrame:
    if sp_base.sha256(cache / "itbi_geo.manifest.json") != MANIFEST:
        raise ValueError("Unexpected enriched manifest")
    rows = sp_itbi_geo.load(
        cache,
        columns=[
            "district_code",
            "district",
            "payment_month",
            "area_m2",
            "use_code",
            "declared_brl",
            "brl_per_built_m2",
            "sql",
        ],
    )
    return rows.dropna(subset=["district_code"])


def sales() -> pd.DataFrame:
    cache = _cache()
    files = ("itbi_geo.manifest.json", "itbi_geo.parquet")
    return _sales(cache, tuple((cache / name).stat().st_ctime_ns for name in files))


@st.cache_data(max_entries=1, show_spinner="Verificando limites distritais…")
def _districts(cache: Path, signature: int) -> pd.Series:
    return sp_spatial.districts(cache)


def districts() -> pd.Series:
    cache = _cache()
    return _districts(cache, (cache / "distritos.geojson").stat().st_ctime_ns)


def diagnostics(name: str) -> pd.DataFrame:
    pins = {
        "scores": "f51effea45cb3eb77c5de73600f2fa7c234b8852590721eb0e349d3547c6d21f",
        "districts": "7052181a72dd676b8f283d66bd4260179d509fc1aaf888511aae3a5161f5dc35",
    }
    path = _cache() / "diagnostics" / f"model_{name}.csv"
    if sp_base.sha256(path) != pins[name]:
        raise ValueError("Unexpected validation results")
    return pd.read_csv(path)
