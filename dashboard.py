"""Execute com streamlit run dashboard.py."""

from importlib import import_module

import streamlit as st

from sp_dashboard import ui

SECTIONS = {
    "Visão geral do mercado": "market",
    "Estimador de diária": "estimator",
    "Análise espacial": "spatial",
    "Desempenho do modelo": "performance",
}


def main():
    st.set_page_config(page_title="Mercados | São Paulo", layout="wide")
    render(market_selector())


def market_selector(*extra: str) -> str:
    return st.sidebar.selectbox(
        "Mercado", [*extra, "Airbnb", "ITBI"], key="dashboard_market"
    )


def render(market: str) -> None:
    ui.style()
    if market == "ITBI":
        from sp_dashboard import itbi

        itbi.render()
        return
    section = ui.navigation(
        "Airbnb", SECTIONS, "Inside Airbnb · 02/12/2026  \nGeoSampa · 16/11/2026"
    )
    ui.masthead("AIRBNB   /   02 DE DEZEMBRO DE 2026", section)
    st.write(
        "Diárias anunciadas em reais. Os valores não representam reservas ou transações realizadas."
    )
    module = SECTIONS[section]
    if module == "estimator":
        st.caption(
            "Modelo previsto para esta seção · Boost B selecionado em junho de 2026"
        )
    import_module(f"sp_dashboard.{module}").render()


if __name__ == "__main__":
    main()
