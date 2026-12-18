"""Resolve São Paulo ITBI sales to district geography using fiscal blocks."""

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh

from analysis import (
    airbnb_sp,
    sp_base,
    sp_enrich,
    sp_geojson,
    sp_ibge,
    sp_itbi,
    sp_spatial,
    sp_urban,
)

PAGES = {
    0: "ec8b1bd17a5cd0dcba471dc50aaa72c0cd6540d62fd3526403c82288a52aeff6",
    25000: "0d4401721006352914652dfa19b8b1e07533a812afab1cc4e2d22ee8d40b2c17",
    50000: "3842e208c10b4299f4df14fcb8c808716659aa5a517ba817769421e7775a4486",
}


def _page(path, start, pin):
    digest = hashlib.sha256()
    for feature in sp_geojson.features(
        path, count=min(25000, 64240 - start), total=64240
    ):
        feature.pop("id")  # Request-specific WFS identifier
        digest.update(json.dumps(feature, sort_keys=True).encode())
        props = feature["properties"]
        yield (
            props["cd_identificador_original_quadra_fiscal"],
            props["cd_setor_fiscal"] + props["cd_quadra_fiscal"],
            props["cd_tipo_quadra"],
            props["cd_situacao_quadra"],
            props["cd_situacao_setor"],
            props["dt_carga"],
            props["qt_area_quadra_fiscal"],
            sh.geometry.shape(feature["geometry"]),
        )
    if digest.hexdigest() != pin:
        raise ValueError("GeoSampa quadra content changed")


def blocks(cache: Path) -> pd.DataFrame:
    rows = [
        row
        for start, pin in PAGES.items()
        for row in _page(cache / f"quadra-{start}.geojson", start, pin)
    ]
    frame = pd.DataFrame(
        rows,
        columns=[
            "original",
            "block",
            "kind",
            "status",
            "sector_status",
            "vintage",
            "area",
            "geometry",
        ],
    )
    if not (
        frame.original.is_unique
        and frame.original.is_monotonic_increasing
        and frame.vintage.eq("2026-12-14T03:00:00Z").all()
    ):
        raise ValueError("Inconsistent quadra pages")
    parts = frame[frame.kind.eq("F")]
    shapes = parts.geometry.to_numpy()
    if not (
        parts.block.str.fullmatch("[0-9]{6}").all()
        and sh.is_valid(shapes).all()
        and (sh.get_type_id(shapes) == 3).all()
        and np.allclose(sh.area(shapes), parts.area, rtol=0.001)
    ):
        raise ValueError("Invalid fiscal geometry or key")
    return parts


def _contained(parts, polygons):
    """Require every fiscal part to intersect only one and the same covering area."""
    shapes = parts.geometry.to_numpy()
    areas = polygons.to_numpy()
    tree = sh.STRtree(shapes)
    j, i = tree.query(areas, predicate="intersects")
    sh.prepare(areas)
    keep = (np.bincount(i)[i] == 1) & sh.covers(areas[j], shapes[i])
    codes = pd.Series(index=parts.index, dtype="string")
    codes.iloc[i[keep]] = polygons.index.to_numpy()[j[keep]]
    groups = codes.groupby(parts.block)
    return groups.first().where(
        (groups.count() == groups.size()) & (groups.nunique() == 1)
    )


def _districts(cache, parts):
    shapes = sp_spatial.districts(cache)
    names = {
        d.code: airbnb_sp.label_key(d.name).upper()
        for d in airbnb_sp.load_districts(cache / "distritos.geojson")
    }
    frame = parts.groupby("block").size().to_frame("fiscal_parts")
    ok = (parts.status.eq(1) & parts.sector_status.eq(1)).groupby(parts.block).all()
    frame["district_code"] = _contained(parts, shapes).where(ok)
    frame["district"] = frame.district_code.map(names)
    frame["geo_status"] = np.select(
        [~ok, frame.district_code.isna()], ["status", "unresolved"], default="matched"
    )
    return frame, names


def _context(cache, parts, frame, names):
    tracts = sp_ibge.load_tracts(cache)
    parents = tracts.tract.str[:9]
    if (
        set(names.values()) != set(tracts.district)
        or parents.nunique() != 96
        or tracts.groupby(parents).district.nunique().max() != 1
    ):
        raise ValueError("IBGE district correspondence changed")
    totals = tracts.groupby("district")[["V0001", "V0003", "area_km2"]].sum()
    context = pd.DataFrame(index=frame.index)
    context["district_population_km2"] = frame.district.map(
        totals.V0001 / totals.area_km2
    )
    context["district_private_units_km2"] = frame.district.map(
        totals.V0003 / totals.area_km2
    )
    context["tract"] = _contained(parts, tracts.set_index("tract").geometry)
    measures = sp_ibge.indicators(tracts).assign(
        tract=tracts.tract, parent=tracts.district, head_income_brl=tracts.V06004
    )
    context = context.join(measures.set_index("tract"), on="tract", validate="m:1")
    context["district_disagrees"] = (
        context.pop("parent").astype("string").ne(frame.district)
    )
    return context


def _access(cache, parts):
    bounds = pd.DataFrame(sh.bounds(parts.geometry.to_numpy()), index=parts.index)
    groups = bounds.groupby(parts.block)
    low, high = groups.min(), groups.max()
    centers = (
        pd.DataFrame(
            {
                "x_m": (low[0] + high[2]) / 2,
                "y_m": (low[1] + high[3]) / 2,
                "radius_m": np.hypot(high[2] - low[0], high[3] - low[1]) / 2,
            }
        )
        .rename_axis("id")
        .reset_index()
    )
    sites = [
        sp_urban.load_sites(cache / f"{layer}.geojson")
        for layer in ("estacao_metro", "estacao_trem", "equipamento_saude_hospital")
    ]
    return centers, sp_urban.access(centers, *sites)


