"""São Paulo Censo 2022 universe context for the pinned listing snapshot."""

import argparse
import hashlib
import json
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from analysis import sp_base


def indicators(basic):
    if not (np.isfinite(basic.area_km2) & (basic.area_km2 > 0)).all():
        raise ValueError("Invalid census area")
    return pd.DataFrame(
        {
            "population_km2": basic.V0001 / basic.area_km2,
            "private_units_km2": basic.V0003 / basic.area_km2,
            "occupied_share": basic.V0007 / basic.V0003.where(basic.V0003 > 0),
            "residents_per_occupied": basic.V0005.where(basic.V0007 > 0),
        }
    )


def combine(polygons, basic, income):
    if not (set(income.tract) <= set(basic.tract) == set(polygons.tract)):
        raise ValueError("Inconsistent census coverage")
    return polygons.merge(basic, on="tract", validate="1:1").merge(
        income, on="tract", how="left", validate="1:1"
    )


def assign(rows, polygons):
    """Keep only unique strict interiors. Distances include hole boundaries."""
    import shapely as sh

    points = sh.points(rows.x_m, rows.y_m)
    shapes = polygons.geometry.to_numpy()
    i, j = sh.STRtree(shapes).query(points, predicate="intersects")
    counts = np.bincount(i, minlength=len(rows))
    status = np.select([counts == 0, counts > 1], ["outside", "ambiguous"], "boundary")
    keep = (counts[i] == 1) & sh.within(points[i], shapes[j])
    i, j = i[keep], j[keep]
    status[i] = "matched"
    result = pd.DataFrame({"id": rows.id.to_numpy(), "tract_status": status})
    result["tract"] = pd.Series(dtype="string")
    result["tract_near"] = pd.Series(dtype="boolean")
    result.loc[i, "tract"] = polygons.tract.to_numpy()[j]
    result.loc[i, "tract_near"] = sh.distance(points[i], sh.boundary(shapes[j])) <= 150
    return result


def crossings(tracts, districts, threshold=0.01):
    """Require more than threshold of the tract area in each of 2+ districts."""
    import shapely as sh

    shapes = tracts.geometry.to_numpy()
    tree = sh.STRtree(districts)
    i, j = tree.query(shapes, predicate="intersects")
    areas = sh.area(sh.intersection(shapes[i], tree.geometries[j]))
    keep = areas > threshold * sh.area(shapes)[i]
    return np.bincount(i[keep], minlength=len(shapes)) > 1


WFS = sp_base.DISTRICTS.replace("distrito_municipal", "densidade_demografica")
IPEA = "https://github.com/ipea/censobr_prep_data/releases/download/v1.0.0/"
PINS = {
    "basico": "98b42c2816d1b4be05e6c91c0b9745ec46c9f1b2d27140d8284ba6d283f89c29",
    "responsavelrenda": "7e358e021f905c3ed4755934febe71585a8d64d1ae2926ef6d82a4775cc48f4e",
}
MESH = "b9785a31587ae5738e39afd11a54fe77dc078b4bf3bdb272506bc93953485fb5"


def _mesh(path):
    import shapely as sh

    from analysis.sp_geojson import features

    digest = hashlib.sha256(b"[")
    records: list[dict] = []
    polygons = []
    for feature in features(path, count=27301, total=27301, order_by="cd_original_setor_censitario"):
        if records:
            digest.update(b", ")
        digest.update(json.dumps(feature, sort_keys=True).encode())
        records.append(feature["properties"])
        polygons.append(sh.geometry.shape(feature["geometry"]))
    digest.update(b"]")
    if digest.hexdigest() != MESH:
        raise ValueError("Unexpected GeoSampa census content or CRS")
    frame = pd.DataFrame(records)
    frame["tract"] = frame.cd_original_setor_censitario
    shapes = np.array(polygons)
    bad = ~sh.is_valid(shapes)
    shapes[bad] = sh.make_valid(shapes[bad])
    if not (
        sh.is_valid(shapes).all()
        and (sh.get_type_id(shapes) == 3).all()
        and np.allclose(sh.area(shapes), frame.qt_area_setor_censitario, rtol=0.001)
        and frame.tract.eq(frame.cd_setor_censitario_domicilio).all()
        and frame.tract.eq(frame.cd_setor_censitario_densidade).all()
    ):
        raise ValueError("Invalid tract geometry or GeoSampa keys")
    frame["geometry"] = shapes
    return frame[["tract", "geometry", "qt_populacao", "qt_domicilio", "qt_area_setor_censitario"]]


def _table(path, theme, columns):
    if sp_base.sha256(path) != PINS[theme]:
        raise ValueError("Unexpected censobr SHA-256")
    frame = pd.read_parquet(
        path,
        engine="pyarrow",
        columns=["CD_SETOR", *columns],
        filters=[("code_muni", "=", 3550308)],
    )
    # Parquet doubles are exact for integral 15-digit geocodes (< 2**53).
    code = frame.CD_SETOR.astype("Int64").astype("string")
    if code.isna().any() or not code.str.fullmatch(r"3550308[0-9]{8}").all():
        raise ValueError("Unexpected city key")
    return frame[columns].assign(tract=code)


