"""Visão geral da oferta atual e das diárias anunciadas."""

import math

import altair as alt
import pandas as pd
import streamlit as st

from sp_dashboard import data, ui
from sp_dashboard.maps import district_map
from sp_dashboard.ui import BLUE, TEAL, brl, chart, copy_filter, count

ROOMS = {
    "Entire home/apt": "Imóvel inteiro",
    "Private room": "Quarto privativo",
    "Shared room": "Quarto compartilhado",
    "Hotel room": "Quarto de hotel",
}


SMALL_SAMPLE = (
    "De 1 a 29 preços, marcamos a amostra como pequena porque a mediana "
    "pode mudar muito com poucos anúncios. Seguimos o corte da análise "
    "espacial publicada. Ter 30 ou mais não garante precisão."
)


def sample_label(n):
    if not n:
        return "Sem preço"
    return "Pequena" if n < 30 else "30 ou mais"


def metrics(items: list[tuple[str, str]]) -> None:
    for col, (label, value) in zip(st.columns(len(items)), items, strict=True):
        col.metric(label, value)


def render():
    try:
        rows = data.load_listings()
    except data.INPUT_ERRORS:
        st.warning(
            "Base local indisponível ou inválida. Confira SP_CACHE e os arquivos de 02/12/2026 em docs/airbnb-sp/README.md."
        )
        return

    current = rows.loc[rows.is_current]
    names = current.groupby("district_code").district.first()
    city, districts = _filter(current)
    current = city.loc[city.district.isin(districts)] if districts else city
    summary = (
        city.groupby("district_code")
        .agg(
            Distrito=("district", "first"),
            Anúncios=("district", "size"),
            Preços=("target_brl", "count"),
            Mediana=("target_brl", "median"),
        )
        .sort_values(["Preços", "Distrito"], ascending=[False, True])
    )
    summary["Diária"] = summary.Mediana.map(lambda x: brl(x) if pd.notna(x) else "—")
    summary["Amostra"] = summary.Preços.map(sample_label)
    if current.empty:
        st.info(
            "Nenhum anúncio neste recorte. Remova um filtro para ampliar a amostra."
        )
        if districts:
            _map(summary, names, districts)
        return

    prices = current.target_brl.dropna()
    metrics(
        [
            ("Anúncios atuais", count(len(current))),
            ("Com preço", count(len(prices))),
            ("Diária mediana", brl(prices.median()) if len(prices) else "—"),
            ("Distritos", count(current.district.nunique())),
        ]
    )
    if prices.empty:
        st.info("Todos os anúncios do recorte estão sem diária informada.")
        _map(summary, names, districts)
        return

    st.caption(f"Amostra do recorte · {sample_label(len(prices))}. {SMALL_SAMPLE}")
    local = summary.loc[summary.Distrito.isin(districts)] if districts else summary
    _insights(prices, local, city.target_brl.dropna(), districts)
    summary = _geography(summary, names, local, districts)
    with st.container(border=True):
        st.subheader("Distribuição das diárias")
        _distribution(prices)
    with st.expander("Consultar todos os distritos do recorte"):
        ui.count_table(
            summary[["Distrito", "Anúncios", "Preços", "Diária", "Amostra"]], "Anúncios", "Preços"
        )
    st.subheader("Faixa de preços por acomodação")
    groups = current.groupby(current.room_type.map(ROOMS)).target_brl
    ranges = groups.quantile([0.25, 0.5, 0.75]).unstack().dropna()
    ranges.columns = ["1º quartil", "Mediana", "3º quartil"]
    ranges = ranges.map(brl)
    ranges.insert(0, "Preços", groups.count())
    ranges["Amostra"] = ranges.Preços.map(sample_label)
    ui.count_table(
        ranges.sort_values("Preços", ascending=False).rename_axis("Tipo").reset_index(),
        "Preços",
    )
    st.caption(
        "A oferta inclui anúncios da coleta atual sem preço. Apenas diárias positivas entram nas estatísticas. Anúncios de coletas anteriores foram excluídos."
    )


