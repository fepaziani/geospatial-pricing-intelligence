"""Identidade visual e formatação comuns às seções."""

import streamlit as st


def style():
    st.html("""
    <style>
      [data-testid="stMainBlockContainer"] {
        max-width: 86rem; padding: 4.35rem clamp(1rem, 4vw, 4rem) 4rem;
      }
      [data-testid="stMain"] :is(h1,h2,h3) {letter-spacing: -.032em; text-wrap: balance;}
      [data-testid="stMain"] h3 {font-size: clamp(1.2rem, 2vw, 1.5rem);}
      .st-key-masthead {
        border-radius: 16px; padding: 1.25rem clamp(1.1rem, 3vw, 2.2rem);
        background: repeating-radial-gradient(ellipse 44% 230% at 105% 140%,
          transparent 0 19px, #a8efe719 20px 21px),
          linear-gradient(108deg, #0c2940 35%, #096b68);
        border-left: 5px solid #ecaa56;
      }
      .st-key-masthead [data-testid="stVerticalBlock"] {gap: .35rem;}
      .st-key-masthead [data-testid="stCaptionContainer"] p {
        color: #bcf2e6; font-size: .8rem; letter-spacing: .09em; font-weight: 650;
      }
      [data-testid="stMain"] .st-key-masthead h1 {
        font: 500 clamp(1.85rem, 3.3vw, 2.7rem)/1.1 Georgia, serif;
        padding: 0 0 .8rem; color: white;
      }
      [data-testid="stSidebar"] {border-top: 5px solid #117973;}
      [data-testid="stSidebar"] [role="radiogroup"] {gap: .45rem;}
      [data-testid="stSidebar"] [role="radiogroup"] label {
        padding: .45rem .65rem; width: 100%; border-radius: .55rem;
      }
      [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
        background: #16827e22; box-shadow: inset 3px 0 #16827e;
      }
      [data-testid="stMetric"] {
        height: 100%; padding: .85rem 1rem; border-radius: .8rem;
        background: linear-gradient(145deg,#16827e12,transparent);
        border: 1px solid #628c973f; border-top: 3px solid #16827e;
      }
      [data-testid="stMetricLabel"] {min-height: 2.5rem;}
      [data-testid="stMetricLabel"] p {white-space: normal; line-height: 1.35;}
      [data-testid="stMetricValue"] {
        font-variant-numeric: tabular-nums; font-weight: 650; letter-spacing: -.035em;
        font-size: clamp(1.13rem, 1.85vw, 1.85rem);
      }
      [data-testid="stMetricValue"] > div {white-space: normal; overflow-wrap: anywhere;}
      @media (max-width: 1000px) {
        [data-testid="stMain"] [data-testid="stHorizontalBlock"]:has(
          [data-testid="stMetric"]) {display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .7rem;}
        [data-testid="stMain"] [data-testid="stColumn"]:has(
          [data-testid="stMetric"]) {width: 100%; min-width: 0;}
      }
      @media (max-width: 640px) {
        [data-testid="stMetric"] {padding: .65rem;}
        [data-testid="stDataFrame"]::before {
          content: "Deslize a tabela para ver mais colunas →";
          display: block; font-size: .82rem; margin-bottom: .5rem;
        }
        [data-testid="stMetricValue"] {font-size: clamp(1rem,4.55vw,1.3rem);}
        [data-testid="stMainBlockContainer"] {padding-top: 3.9rem;}
      }
    </style>
    """)


def masthead(context, title):
    with st.container(key="masthead", gap="xxsmall"):
        st.caption(f"SÃO PAULO   /   {context}")
        st.title(title, anchor=False)


def navigation(market, sections, source):
    with st.sidebar:
        st.caption("EXPLORAR   /   " + market.upper())
        section = st.radio(
            "Navegação",
            list(sections),
            key=f"{market.lower()}_section",
            label_visibility="collapsed",
        )
        keep_filters(market, section)
        st.button(
            f"Limpar filtros · {market}",
            key=f"reset_{market.lower()}",
            on_click=_reset,
            args=(market.lower(),),
            width="stretch",
        )
        st.divider()
        st.caption(source)
    return section


def brl(value: float) -> str:
    return f"R$ {value:,.2f}".translate(str.maketrans(",.", ".,"))


def count(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


# Vega runs in the browser, whose default locale may be en-US.
INTEGER_LABEL = "replace(format(datum.value, ',.0f'), regexp(',', 'g'), '.')"
MAP_NOTE = (
    "Mapa municipal · o contorno laranja indica a seleção. A escala usa os valores "
    "disponíveis em toda a cidade para o indicador e os demais filtros."
)

TEAL = "#16827e"
BLUE = "#4276a5"


def chart(plot, *, key: str, alt: str):
    st.altair_chart(
        plot.configure_view(stroke=None).configure_axis(
            gridOpacity=0.18, labelFontSize=12, titleFontSize=12,
            titlePadding=12, labelPadding=6, domain=False, tickSize=0,
        ).configure_legend(
            labelFontSize=12, titleFontSize=12, titlePadding=8,
        ).configure_bar(
            cornerRadiusEnd=4
        ),
        width="stretch",
        key=key,
        alt=alt,
    )


def count_table(frame, *columns):
    """Preserva ordenação numérica e mostra milhares mesmo fora do locale pt-BR."""
    st.dataframe(
        frame.style.format(dict.fromkeys(columns, count), na_rep="—"),
        hide_index=True,
    )


def comparable_metrics(prices, *, count_label: str, median_label: str) -> None:
    """Quartis de uma amostra já validada para exibição."""
    n, lower, median, upper = st.columns(4)
    lower.metric("1º quartil", brl(prices.quantile(0.25)))
    upper.metric("3º quartil", brl(prices.quantile(0.75)))
    n.metric(count_label, count(len(prices)))
    median.metric(median_label, brl(prices.median()))


FILTERS = {
    "airbnb": ("market_", "estimator_", "spatial_compare", "spatial_raw"),
    "itbi": ("itbi_", "history_"),
}


def _reset(market):
    for key in list(st.session_state):
        if key.startswith(FILTERS[market]) and key != f"{market}_section":
            del st.session_state[key]


def keep_filters(market, section):
    # Interrupt Streamlit's cleanup of widgets hidden by navigation.
    visible = {
        ("Airbnb", "Estimador de diária"): ("estimator_",),
        ("ITBI", "Visão geral do mercado"): ("itbi_month", "itbi_use", "itbi_district"),
        ("ITBI", "Estimador de venda"): ("history_", "itbi_area_", "itbi_estimator_"),
    }.get((market, section), ())
    for key in list(st.session_state):
        if key in ("itbi_section", "spatial_raw") or key.startswith(visible):
            continue
        if key == "itbi_area" and market == "ITBI" and section == "Visão geral do mercado":
            continue
        if key.startswith(FILTERS["airbnb"] + FILTERS["itbi"]):
            st.session_state[key] = st.session_state[key]


def copy_filter(source, target):
    st.session_state[target] = st.session_state[source]