ITBI_SHA = "970fe83fa15d06e42af115e48c7ab32a6aa6f2f407c5011002cd9c25a449cb7e"
COLUMNS = [
    "payment_month",
    "source_row",
    "transaction_date",
    "sql",
    "registry",
    "registration",
    "use_code",
    "standard_code",
    "land_m2",
    "frontage_m",
    "ideal_fraction",
    "acc",
    "declared_brl",
    "price_cents",
    "area_m2",
    "brl_per_built_m2",
]


def _sales(cache):
    import pyarrow.parquet as pq

    path = cache / "itbi.parquet"
    meta = json.loads((cache / "itbi.manifest.json").read_bytes())
    if not (
        sp_base.sha256(path) == meta["sha256"] == ITBI_SHA
        and meta["sources"] == sp_itbi._sources()
    ):
        raise ValueError("Unexpected ITBI input")
    source = pq.ParquetFile(path)
    if (
        source.metadata.num_rows != meta["rows"]
        or source.schema.names != meta["columns"]
    ):
        raise ValueError("ITBI manifest mismatch")
    pieces = []
    for batch in source.iter_batches(
        batch_size=25000, columns=COLUMNS + ["decision"], use_threads=False
    ):
        data = batch.to_pandas(use_threads=False)
        pieces.append(data.loc[data.decision.eq("eligible"), COLUMNS])
    sales = pd.concat(pieces, ignore_index=True)
    if (
        len(sales) != 218192
        or sales.duplicated(["payment_month", "source_row"]).any()
        or not sales.area_m2.gt(0).all()
        or not np.allclose(sales.brl_per_built_m2, sales.declared_brl / sales.area_m2)
    ):
        raise ValueError("Unexpected cohort or built area denominator")
    return sales


def enrich(cache: Path) -> pd.DataFrame:
    sp_base._private(cache)
    parts = blocks(cache)
    frame, names = _districts(cache, parts)
    located = frame[frame.geo_status.eq("matched")]
    usable = parts[parts.block.isin(located.index)]
    context = _context(cache, usable, located, names)
    centers, access = _access(cache, usable)
    # Sprint 5 checks one-to-one feature joins. Here id is a six-digit block.
    features = sp_enrich.combine(
        located.rename_axis("id").reset_index(),
        centers,
        context.rename_axis("id").reset_index(),
        access,
    ).set_index("id")
    lookup = pd.concat([features, frame[frame.geo_status.ne("matched")]])
    sales = _sales(cache)
    sales["block"] = sales.sql.str[:6]
    result = sales.join(lookup, on="block", validate="m:1")
    result["geo_status"] = result.geo_status.fillna("missing")
    matched = result.geo_status.eq("matched")
    if not (
        len(result) == len(sales)
        and result.district_code.notna().equals(matched)
        and result.district_code.nunique() == 96
        and result.district_disagrees.dropna().eq(False).all()
        and result.loc[matched, ["station_m", "hospital_m", "district_population_km2"]]
        .notna()
        .all()
        .all()
    ):
        raise ValueError("Inconsistent geography coverage")
    return result


def summarize(sales, codes):
    """Pool declarations, taking medians after calculating individual rates."""
    summary = (
        sales.groupby("district_code")
        .agg(
            volume=("sql", "size"),
            properties=("sql", "nunique"),
            value=("declared_brl", "median"),
            rate=("brl_per_built_m2", "median"),
        )
        .reindex(codes)
    )
    for col in ("volume", "properties"):
        summary[col] = summary[col].fillna(0).astype(int)
    return summary.rename_axis("district_code")


def publish(cache: Path, output: Path):
    sp_base._private(output)
    rows = enrich(cache)
    inputs = [
        "itbi.parquet",
        "itbi.manifest.json",
        "distritos.geojson",
        "densidade.geojson",
        *(f"quadra-{i}.geojson" for i in PAGES),
        *(f"2022_tracts_{key}_v1.0.0.parquet" for key in sp_ibge.PINS),
        *(
            f"{layer}.geojson"
            for layer in sp_urban.LAYERS
            if layer != "estacao_metro_projetada"
        ),
    ]
    with tempfile.TemporaryDirectory(dir=output) as directory:
        data = Path(directory) / "itbi_geo.parquet"
        rows.to_parquet(data, engine="pyarrow", row_group_size=25000, index=False)
        meta = {
            "inputs": {name: sp_base.sha256(cache / name) for name in inputs},
            "rows": len(rows),
            "columns": list(rows),
            "coverage": rows.geo_status.value_counts().to_dict(),
            "sha256": sp_base.sha256(data),
        }
        manifest = data.with_suffix(".manifest.json")
        manifest.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
        data.replace(output / data.name)
        manifest.replace(output / manifest.name)
    return meta


def load(output: Path, columns=None) -> pd.DataFrame:
    sp_base._private(output)
    path = output / "itbi_geo.parquet"
    meta = json.loads(path.with_suffix(".manifest.json").read_bytes())
    if meta["inputs"]["itbi.parquet"] != ITBI_SHA or meta["sha256"] != sp_base.sha256(
        path
    ):
        raise ValueError("Unexpected ITBI geography digest")
    rows = pd.read_parquet(path, columns=columns, engine="pyarrow", use_threads=False)
    if not (
        len(rows) == meta["rows"] == 218192
        and list(rows) == (meta["columns"] if columns is None else columns)
    ):
        raise ValueError("Unexpected enriched snapshot")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    print(json.dumps(publish(args.cache, args.cache), indent=2))
