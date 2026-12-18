"""Straight-line access to mapped São Paulo facilities."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

from analysis import airbnb_sp, sp_base


def complexes(stations):
    """Average distinct mapped positions at each reviewed interchange."""
    groups = defaultdict(set)
    for name, x, y in stations:
        key = name.replace(" ", "").removesuffix("(LINHA9)")
        if key == "PAULISTA":
            key = "CONSOLAÇÃO"
        groups[key].add((x, y))
    centers = []
    for group in groups.values():
        xs, ys = zip(*group, strict=True)
        centers.append((mean(xs), mean(ys)))
    return centers


def access(rows, metro, rail, hospitals):
    """Distances in EPSG:31983 metres, missing for an empty candidate set."""
    result = rows[["id"]].copy()
    x, y = rows.x_m.to_numpy(), rows.y_m.to_numpy()
    for column, sites in (
        ("metro_m", complexes(metro)),
        ("rail_m", complexes(rail)),
        ("station_m", complexes(metro + rail)),
        ("hospital_m", hospitals),
    ):
        nearest = np.full(len(rows), np.inf)
        for east, north in sites:
            np.minimum(nearest, np.hypot(x - east, y - north), out=nearest)
        result[column] = nearest if sites else np.nan
    return result


# Six stations in the state's assisted-service announcement. GeoSampa
# still publishes their coordinates in the project layer (see urban.md).
LINE_6 = {
    "PERDIZES",
    "SESC POMPEIA",
    "ÁGUA BRANCA",
    "SANTA MARINA",
    "FREGUESIA DO Ó",
    "JOÃO PAULO I",
}
LAYERS = {
    "estacao_metro_projetada": (
        "2026-12-02",
        "fc334d90d314e58e8bf2c000fe6623611f146b644baec8d5461566504e31186e",
    ),
    "estacao_metro": (
        "2026-12-02",
        "903d9dd20fdb44e95bb3ec9c0f845f1ae37bd6146c3d0c4985eeec9edf30e5b6",
    ),
    "estacao_trem": (
        "2026-01-15",
        "18f9f96ff5dba410d96bc2f6354370442bd542886f68ccbf7aa7250ddde8ca46",
    ),
    "equipamento_saude_hospital": (
        "2026-11-19",
        "73dbdb297d7aebce016a6b378c8ecbae4f131f0d136eb02cb02f63ee2ebdee95",
    ),
}
CREDITS = {
    "estacao_metro_projetada": "STM / Metrô",
    "estacao_metro": "STM / Metrô",
    "estacao_trem": "STM / CPTM",
    "equipamento_saude_hospital": "SMS / SES",
}
FIELDS = {
    "id": "Inside Airbnb listing ID (text)",
    "metro_m": "Metres to nearest GeoSampa metro complex (including monorail and six Line 6 project points)",
    "rail_m": "Metres to nearest GeoSampa metropolitan train complex",
    "station_m": "Metres to nearest complex after combining metro (incl. six Line 6 project points) and train",
    "hospital_m": "Metres to nearest GeoSampa Hospital point within municipal inventory",
}


def load_sites(path):
    layer = path.stem
    data = json.loads(path.read_bytes())
    data.pop("timeStamp", None)
    features = data["features"]
    features.sort(key=lambda item: item["id"])
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(encoded).hexdigest() != LAYERS[layer][1]:
        raise ValueError(f"GeoSampa content changed for {layer}")
    if data["crs"]["properties"]["name"] != "urn:ogc:def:crs:EPSG::31983":
        raise ValueError("Expected projected GeoSampa coordinates")
    sites = []
    for item in features:
        x, y = item["geometry"]["coordinates"]
        if layer.startswith("estacao"):
            props = item["properties"]
            if layer == "estacao_metro_projetada":
                if (
                    props["nm_linha_metro_trem"] != "LARANJA"
                    or props["nm_estacao_metro_trem"] not in LINE_6
                ):
                    continue
            elif props["tx_situacao_metro_trem"] != "OPERANDO":
                raise ValueError("Unexpected station status")
            sites.append((props["nm_estacao_metro_trem"], x, y))
        else:
            sites.append((x, y))
    return sites


def coverage(rows, layer, stations, hospitals, locate):
    """Local inventories and completeness. Sites outside the city stay in access()."""
    data = rows[["district_code", "district", "id"]].merge(
        layer, on="id", how="left", validate="1:1"
    )
    data["complete"] = data[list(FIELDS)].notna().all(axis=1)
    report = (
        data.groupby(["district_code", "district"])
        .agg(
            listings=("id", "size"),
            complete=("complete", "sum"),
            station_measured=("station_m", "count"),
            hospital_measured=("hospital_m", "count"),
        )
        .reset_index()
    )
    for column, sites in (
        ("station_records", [(x, y) for _, x, y in stations]),
        ("station_sites", complexes(stations)),
        ("hospital_records", hospitals),
        ("hospital_sites", set(hospitals)),
    ):
        counts = Counter(locate(x, y) for x, y in sites)
        report[column] = report.district_code.map(counts.__getitem__)
    return report


def build(cache, *, fetch=False):
    sources = []
    sites = {}
    for layer, (vintage, _) in LAYERS.items():
        filename = layer + ".geojson"
        url = sp_base.DISTRICTS.replace("distrito_municipal", layer)
        sites[layer] = sp_base.acquire(cache, filename, url, load_sites, fetch=fetch)
        sources.append(
            {
                "file": filename,
                "url": url,
                "vintage": vintage,
                "sha256": sp_base.sha256(cache / filename),
                "credit": f"Prefeitura de São Paulo / GeoSampa, {CREDITS[layer]}",
                "license": "https://creativecommons.org/licenses/by-sa/4.0/",
            }
        )
    rows = sp_base.load_base(cache)
    sources.extend(sp_base.base_sources(cache))
    metro = sites["estacao_metro"] + sites["estacao_metro_projetada"]
    frame = access(
        rows,
        metro,
        sites["estacao_trem"],
        sites["equipamento_saude_hospital"],
    )
    sp_base.write_features(cache, "urban", frame, rows.id, FIELDS, sources)
    districts = airbnb_sp.load_districts(cache / "distritos.geojson")

    def locate(x, y):
        return next((d.code for d in districts if d.relation(x, y)[0]), None)

    report = coverage(
        rows,
        frame,
        metro + sites["estacao_trem"],
        sites["equipamento_saude_hospital"],
        locate,
    )
    report.to_csv(cache / "urban_districts.csv", index=False)
    return frame


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    build(args.cache, fetch=args.fetch)
