"""Leitura local das bases verificadas, sem aquisição ou reconstrução."""

import os
from pathlib import Path

import streamlit as st

from analysis import sp_properties, sp_spatial

DEFAULT_CACHE = Path.home() / ".local/share/service-pricing-portfolio/sp-2026-12-02"
INPUT_ERRORS = (OSError, ValueError, KeyError, TypeError)


def cache_dir() -> Path:
    location = os.environ.get("SP_CACHE", DEFAULT_CACHE)
    if not location:
        raise ValueError("Configure SP_CACHE")
    return Path(location).expanduser().resolve()


def _signature(cache, files):
    return tuple((cache / name).stat().st_mtime_ns for name in files)


@st.cache_data(max_entries=2, show_spinner="Verificando anúncios…")
def _listings(cache, signature):
    return sp_properties.load_properties(cache)


def load_listings():
    """Inventário completo de load_properties, inclusive coletas anteriores."""
    cache = cache_dir()
    files = ("listings.csv.gz", "enriched.csv.gz", "enriched.manifest.json")
    return _listings(cache, _signature(cache, files))


@st.cache_data(max_entries=2, show_spinner="Verificando limites distritais…")
def _districts(cache, signature):
    return sp_spatial.districts(cache)


def load_districts():
    """Polígonos originais em EPSG:31983, com índice district_code textual."""
    cache = cache_dir()
    return _districts(cache, _signature(cache, ("distritos.geojson",)))
