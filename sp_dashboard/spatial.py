import altair as alt
import streamlit as st

from analysis import sp_spatial
from sp_dashboard import data, maps, ui
from sp_dashboard.market import SMALL_SAMPLE, sample_label


def render() -> None:
    try:
        rows = data.load_listings()
        shapes = data.load_districts()
    except data.INPUT_ERRORS:
        st.warning("Confira os anúncios e os limites distritais em SP_CACHE.")
        return

    current = rows[rows.is_current]
    if shapes.empty or not current.district_code.isin(shapes.index).all():
        st.warning(
            "Confira a correspondência entre anúncios e limites distritais em SP_CACHE."
        )
        return
    table = (
        current.groupby("district_code")
        .agg(
            Distrito=("district", "first"),
            Anúncios=("district", "size"),
            Preços=("target_brl", "count"),
            BRL=("target_brl", "median"),
        )
        .reindex(shapes.index)
    )
    table["Distrito"] = table.Distrito.fillna(shapes.index.to_series())
    table["Mediana"] = table.BRL.map(ui.brl, na_action="ignore").fillna("Sem preço")
    table["Amostra"] = table.Preços.fillna(0).map(sample_label)
    st.caption(SMALL_SAMPLE)
    criterion = "indisponível"
    table["LISA"] = "Indisponível"
    st.write(
        f"Em 02/12/2026, {ui.count(len(current))} anúncios atuais em São Paulo tinham "
        f"{ui.count(int(table.Preços.sum()))} diárias positivas informadas. "
        "Cada distrito entra com sua mediana e tem o mesmo peso."
    )
    try:
        stats = _moran(table.BRL, shapes)
    except ValueError:
        st.warning(
            "LISA indisponível. São necessários ao menos três distritos com vizinhos e medianas que variem."
        )
    else:
        local = stats.local
        raw = st.checkbox(
            "Mostrar p bruto no mapa e na tabela (exploratório)", key="spatial_raw"
        )
        criterion = "p bruto ≤ 0,05 · exploratório" if raw else "q BH ≤ 0,05"
        signals = (local.p if raw else local.q) <= 0.05
        table.loc[local.index, "LISA"] = local.quadrant.where(
            signals, "Não significativo"
        )
        table["Vizinhos"] = local.neighbors
        for label, values in [
            ("I local", local.I),
            ("p bruto", local.p),
            ("q BH", local.q),
        ]:
            table[label] = values.map(lambda x: _decimal(x, 4))
        a, b, c, d = st.columns(4)
        a.metric("I de Moran global", _decimal(stats.global_i, 3))
        b.metric("p global", _decimal(stats.p, 4))
        c.metric("Exploratório · p bruto ≤ 0,05", str((local.p <= 0.05).sum()))
        d.metric("Após ajuste · q ≤ 0,05", str((local.q <= 0.05).sum()))
        st.caption(
            f"{len(local)} distritos com vizinhos · teste bilateral com 9.999 permutações. São vizinhos os distritos separados por até 1 m. "
            "O ajuste de Benjamini-Hochberg (BH) considera os vários testes locais. "
            f"Mapa e tabela usam {criterion}. As permutações testam associação entre "
            "distritos e não medem a precisão das medianas nem indicam causalidade."
        )
        st.write(
            f"A média das medianas é {ui.brl(table.loc[local.index, 'BRL'].mean())}. "
            "Valores positivos de I global indicam semelhança entre vizinhos."
        )
        if len(local) == 96:
            st.info(
                "Na análise publicada de 02/12, nenhum dos 96 distritos passou pelo "
                "ajuste BH a 5%. Ao limitar o teste aos 70 com pelo menos 30 preços, "
                "três passaram. A escolha da amostra altera a vizinhança e os testes."
            )
        if raw and len(local) == 96:
            st.info(
                "No mapa exploratório publicado com p bruto, os quatro sinais HH ficam no sul "
                "(Cidade Dutra, Grajaú, Parelheiros e Marsilac). José Bonifácio, no leste, "
                "aparece abaixo da média, com vizinhos acima dela. "
                "Marsilac tem só 24 preços. A composição dos imóveis e amostras pequenas "
                "podem afetar as medianas."
            )
    tips = ["Distrito:N", "Mediana:N", "Preços:Q", "Anúncios:Q", "Amostra:N", "LISA:N"]
    if "p bruto" in table:
        tips.extend(["Vizinhos:Q", "I local:N", "p bruto:N", "q BH:N"])
    chosen = st.multiselect(
        "Distritos",
        sorted(table.Distrito),
        key="spatial_compare",
        on_change=ui.copy_filter, args=("spatial_compare", "market_district"),
        placeholder="Todos os distritos",
    )
    st.caption(
        "O contorno laranja destaca a seleção da tabela. Mapas e testes usam a base "
        "municipal completa. Os filtros de imóvel da visão geral não se aplicam aqui."
    )
    price = maps.district_map(
        shapes, table, value="BRL", title="Mediana (R$)", tooltips=tips, selected=chosen
    )
    colors = {
        "HH": "#a72e46",
        "LL": "#265598",
        "HL": "#ed9941",
        "LH": "#35a99c",
        "Não significativo": "#dae0e7",
        "Indisponível": "#686777",
    }
    lisa = price.encode(
        color=alt.Color(
            "LISA:N",
            scale=alt.Scale(domain=list(colors), range=list(colors.values())),
            legend=alt.Legend(orient="bottom", columns=2, title=None),
        )
    )
    left, right = st.columns(2)
    with left:
        st.subheader("Diária anunciada")
        ui.chart(price, key="spatial_price", alt="Mediana da diária por distrito")
        st.caption(
            "Cinza indica ausência de preço. Distritos extensos podem ter poucos anúncios."
        )
    with right:
        st.subheader(f"Associação local · LISA · {criterion}")
        ui.chart(
            lisa, key="spatial_lisa", alt="Associação entre o distrito e seus vizinhos"
        )
        st.caption(
            "A primeira letra indica o distrito e a segunda, a média dos vizinhos. "
            "H indica acima e L abaixo da média das medianas. HH e LL agrupam semelhantes. "
            "HL e LH indicam contrastes. Sem preço ou sem vizinho com preço, não há teste."
        )
    st.subheader(f"Comparar distritos · LISA · {criterion}")
    comparison = table[table.Distrito.isin(chosen)] if chosen else table
    ui.count_table(
        comparison.sort_values("BRL", ascending=False).drop(columns="BRL"),
        "Preços", "Anúncios",
    )


def _decimal(value, digits):
    return f"{value:.{digits}f}".replace(".", ",")


@st.cache_data(max_entries=2, show_spinner="Calculando associação espacial…")
def _moran(prices, shapes):
    return sp_spatial.moran(prices, shapes)
