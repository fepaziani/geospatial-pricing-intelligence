"""Declarações residenciais de ITBI de São Paulo."""

import pandas as pd
import streamlit as st

from analysis import sp_itbi_geo
from sp_dashboard import data, itbi_data, ui

AREA = "Área construída cadastral do IPTU (m²)"
RATE = "R$ por m² construído (IPTU)"
VALUE = "Valor declarado (R$)"
VOLUME = "Declarações pagas"


def render() -> None:
    section = ui.navigation(
        "ITBI",
        ["Visão geral do mercado", "Estimador de venda", "Desempenho do modelo"],
        "Prefeitura de São Paulo · Fazenda · ITBI-IV · 26/11/2026",
    )
    ui.masthead("VENDAS RESIDENCIAIS   /   JAN 2024 – OUT 2026", f"ITBI · {section}")
    st.write(
        "Valores nominais declarados em vendas residenciais integrais selecionadas. "
        "Pagamentos de jan/2024 a out/2026. O mês do pagamento pode diferir da data da venda."
    )
    st.caption(
        "213.901 de 218.192 declarações (98,03%) com distrito aproximado pela quadra fiscal. "
        "Só elas entram no painel (mediana R$ 469.000). As 4.291 excluídas têm mediana "
        "de R$ 300.000. A precisão por imóvel é desconhecida. Há vendas repetidas. "
        "A área construída do IPTU inclui a parcela de áreas comuns. "
        "A área privativa é desconhecida e a área do terreno não entra no cálculo."
    )
    if section == "Estimador de venda":
        _estimator()
        return
    if section == "Desempenho do modelo":
        _performance()
        return
    rows = _sales()
    if rows is not None:
        _market(rows)


def _sales() -> pd.DataFrame | None:
    try:
        return itbi_data.sales()
    except data.INPUT_ERRORS:
        st.warning(
            "Base ITBI ausente ou inválida. Confira ITBI_DASHBOARD_CACHE e os arquivos em sp_dashboard/README.md."
        )
        return None


def _sync_profile(prefix):
    state = st.session_state
    other = "history" if prefix == "itbi" else "itbi"
    for field in ("use", "month"):
        if f"{prefix}_{field}" in state:
            state[f"{other}_{field}"] = state[f"{prefix}_{field}"]
    if prefix == "itbi":
        state.itbi_area_min, state.itbi_area_max = state.itbi_area
    elif state.itbi_area_min <= state.itbi_area_max:
        state.itbi_area = (state.itbi_area_min, state.itbi_area_max)


def _history_district():
    if len(st.session_state.get("itbi_district", [])) <= 1:
        st.session_state.itbi_district = [st.session_state.itbi_estimator_district]


def _sync_district():
    state = st.session_state
    if len(state.itbi_district) == 1:
        state.itbi_estimator_district = state.itbi_district[0]


def _month_label(period):
    year, month = period.split("-")
    labels = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
    return f"{labels[int(month) - 1]}/{year}"


def _profile(rows, area, use_col, month_col, prefix):
    uses = {"Casa": 10, "Apartamento": 20}
    use = use_col.selectbox(
        "Uso residencial (IPTU)", ["Todos", *uses], key=f"{prefix}_use",
        on_change=_sync_profile, args=(prefix,),
    )
    months = sorted(rows.payment_month.unique())
    period = month_col.select_slider(
        "Mês de pagamento", months, value=(months[0], months[-1]), key=f"{prefix}_month",
        format_func=_month_label,
        on_change=_sync_profile, args=(prefix,),
    )
    mask = rows.payment_month.between(*period) & rows.area_m2.between(*area)
    if use in uses:
        mask &= rows.use_code.eq(uses[use])
    return mask


def _benchmark(city: pd.DataFrame) -> None:
    reference = (
        f"Município com distrito identificado, mesmos filtros de uso, área e pagamento "
        f"(inclui o recorte) · {ui.count(len(city))} declarações · "
        f"{ui.count(city.sql.nunique())} imóveis distintos."
    )
    if len(city) >= 30:
        reference += (
            f" Medianas de {ui.brl(city.declared_brl.median())} por declaração "
            f"e {ui.brl(city.brl_per_built_m2.median())} por m² construído."
        )
    else:
        reference += " Amostra pequena, medianas ocultas."
    st.caption(reference)


