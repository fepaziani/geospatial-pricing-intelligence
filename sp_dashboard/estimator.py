"""Estimativa local da diária anunciada em São Paulo."""

import math
import os
import pickle
import zlib
from pathlib import Path

import streamlit as st

from analysis.sp_predict import Predictor
from analysis.sp_properties import AMENITIES
from sp_dashboard import data, ui
from sp_dashboard.estimator_inputs import (
    default_bundle,
    district_point,
    property_label,
    verified_bundle,
)
from sp_dashboard.market import ROOMS, SMALL_SAMPLE, sample_label

MODEL_ERRORS = (
    *data.INPUT_ERRORS,
    AttributeError,
    IndexError,
    ImportError,
    ArithmeticError,
    RuntimeError,
)

LABELS = {
    "room_type": "Acomodação",
    "property_type": "Tipo de imóvel",
    "accommodates": "Hóspedes",
    "bedrooms": "Dormitórios",
    "beds": "Camas",
    "bathrooms": "Banheiros",
    "minimum_nights": "Mínimo de noites",
    "maximum_nights": "Máximo de noites",
    "amenity_count": "Total de comodidades",
    "amenity_wifi": "Wi-Fi",
    "amenity_kitchen": "Cozinha",
    "amenity_ac": "Ar-condicionado",
    "amenity_elevator": "Elevador",
    "amenity_workspace": "Espaço de trabalho",
    "amenity_self_checkin": "Entrada autônoma",
    "amenity_washer": "Máquina de lavar",
    "district": "Distrito",
    "x_m": "Coordenada leste (m)",
    "y_m": "Coordenada norte (m)",
}


@st.cache_resource(max_entries=1, show_spinner="Carregando modelo local…")
def _model(path: Path, modified_ns: int, verify_default: bool) -> Predictor:
    if verify_default:
        return Predictor(verified_bundle(path))
    return Predictor(path)  # Explicitly configured, trusted local override.


def _labels(column):
    return sorted(
        v
        for v in column.dropna().unique()
        if isinstance(v, str) and v and v == v.strip()
    )


def _fields(rows, districts, types):
    district = st.selectbox(
        "Distrito do Inside Airbnb",
        districts,
        index=districts.index("Bela Vista") if "Bela Vista" in districts else 0,
        key="estimator_district",
    )
    st.caption(
        "O modelo usa um ponto representativo da oferta atual do distrito, sem endereço exato. "
        "A diária pode variar dentro do distrito; o intervalo não mede essa variação adicional."
    )
    left, middle, right = st.columns(3)
    room = left.selectbox(
        "Acomodação",
        list(ROOMS),
        format_func=ROOMS.__getitem__,
        key="estimator_room_type",
    )
    compatible = _labels(rows.loc[rows.room_type.eq(room) & rows.is_current, "property_type"])
    if not compatible:
        st.info("Não há tipos de imóvel disponíveis para esta acomodação.")
        return None
    types = [kind for kind in types if kind in compatible]
    if st.session_state.get("estimator_property_type") not in types:
        st.session_state.pop("estimator_property_type", None)
    category = middle.selectbox(
        "Tipo de imóvel",
        types,
        format_func=property_label,
        index=types.index("Entire rental unit") if "Entire rental unit" in types else 0,
        key="estimator_property_type",
    )
    guests = right.number_input("Hóspedes", value=2, key="estimator_accommodates")
    with st.expander("Características opcionais", expanded=True):
        st.caption(
            "O modelo preenche os dados ausentes com valores ajustados no treino."
        )
        a, b, c = st.columns(3)
        bedrooms = a.number_input("Dormitórios", value=1, key="estimator_bedrooms")
        bathrooms = b.number_input(
            "Banheiros", min_value=0.0, value=1.5, step=0.5, key="estimator_bathrooms"
        )
        beds = c.number_input("Camas", value=1, key="estimator_beds")
        nights = a.number_input(
            "Mínimo de noites", min_value=1, value=2, key="estimator_minimum_nights"
        )
        maximum = c.number_input(
            "Máximo de noites", min_value=1, value=None, key="estimator_maximum_nights"
        )
        total = b.number_input(
            "Total de comodidades",
            min_value=0,
            value=None,
            key="estimator_amenity_count",
        )
        choices = {"Não informado": None, "Sim": True, "Não": False}
        amenities = {}
        columns = st.columns(4)
        for i, key in enumerate(AMENITIES):
            choice = columns[i % 4].selectbox(
                LABELS[key],
                list(choices),
                index=int(key == "amenity_wifi"),
                key=f"estimator_{key}",
            )
            amenities[key] = choices[choice]
    return {
        "district": district,
        "room_type": room,
        "property_type": category,
        "accommodates": guests,
        "bedrooms": bedrooms,
        "bathrooms": bathrooms,
        "beds": beds,
        "minimum_nights": nights,
        "maximum_nights": maximum,
        "amenity_count": total,
        **amenities,
    }