def load_tracts(cache, *, fetch=False):
    def table(theme, columns):
        file = f"2022_tracts_{theme}_v1.0.0.parquet"
        return sp_base.acquire(
            cache, file, IPEA + file, lambda path: _table(path, theme, columns), fetch=fetch
        )

    frame = combine(
        sp_base.acquire(cache, "densidade.geojson", WFS, _mesh, fetch=fetch),
        table(
            "basico",
            ["name_district", "area_km2", "V0001", "V0002", "V0003", "V0004", "V0005", "V0007"],
        ),
        table("responsavelrenda", ["V06001", "V06004"]).assign(income_record=True),
    )
    if not (
        len(frame) == 27301
        and frame.V0001.eq(frame.qt_populacao).all()
        and frame.V0002.eq(frame.qt_domicilio).all()
        and frame.V0002.eq(frame.V0003 + frame.V0004).all()
        and frame.V0007.between(0, frame.V0003).all()
        and np.allclose(frame.area_km2 * 1e6, frame.qt_area_setor_censitario, rtol=0, atol=0.051)
        and frame.income_record.notna().eq(frame.V0001.gt(0)).all()
    ):
        raise ValueError("Inconsistent IBGE and municipal counts or areas")
    frame["district"] = frame.name_district.map(
        lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    )
    return frame


DICTIONARY = {
    "id": "Inside Airbnb listing ID (text)",
    "tract_status": "matched, outside, boundary or ambiguous",
    "tract": "IBGE CD_SETOR (text), unique interior only",
    "tract_near": "Within 150 m of assigned tract edge",
    "tract_crosses": "Over 1% of tract in each of at least two municipal districts",
    "district_disagrees": "IBGE parent differs from point's municipal district by normalized name",
    "population_km2": "V0001 residents per km² of whole tract",
    "private_units_km2": "V0003 private dwellings per km² of whole tract",
    "occupied_share": "V0007 / V0003 where private stock > 0",
    "residents_per_occupied": "V0005 mean residents in occupied private dwellings if V0007 > 0",
    "head_income_brl": "V06004 mean monthly nominal BRL of earning responsible persons in occupied permanent private dwellings",
    "income_status": "reported, no_record, missing_count, missing_mean or unmatched",
    "district_population_km2": "Summed V0001 / summed km² in corresponding IBGE district",
    "district_private_units_km2": "Summed V0003 / summed km² in corresponding IBGE district",
}


def _sources(cache):
    city = "https://creativecommons.org/licenses/by-sa/4.0/"
    federal = "https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/lei/l14129.htm#art29"
    credit = "Prefeitura de São Paulo / SMUL / Geoinfo"
    records = [
        (
            "listings.csv.gz",
            sp_base.LISTINGS,
            "Inside Airbnb / Housing Justice Data Lab",
            "https://creativecommons.org/licenses/by/4.0/",
            "2026-12-02",
        ),
        ("distritos.geojson", sp_base.DISTRICTS, credit, city, "2026-11-16"),
        ("densidade.geojson", WFS, credit + " / IBGE", city, "2022"),
    ]
    for theme in PINS:
        file = f"2022_tracts_{theme}_v1.0.0.parquet"
        records.append((file, IPEA + file, "IBGE via Ipea censobr v1.0.0", federal, "2022"))
    return [
        {
            "file": file,
            "url": url,
            "credit": source,
            "license": terms,
            "vintage": year,
            "sha256": sp_base.sha256(cache / file),
        }
        for file, url, source, terms, year in records
    ]


def build(cache, *, fetch=False):
    import shapely as sh

    rows = sp_base.load_base(cache)
    tracts = load_tracts(cache, fetch=fetch)
    parents = tracts.tract.str[:9]
    if (
        set(rows.district) != set(tracts.district)
        or parents.nunique() != 96
        or tracts.groupby(parents).district.nunique().max() != 1
    ):
        raise ValueError("District correspondence changed")
    districts = json.loads((cache / "distritos.geojson").read_bytes())
    shapes = [sh.geometry.shape(f["geometry"]) for f in districts["features"]]
    measures = indicators(tracts)
    measures["tract_crosses"] = crossings(tracts, shapes)
    measures["tract"] = tracts.tract
    measures["parent"] = tracts.district
    measures["head_income_brl"] = tracts.V06004
    measures["income_status"] = np.select(
        [tracts.income_record.isna(), tracts.V06001.isna(), tracts.V06004.isna()],
        ["no_record", "missing_count", "missing_mean"],
        default="reported",
    )
    totals = tracts.groupby("district")[["V0001", "V0003", "area_km2"]].sum()
    result = assign(rows, tracts).merge(measures, on="tract", how="left", validate="m:1")
    result = result.merge(rows[["id", "district", "near"]], on="id", validate="1:1")
    result["income_status"] = result.income_status.fillna("unmatched")
    result["district_disagrees"] = result.parent.astype("string").ne(result.district)
    result["district_population_km2"] = result.district.map(totals.V0001 / totals.area_km2)
    result["district_private_units_km2"] = result.district.map(totals.V0003 / totals.area_km2)
    audit = (
        pd.DataFrame(
            {
                "listings": 1,
                "matched": result.tract.notna(),
                "excluded": result.tract.isna(),
                "tract_near": result.tract_near,
                "district_near": result.near,
                "crosses": result.tract_crosses.astype("boolean"),
                "disagrees": result.district_disagrees,
                "share_null": result.occupied_share.isna(),
                "size_null": result.residents_per_occupied.isna(),
                "income_null": result.head_income_brl.isna(),
            }
        )
        .groupby(result.district)
        .sum()
    )
    sp_base.write_features(
        cache, "ibge", result[list(DICTIONARY)], rows.id, DICTIONARY, _sources(cache)
    )
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    print(build(args.cache, fetch=args.fetch).to_csv(), end="")
