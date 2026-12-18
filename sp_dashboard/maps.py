"""Mapas distritais locais, sem mosaicos externos ou coordenadas de anúncios."""

from functools import lru_cache

import altair as alt
import pandas as pd
import shapely as sh

from sp_dashboard import ui


@lru_cache(maxsize=1)
def _simplified(shapes: tuple):
    # Shapely geometries are immutable. Never cache the filtered table.
    return sh.coverage_simplify(shapes, 15)


def district_map(
    shapes: pd.Series,
    table: pd.DataFrame,
    *,
    value: str,
    title: str,
    tooltips: list[str],
    selected=(),
    currencies=(),
):
    """Combine por district_code. A tabela deve conter só agregados públicos."""
    # Simplificação cartográfica em metros apenas para exibição.
    polygons = _simplified(tuple(shapes))
    aligned = table.reindex(shapes.index).astype(object)
    aligned["Selecionado"] = aligned.get("Distrito", shapes.index).isin(selected)
    values = table[value].dropna()
    # Only comparable, publishable values from this citywide profile.
    domain = [float(values.min()), float(values.max())] if len(values) else [0, 1]
    legend = None
    if len(values):
        legend = alt.Legend(
            orient="bottom", gradientLength=200, tickCount=3, labelExpr=ui.INTEGER_LABEL
        )
    tips = []
    for tip in tooltips:
        field, _, kind = tip.rpartition(":")
        if kind == "Q":
            label = f"{field} · texto"
            formatter = ui.brl if field in currencies else ui.count
            aligned[label] = aligned[field].map(formatter, na_action="ignore").fillna("—")
            tips.append(alt.Tooltip(f"{label}:N", title=field))
        else:
            tips.append(tip)
    records = aligned.where(aligned.notna(), None).to_dict("records")
    features = [
        {"type": "Feature", "geometry": sh.geometry.mapping(polygon), **record}
        for polygon, record in zip(polygons, records, strict=True)
    ]
    hover = alt.selection_point(
        on="pointerover", clear="pointerout", fields=["Distrito"], empty=False
    )
    return (
        alt.Chart(alt.InlineData(values=features))
        .mark_geoshape(stroke="white", strokeWidth=0.6)
        .project(type="identity", reflectY=True)
        .encode(
            color=alt.condition(
                alt.expr.isValid(alt.datum[value]),
                alt.Color(
                    f"{value}:Q",
                    title=title,
                    scale=alt.Scale(
                        domain=domain, range=["#bcebe2", "#103d67"], nice=False, zero=False
                    ),
                    legend=legend,
                ),
                alt.value("#adb5bd"),
            ),
            stroke=(
                alt.when(alt.datum.Selecionado).then(alt.value("#ea690c"))
                .when(hover).then(alt.value("#733b99"))
                .otherwise(alt.value("white"))
            ),
            strokeWidth=(
                alt.when(alt.datum.Selecionado).then(alt.value(2.8))
                .when(hover).then(alt.value(2))
                .otherwise(alt.value(0.6))
            ),
            tooltip=tips,
        )
        .add_params(hover)
        .properties(height=360)
    )