def _distribution(prices):
    # O último intervalo preserva a cauda sem achatar o restante da distribuição.
    step = max(1, math.ceil(prices.quantile(0.95) / 10))
    bins = (
        (prices // step)
        .clip(upper=10)
        .astype(int)
        .value_counts()
        .reindex(range(11), fill_value=0)
    )
    frame = pd.DataFrame(
        {
            "A partir de": [count(i * step) for i in bins.index],
            "Anúncios": bins.values,
            "Total": bins.map(count).values,
            "Faixa": [
                f"{brl(i * step)} a menos de {brl((i + 1) * step)}" for i in range(10)
            ]
            + [f"{brl(10 * step)} ou mais"],
        }
    )
    chart(
        alt.Chart(frame)
        .mark_bar(color=BLUE)
        .encode(
            x=alt.X(
                "A partir de:N",
                sort=None,
                title="Início da faixa (R$)",
                axis=alt.Axis(labelAngle=-35),
            ),
            y=alt.Y("Anúncios:Q", axis=alt.Axis(tickMinStep=1, labelExpr=ui.INTEGER_LABEL)),
            tooltip=["Faixa:N", alt.Tooltip("Total:N", title="Anúncios")],
        )
        .properties(height=220),
        key="market_hist",
        alt="Número de anúncios por faixa de diária.",
    )
    st.caption(
        f"Faixas de {brl(step)}. A última inclui todos os preços a partir de {brl(10 * step)}."
    )


def _filter(current):
    left, right, capacity, bedrooms = st.columns([3, 3, 2, 2])
    districts = left.multiselect(
        "Distrito",
        sorted(current.district.unique()),
        placeholder="Todos os distritos",
        key="market_district",
        on_change=copy_filter, args=("market_district", "spatial_compare"),
    )
    rooms = right.multiselect(
        "Tipo de acomodação",
        list(ROOMS.values()),
        placeholder="Todos os tipos",
        key="market_room",
    )
    max_guests = int(current.accommodates.max()) if not current.empty else 0
    guests = capacity.selectbox(
        "Hóspedes (mín.)",
        ["Todos", *map(str, range(1, max_guests + 1))],
        key="market_guests",
    )
    rooms_count = bedrooms.selectbox(
        "Dormitórios",
        ["Todos", *[str(int(n)) for n in sorted(current.bedrooms.dropna().unique())]],
        key="market_bedrooms",
    )
    if guests != "Todos":
        current = current.loc[current.accommodates >= int(guests)]
    if rooms_count != "Todos":
        current = current.loc[current.bedrooms == int(rooms_count)]
    if rooms:
        current = current.loc[current.room_type.map(ROOMS).isin(rooms)]

    return current, districts


def _map(summary, names, districts):
    st.subheader("Mediana por distrito")
    try:
        shapes = data.load_districts()
    except data.INPUT_ERRORS:
        st.warning("Mapa indisponível. Confira distritos.geojson em SP_CACHE.")
    else:
        mapped = summary.reindex(names.index)
        mapped["Distrito"] = names
        mapped[["Anúncios", "Preços"]] = (
            mapped[["Anúncios", "Preços"]].fillna(0).astype(int)
        )
        mapped["Amostra"] = mapped.Amostra.fillna("Sem preço")
        mapped["Diária"] = mapped["Diária"].fillna("—")
        plot = district_map(
            shapes,
            mapped,
            selected=districts,
            value="Mediana",
            title="Diária mediana (R$)",
            tooltips=["Distrito:N", "Diária:N", "Preços:Q", "Amostra:N", "Anúncios:Q"],
        )
        chart(
            plot,
            key="market_map",
            alt="Mediana da diária por distrito de São Paulo.",
        )
        st.caption(ui.MAP_NOTE)
        st.caption(
            "Passe o cursor para ver a amostra. Cinza indica ausência de preços. "
            "No estudo publicado, 10.552 dos 45.068 anúncios atuais estavam a "
            "até 150 m de uma divisa. A posição aproximada pode mudar o distrito "
            "GeoSampa, que pode divergir do rótulo do Inside Airbnb usado no estimador."
        )


def _geography(summary, names, local, districts):
    with st.container(border=True):
        left, right = st.columns(2, gap="large")
        with left:
            _map(summary, names, districts)
        with right:
            rank = st.selectbox(
                "Ordenar distritos do recorte",
                ["Mais preços", "Maior diária mediana", "Menor diária mediana"],
                key="market_rank",
            )
            by_count = rank == "Mais preços"
            measure = "Preços" if by_count else "Mediana"
            ordered = local.sort_values(
                [measure, "Distrito"], ascending=[rank == "Menor diária mediana", True]
            )
            priced = ordered.dropna(subset=["Mediana"])
            top = priced.head(10).copy()
            top["Informados"] = top.Preços.map(count)
            top["Oferta"] = top.Anúncios.map(count)
            title = "Preços informados" if by_count else "Diária mediana (R$)"
            chart(
                alt.Chart(top.reset_index(drop=True))
                .mark_bar(color=TEAL)
                .encode(
                    x=alt.X(
                        f"{measure}:Q", title=title,
                        scale=alt.Scale(domain=[0, float(summary[measure].max())]),
                        axis=alt.Axis(labelExpr=ui.INTEGER_LABEL, tickCount=4, tickMinStep=1),
                    ),
                    y=alt.Y("Distrito:N", sort=top.Distrito.tolist(), title=None),
                    tooltip=[
                        "Distrito:N", "Diária:N", alt.Tooltip("Informados:N", title="Preços"),
                        "Amostra:N", alt.Tooltip("Oferta:N", title="Anúncios"),
                    ],
                )
                .properties(height=max(110, len(top) * 36)),
                key="market_top",
                alt=f"{rank} entre os distritos com preços no recorte.",
            )
            st.caption(
                f"Distritos com preços no recorte · {len(top)} de {len(priced)}. "
                "Até dez por ordem do critério escolhido, com desempate alfabético. "
                "A tabela completa segue a mesma ordem."
            )
    return ordered


def _insights(prices, summary, city, districts):
    q1, q3 = prices.quantile([0.25, 0.75])
    st.caption(
        "Os quartis mostram a dispersão das diárias anunciadas. A faixa central "
        "não é um intervalo de previsão ou uma medida de precisão da mediana. "
        "A coleta não informa ocupação ou receita."
    )
    leader = summary.iloc[0]
    st.markdown(
        f"Os **50% centrais** das diárias ficam entre **{brl(q1)}** e **{brl(q3)}**. "
        f"{leader.Distrito} reúne {count(leader.Preços)} dos {count(len(prices))} preços."
    )
    if districts:
        gap = prices.median() - city.median()
        relation = "acima" if gap > 0 else "abaixo"
        comparison = f"**{brl(abs(gap))} {relation}** da" if gap else "igual à"
        st.markdown(
            f"A mediana do recorte está {comparison} mediana municipal para os mesmos filtros de imóvel "
            f"({brl(city.median())}, {count(len(city))} preços · {sample_label(len(city))}). "
            "A referência inclui o recorte. A composição dos imóveis pode variar."
        )