def _market(rows: pd.DataFrame) -> None:
    from sp_dashboard import market

    names = rows.groupby("district_code").district.first()
    if not set(st.session_state.get("itbi_district", [])).issubset(names):
        st.session_state.pop("itbi_district", None)
    district_col, use_col = st.columns([2, 1])
    selected = district_col.multiselect(
        "Distrito", sorted(names), key="itbi_district", placeholder="Todos os distritos",
        on_change=_sync_district,
    )
    left, right = st.columns(2)
    area = right.slider(
        AREA, 10, 1500, (10, 1500), key="itbi_area",
        on_change=_sync_profile, args=("itbi",),
    )
    mask = _profile(rows, area, use_col, left, "itbi")
    city = rows.loc[mask]
    if selected:
        _benchmark(city)
        mask &= rows.district.isin(selected)
    sample = rows.loc[mask]
    if sample.empty:
        st.info("Nenhuma declaração neste recorte. Amplie os filtros.")
        if selected:
            _geography(city, names, selected)
        return
    enough = len(sample) >= 30
    if not enough:
        st.info("Amostra pequena. Medianas ocultas abaixo de 30 declarações.")
    market.metrics(
        [
            (VOLUME, ui.count(len(sample))),
            ("Imóveis distintos (SQL)", ui.count(sample.sql.nunique())),
            (
                "Mediana declarada",
                ui.brl(sample.declared_brl.median()) if enough else "—",
            ),
            (
                "Mediana por m² (IPTU)",
                ui.brl(sample.brl_per_built_m2.median()) if enough else "—",
            ),
        ]
    )
    st.caption(
        "Por estabilidade e privacidade, ocultamos medianas abaixo de 30 declarações por grupo. "
        "Repetições e imóveis do mesmo prédio limitam a precisão mesmo acima desse corte. "
        "Calculamos o valor por m² de cada venda antes de obter a mediana."
    )
    _geography(city, names, selected)


def _geography(city, names, selected):
    table = sp_itbi_geo.summarize(city, names.index)
    table.loc[table.volume < 30, ["value", "rate"]] = float("nan")
    table["Distrito"] = names
    table["Amostra"] = table.volume.map(
        lambda n: "Sem dados" if not n else "Pequena" if n < 30 else "30 ou mais"
    )
    table = table.rename(
        columns={"volume": VOLUME, "value": VALUE, "rate": RATE, "properties": "SQLs"}
    )
    table[[VALUE, RATE]] = table[[VALUE, RATE]].round(2)
    with st.container(border=True):
        _map(table, selected)
    if selected:
        table = table.loc[table.Distrito.isin(selected)]
    display = table.loc[
        table[VOLUME] > 0, ["Distrito", VOLUME, "SQLs", "Amostra", VALUE, RATE]
    ].sort_values([VOLUME, "Distrito"], ascending=[False, True])
    if display.empty:
        return
    st.caption("Distritos do recorte em ordem decrescente de declarações pagas.")
    for col in (VALUE, RATE):
        display[col] = display[col].map(lambda v: ui.brl(v) if pd.notna(v) else "—")
    ui.count_table(display, VOLUME, "SQLs")