def render() -> None:
    bundle = os.environ.get("SP_BUNDLE", str(default_bundle()))
    if not bundle:
        st.warning(
            "Estimador desativado. Configure SP_BUNDLE com um bundle.joblib confiável."
        )
        return
    unavailable = (
        "Modelo indisponível, incompatível ou com checksum inválido. "
        "Confira SP_BUNDLE e as versões em requirements-dashboard.txt."
    )
    try:
        requested = Path(bundle).expanduser()
        verify_default = requested == default_bundle() or "SP_BUNDLE" not in os.environ
        path = requested.resolve(strict=True)
        verify_default = verify_default or path == default_bundle().resolve()
        if not path.is_file():
            st.warning(unavailable)
            return
        model = _model(path, path.stat().st_mtime_ns, verify_default)
    except (*MODEL_ERRORS, EOFError, pickle.UnpicklingError, zlib.error):
        # Joblib pode propagar exceções das classes restauradas.
        st.warning(unavailable)
        return
    try:
        rows = data.load_listings()
        districts = _labels(rows["neighbourhood_cleansed"])
        types = _labels(rows["property_type"])
        if not districts or not types:
            raise ValueError
    except data.INPUT_ERRORS:
        st.warning(
            "Confira SP_CACHE. A base de anúncios é necessária para validar distritos e tipos de imóvel."
        )
        return
    listing = _fields(rows, districts, types)
    if listing is None:
        return
    try:
        listing["latitude"], listing["longitude"] = district_point(rows, listing["district"])
    except data.INPUT_ERRORS:
        st.error("Não há localização válida para este distrito. Selecione outro distrito.")
        return
    if listing["accommodates"] < 1 or listing["beds"] < 0 or listing["bedrooms"] < 0:
        st.error(
            "Informe ao menos um hóspede e quantidades não negativas de camas e dormitórios."
        )
        return
    if (
        listing["maximum_nights"] is not None
        and listing["maximum_nights"] < listing["minimum_nights"]
    ):
        st.error("O máximo de noites deve ser igual ou superior ao mínimo.")
        return
    quote = _predict(model, listing)
    if quote is None:
        st.warning(unavailable)
        return
    _summary(quote)
    _contributions(quote)
    _comparables(rows, listing)


def _predict(model, listing):
    try:
        quote = model.predict(listing)
        if not all(
            math.isfinite(value)
            for key, value in quote.items()
            if key not in ("district", "source")
        ):
            raise ValueError("Resultado não finito")
        if not 0 <= quote["lower_brl"] <= quote["point_brl"] <= quote["upper_brl"]:
            raise ValueError("Intervalo inválido")
    except MODEL_ERRORS:
        return None
    return quote


