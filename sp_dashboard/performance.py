"""Resultados agregados publicados em docs/airbnb-sp, independentes do cache."""

import altair as alt
import pandas as pd
import streamlit as st

from sp_dashboard import ui

# modeling.md, Spatial. Valores publicados com duas casas decimais.
SPATIAL = [
    ("Mediana", 209.58, 1086.76),
    ("OLS A", 193.14, 2399.25),
    ("OLS B", 186.28, 1282.74),
    ("OLS C", 1864.29, 13514.80),
    ("Ridge A", 192.20, 2227.24),
    ("Ridge B", 180.71, 1271.34),
    ("Ridge C", 192.40, 1226.28),
    ("Boost A", 174.00, 1057.27),
    ("Boost B", 163.51, 1056.67),
    ("Boost C", 163.32, 1057.27),
]


def error_table(scores: pd.DataFrame) -> None:
    formatted = scores.copy()
    for col in ("MAE", "RMSE"):
        formatted[col] = formatted[col].map(ui.brl)
    st.dataframe(formatted, hide_index=True, height="content")


def render() -> None:
    st.subheader("Sprint 3 · Referência de precisão espacial")
    st.write(
        "**Boost B** é a referência espacial de dezembro, distinta do modelo de junho. "
        "Em 02/12/2026, cada uma das "
        "44.172 diárias positivas foi avaliada uma vez, fora do treino. "
        "A cada rodada, uma faixa inteira ficou de fora (oeste, centro ou leste)."
    )
    st.caption(
        "Quanto menor, melhor. O MAE é o erro absoluto médio. A raiz do erro "
        "quadrático médio (RMSE) dá mais peso a erros grandes, inclusive nos preços extremos."
    )
    error_table(pd.DataFrame(SPATIAL, columns=["Modelo", "MAE", "RMSE"]))
    st.write(
        "A usa características do imóvel. B acrescenta distrito e coordenadas e reduz "
        "o MAE do Boost em **R$ 10,49**. C inclui contexto urbano e concorrência. "
        "Ganha só R$ 0,19 na média do Boost e perde em duas das três faixas."
    )
    st.caption(
        "Com divisão aleatória, o MAE do Boost B cai para R$ 151,47. Por anfitrião, "
        "fica em R$ 154,69. Mesmo entre faixas, vizinhos e anfitriões podem se sobrepor. "
        "O R² espacial de 0,0443 indica que o modelo explica pouca variação dos preços."
    )
    _forward()
    _importance()


def _forward() -> None:
    # forward.md, December 2, 2026 holdout, history=all, district=ALL.
    st.subheader("Sprint 4 · De junho a dezembro de 2026")
    st.write(
        "O **estimador** usa o vencedor do SP_BUNDLE local. "
        "No pacote publicado de junho, foi o **B selecionado** (160 iterações, "
        "7 folhas). Em 25.278 anúncios de 14/06, o MAE nas três faixas espaciais "
        "foi R$ 146,99 contra R$ 147,55 do B original (80 iterações, 15 folhas). "
        "Essas faixas também serviram para escolher a configuração."
    )
    st.write(
        "Outros 8.310 anúncios de junho calibraram intervalos com **90% de cobertura "
        "nominal**. Em 02/12, o teste temporal usou os mesmos **8.575 anúncios** para "
        "os dois modelos, com identificadores separados do treino e da calibração."
    )
    st.caption(
        "Cada modelo usa um raio fixo (erro absoluto de ordem 7.480 na calibração), "
        "com limite inferior truncado em zero. R$ 209,84 no original e R$ 211,13 "
        "no selecionado. A meta vale em média sob intercambialidade, hipótese "
        "que a mudança de data e a dependência entre anúncios podem comprometer."
    )
    st.dataframe(
        {
            "Modelo": ["B original", "B selecionado"],
            "MAE": [ui.brl(137.08), ui.brl(137.89)],
            "Cobertura observada": ["87,85%", "88,24%"],
            "RMSE": [ui.brl(577.72), ui.brl(581.71)],
            "Largura média": [ui.brl(414.14), ui.brl(416.56)],
        },
        hide_index=True,
    )
    st.write(
        "O ajuste de junho não reduziu o erro médio em dezembro. O intervalo do "
        "selecionado incluiu **88,24%** das diárias, abaixo da meta. A cobertura "
        "variou de 66,23% em Morumbi (77) a 97,50% em Bom Retiro (40) "
        "entre os 35 distritos com pelo menos 30 anúncios. "
        "Não há garantia individual ou por distrito."
    )
    st.caption(
        "Entre os anúncios já vistos em junho ou setembro (7.465), o MAE do "
        "selecionado foi R$ 130,12. Entre os ausentes nas duas coletas (1.110), "
        "foi R$ 190,14. Anfitriões e locais podem se repetir entre conjuntos."
    )
    st.caption(
        "Dezembro foi a única data de teste e já havia informado a escolha de B na "
        "Sprint 3. A composição da oferta pode mudar. "
        "A Sprint 4 usa o distrito do Inside Airbnb e coordenadas da própria coleta. "
        "A Sprint 3 treinou em dezembro com geografia enriquecida e outra amostra. "
        "Evite comparar os erros entre sprints. C não teve teste temporal."
    )


def _importance() -> None:
    st.subheader("Importância por permutação · Boost B · Sprint 3")
    st.write(
        "Embaralhar a capacidade aumentou o MAE em **R$ 22,75**. O gráfico mostra "
        "a média de três faixas espaciais de dezembro, com uma permutação por "
        "variável em 1.024 anúncios de validação por faixa."
    )
    # modeling.md, Held-out importance (Boost B).
    frame = pd.DataFrame(
        {
            "Variável": [
                "Capacidade",
                "Banheiros",
                "Acomodação",
                "Coordenada norte",
                "Distrito",
                "Coordenada leste",
            ],
            "Aumento do MAE": [22.75, 14.71, 11.99, 6.59, 1.69, 0.00],
        }
    )
    frame["Variação"] = frame["Aumento do MAE"].map(ui.brl)
    ui.chart(
        alt.Chart(frame)
        .mark_bar(color=ui.TEAL)
        .encode(
            y=alt.Y("Variável:N", sort=None, title=None),
            x=alt.X("Aumento do MAE:Q", title="Aumento do MAE (R$)"),
            tooltip=["Variável:N", "Variação:N"],
        )
        .properties(height=220),
        key="performance_importance",
        alt="Aumento médio do erro ao embaralhar cada variável no Boost B da Sprint 3.",
    )
    st.caption(
        "A coordenada leste definiu as faixas, o que limita a variação dentro delas. "
        "Variáveis correlacionadas podem se substituir. A importância é exploratória "
        "e não indica causalidade nem explica a previsão individual do modelo de junho."
    )
    st.caption(
        "Resultados publicados em docs/airbnb-sp/modeling.md e forward.md. "
        "São resultados fixos. A equivalência do SP_BUNDLE local ao publicado não foi verificada."
    )