def _map(table: pd.DataFrame, selected) -> None:
    from sp_dashboard import maps

    controls, canvas = st.columns([2, 3], gap="medium")
    controls.subheader("Mercado por distrito")
    metric = controls.selectbox(
        "Indicador municipal",
        [VALUE, RATE, VOLUME],
        key="itbi_map_metric",
    )
    try:
        shapes = itbi_data.districts()
    except data.INPUT_ERRORS:
        st.warning(
            "Mapa indisponível. Confira distritos.geojson em ITBI_DASHBOARD_CACHE."
        )
        return
    plot = maps.district_map(
        shapes,
        table,
        value=metric,
        selected=selected,
        currencies=(VALUE, RATE),
        title=metric,
        tooltips=["Distrito:N", f"{VOLUME}:Q", "SQLs:Q", "Amostra:N", f"{VALUE}:Q", f"{RATE}:Q"],
    )
    with canvas:
        ui.chart(plot.properties(height=430), key="itbi_map", alt=f"{metric} por distrito.")
    controls.caption(ui.MAP_NOTE)
    controls.caption(
        "Cinza indica mediana oculta ou indisponível. Limites adaptados · GeoSampa / SMUL / Geoinfo · CC BY-SA 4.0."
    )


def _percent(value: float) -> str:
    return f"{value:.2f}%".replace(".", ",")


VALIDATION = (
    "Frente ao Boost imóvel, o Boost geográfico reduziu o MAE em R$ 54.826 "
    "no teste temporal, mas aumentou em R$ 16.996 nos distritos fora do treino. "
    "Seu erro absoluto superou 30% do valor declarado em 25,68% e 41,54% "
    "dos casos, respectivamente."
)


def _performance() -> None:
    from sp_dashboard.performance import error_table

    try:
        results = itbi_data.diagnostics("scores")
    except data.INPUT_ERRORS:
        st.warning("Gere os diagnósticos locais de ITBI (veja docs/itbi-sp/model.md). Métricas indisponíveis.")
        return
    st.write(
        "O Boost geográfico teve o menor MAE no teste temporal. Em distritos novos, "
        "o Boost com atributos do imóvel teve menor MAE. A validação é retrospectiva. "
        "Não há estimativa individual nem intervalo calibrado."
    )
    st.caption(VALIDATION)
    st.caption(
        "Em cada teste, ordenamos os cinco modelos do menor ao maior MAE nas mesmas declarações. "
        "MAE mede o erro absoluto médio e RMSE dá mais peso aos erros grandes. "
        "O erro percentual absoluto usa o valor declarado como denominador. "
        "O corte de 30% é ilustrativo."
    )
    models = {
        "median": "Mediana",
        "ridge_property": "Ridge imóvel",
        "boost_property": "Boost imóvel",
        "ridge_geo": "Ridge geográfico",
        "boost_geo": "Boost geográfico",
    }
    for split, title in [
        ("forward", "Temporal · 41.739 instrumentos de março a agosto de 2026"),
        ("spatial", "Espacial · 213.901 declarações em distritos fora do treino"),
    ]:
        st.subheader(title)
        test = results.loc[results.split == split].sort_values("mae_brl")
        if split == "forward":
            st.caption(
                "Treino em 146.350 declarações com pagamento e instrumento até dez/2025. "
                "O teste usa a data do instrumento. Atrasos no pagamento podem afetar a amostra."
            )
        else:
            st.caption(
                "Três faixas de distritos inteiros (oeste, centro e leste). Uma previsão "
                "fora do treino por declaração, com peso igual inclusive para revendas. "
                "Pode haver vendas posteriores no treino. O Boost geográfico teve menor "
                "RMSE que o Boost imóvel, mesmo com MAE maior."
            )
        error_table(
            pd.DataFrame(
                {
                    "Modelo": test.model.map(models),
                    "MAE": test.mae_brl,
                    "RMSE": test.rmse_brl,
                    "R²": test.r2.map(lambda n: f"{n:.3f}".replace(".", ",")),
                    "Erro percentual absoluto mediano": test.medape_pct.map(_percent),
                    "Erro > 30%": test.over30_pct.map(_percent),
                }
            )
        )
    st.caption(
        "O modelo geográfico acrescenta posição aproximada da quadra e densidades "
        "distritais aos atributos do imóvel. Os testes têm vendas em comum. "
        "Grupos ligados ao teste por SQL ou matrícula saíram do treino. Dados "
        "cadastrais e geográficos podem ser posteriores à venda. "
        "GeoSampa · IBGE 2022 via censobr. Fonte · docs/itbi-sp/model.md e model_scores.csv."
    )