def _summary(quote):
    level = f"{quote['level']:.0%}"
    left, middle, right = st.columns(3)
    left.metric("Diária anunciada estimada", ui.brl(quote["point_brl"]))
    middle.metric(f"Limite inferior · {level} nominal", ui.brl(quote["lower_brl"]))
    right.metric(f"Limite superior · {level} nominal", ui.brl(quote["upper_brl"]))
    st.caption(
        "O intervalo de previsão usa um raio comum do pacote local, com piso em zero. "
        "No B selecionado publicado, a calibração com 8.310 anúncios de junho deu "
        "raio de R$ 211,13. Em 8.575 anúncios de dezembro, a cobertura foi 88,24%. "
        "Mudanças na oferta podem afetar a cobertura. Não há garantia individual "
        "ou por distrito. A identidade do pacote local com o publicado não foi verificada."
    )
    left, right = st.columns(2)
    left.metric(
        "Anúncios do distrito no desenvolvimento · junho", ui.count(quote["support"])
    )
    right.metric(
        "Erro absoluto médio · validação espacial", ui.brl(quote["oof_mae_brl"])
    )
    source = {
        "district": "erro do distrito (30 ou mais anúncios)",
        "sparse": "erro agregado de todos os distritos por amostra pequena (1 a 29 anúncios)",
        "unseen": "erro agregado de todos os distritos (distrito sem exemplos em junho)",
    }[quote["source"]]
    st.caption(
        f"{quote['district']} · {source}. Erro em faixas geográficas de junho "
        "fora do treino, reutilizadas na seleção do modelo. Não altera o intervalo."
    )


def _contributions(quote):
    st.subheader("Como o modelo chegou à diária")
    st.caption(
        "Some à referência de junho as variações na ordem exibida para obter a estimativa. "
        "A ordem influencia os valores. Eles descrevem o modelo e não indicam efeitos causais. "
        "Pode haver diferenças de arredondamento."
    )
    changes = {
        key.removeprefix("delta_"): value
        for key, value in quote.items()
        if key.startswith("delta_")
    }
    st.dataframe(
        {
            "Etapa": ["Ponto de partida", *(LABELS[k] for k in changes)],
            "Campo": ["Referência", *changes],
            "Valor (R$)": [quote["base_brl"], *changes.values()],
        },
        hide_index=True,
        column_config={"Valor (R$)": st.column_config.NumberColumn(format="%+.2f")},
    )


def _comparables(rows, listing):
    st.subheader("Diárias anunciadas em imóveis comparáveis")
    strict = st.checkbox(
        "Exigir também o mesmo tipo de imóvel e número de dormitórios",
        value=True,
        key="estimator_strict",
    )
    st.caption(
        f"Diárias positivas de 02/12/2026 em {listing['district']} (Inside Airbnb), "
        f"mesma acomodação ({ROOMS[listing['room_type']]}) e capacidade exata "
        f"({listing['accommodates']}). A localização dentro do distrito e as "
        "comodidades podem variar. Os quartis descrevem a metade central dos preços "
        "observados e não medem o erro da previsão."
    )
    mask = (
        rows.is_current
        & rows.eligible
        & rows.target_brl.gt(0)
        & rows.room_type.eq(listing["room_type"])
        & rows.accommodates.eq(listing["accommodates"])
    )
    if strict:
        mask &= rows.property_type.eq(listing["property_type"]) & rows.bedrooms.eq(
            listing["bedrooms"]
        )
    city = rows.loc[mask, "target_brl"]
    prices = rows.loc[
        mask & rows.neighbourhood_cleansed.eq(listing["district"]), "target_brl"
    ]
    st.caption(f"Amostra local · {sample_label(len(prices))}. {SMALL_SAMPLE}")
    if not city.empty:
        st.caption(
            f"Município com os mesmos critérios, incluindo o distrito · "
            f"{ui.count(len(city))} preços · mediana {ui.brl(city.median())} · "
            f"{sample_label(len(city))}."
        )
    if prices.empty:
        st.info("Nenhum anúncio comparável com diária disponível neste recorte.")
        return
    if len(prices) < 5:
        st.info(
            "Poucos comparáveis (menos de 5). A mediana pode variar muito com um único anúncio."
        )
        n, median = st.columns(2)
    else:
        ui.comparable_metrics(prices, count_label="Comparáveis", median_label="Mediana")
        return
    n.metric("Comparáveis", ui.count(len(prices)))
    median.metric("Mediana", ui.brl(prices.median()))