def _estimator() -> None:
    st.subheader("Estimador de venda")
    st.warning(
        "Estimativa individual desativada em todos os distritos. A seleção depende do preço, "
        "há dados posteriores à venda e o ganho geográfico não se manteve no MAE espacial. "
        "Não há intervalo calibrado nem modelo de venda em uso."
    )
    st.caption(VALIDATION)
    try:
        results = itbi_data.diagnostics("districts")
    except data.INPUT_ERRORS:
        st.warning(
            "Gere os diagnósticos locais de ITBI (veja docs/itbi-sp/model.md). Diagnóstico indisponível."
        )
        return
    if st.session_state.get("itbi_estimator_district") not in set(results.district):
        st.session_state.pop("itbi_estimator_district", None)
    district = st.selectbox(
        "Distrito", sorted(results.district.unique()), key="itbi_estimator_district",
        on_change=_history_district,
    )
    local = results.loc[results.district == district].sort_values(
        "split", key=lambda col: col.ne("forward")
    )
    st.subheader("Confiabilidade local · Boost geográfico")
    st.caption(
        "Teste temporal com instrumentos de mar–ago/2026 e espacial com o distrito fora do treino. "
        "Erros ocultos abaixo de 30 imóveis distintos (SQLs) no teste. O corte reduz a "
        "exposição de grupos pequenos. Mesmo com 1.202 imóveis em Raposo Tavares, "
        "o erro percentual absoluto mediano espacial chegou a 148,10%."
    )
    if not local.split.eq("forward").any():
        st.info("Sem teste temporal neste distrito.")
    if local.test_sql.lt(30).any():
        st.info("Amostra insuficiente para divulgar todos os erros.")
    ui.count_table(
        pd.DataFrame(
            {
                "Teste": local.split.map(
                    lambda s: "Temporal" if s == "forward" else "Espacial"
                ),
                "SQLs locais no treino": local.train_sql,
                "Declarações no teste": local.n_test,
                "SQLs no teste": local.test_sql,
                "MAE": local.mae_brl.map(lambda v: ui.brl(v) if pd.notna(v) else "—"),
                "Erro percentual absoluto mediano": local.medape_pct.map(
                    lambda v: _percent(v) if pd.notna(v) else "—"
                ),
                "Erro > 30%": local.over30_pct.map(
                    lambda v: _percent(v) if pd.notna(v) else "—"
                ),
            }
        ),
        "SQLs locais no treino", "Declarações no teste", "SQLs no teste",
    )
    _history(district)


def _history(district: str) -> None:
    st.subheader("Distribuição histórica das declarações")
    st.caption(
        "Os quartis delimitam os 50% centrais dos valores declarados em vendas passadas. "
        "Não são um intervalo de previsão. Os filtros abaixo não alteram os testes. "
        "Ocultamos a distribuição abaixo de 30 declarações por estabilidade e privacidade."
    )
    left, right = st.columns(2)
    low = left.number_input(
        f"{AREA} · mínima", 10, 1500, 10, key="itbi_area_min",
        on_change=_sync_profile, args=("history",),
    )
    high = right.number_input(
        f"{AREA} · máxima", 10, 1500, 1500, key="itbi_area_max",
        on_change=_sync_profile, args=("history",),
    )
    if not 10 <= low <= high <= 1500:
        st.error("Use de 10 a 1.500 m², com a área mínima menor ou igual à máxima.")
        return
    rows = _sales()
    if rows is None:
        return
    use_col, month_col = st.columns(2)
    mask = _profile(rows, (low, high), use_col, month_col, "history")
    _benchmark(rows.loc[mask])
    local = rows.loc[mask & rows.district.eq(district)]
    prices = local.declared_brl
    st.caption(f"{ui.count(local.sql.nunique())} imóveis distintos no recorte local.")
    if len(prices) < 30:
        st.info(f"{ui.count(len(prices))} declarações. Distribuição oculta.")
        return
    ui.comparable_metrics(prices, count_label=VOLUME, median_label="Mediana declarada")
