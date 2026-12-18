"""Local São Paulo snapshot and price-independent supply measures."""
import argparse
import hashlib
import json
import math
import shutil
import tempfile
import urllib.request
from collections import defaultdict
from datetime import UTC, datetime
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from analysis import airbnb_sp as source

LISTINGS = "https://data.insideairbnb.com/brazil/sp/s%C3%A3o-paulo/2026-12-02/data/listings.csv.gz"
DISTRICTS = (
    "https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs?"
    "service=WFS&version=2.0.0&request=GetFeature&typeNames=geoportal:distrito_municipal"
    "&srsName=EPSG:31983&outputFormat=application%2Fjson"
)


def _private(cache):
    cache = cache.resolve()
    if cache.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep the cache outside the checkout")
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    if cache.stat().st_mode & 0o077:
        raise ValueError("Use a private cache directory (chmod 700)")


def acquire(cache, filename, url, validate, *, fetch=False):
    """Return validate(path) on every use. Publish only verified downloads."""
    _private(cache)
    if Path(filename).name != filename or not url.startswith("https://"):
        raise ValueError("Expected a filename and HTTPS URL")
    path = cache / filename
    if path.exists() or not fetch:
        return validate(path)
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        staged = Path(temp) / filename
        with urllib.request.urlopen(url, timeout=120) as response, staged.open("wb") as out:
            if not response.url.startswith("https://"):
                raise ValueError("Insecure redirect")
            shutil.copyfileobj(response, out)
        result = validate(staged)
        staged.replace(path)
        return result


def load_base(cache, *, fetch=False):
    rows = acquire(cache, "listings.csv.gz", LISTINGS, source.load_listings, fetch=fetch)
    districts = acquire(cache, "distritos.geojson", DISTRICTS, source.load_districts, fetch=fetch)
    rows["cents"] = pd.array(rows.price.map(source.parse_price), dtype="Int64")
    lat = pd.to_numeric(rows.latitude)
    lon = pd.to_numeric(rows.longitude)
    rows[["x_m", "y_m"]] = [source.project(y, x) for y, x in zip(lat, lon, strict=True)]
    rows[["assignment", "district_code", "district", "near"]] = pd.DataFrame(
        source.assign(y, x, districts) for y, x in zip(lat, lon, strict=True)
    )
    if not (
        len(rows) == rows.id.nunique() == 46621
        and rows.cents.gt(0).sum() == 44492
        and rows.price.eq("").sum() == rows.cents.isna().sum() == 2129
        and rows.assignment.eq("matched").all()
        and rows.district_code.nunique() == 96
        and rows.near.sum() == 10877
        and rows.scrape_id.eq("20261202011417").all()
    ):
        raise ValueError("Unexpected December São Paulo snapshot")
    return rows


RADII = (250, 500, 1000)


def _neighbors(x, y):
    # A 1 km disk fits in the surrounding 5 x 5 block of 500 m cells.
    cells = defaultdict(list)
    for i, (east, north) in enumerate(zip(x, y, strict=True)):
        cells[(east // 500, north // 500)].append(i)
    for (a, b), members in cells.items():
        candidates = np.array([
            j for da, db in product(range(-2, 3), repeat=2)
            for j in cells.get((a + da, b + db), [])
        ])
        cx, cy = x[candidates], y[candidates]
        for i in members:
            d2 = (cx - x[i]) ** 2 + (cy - y[i]) ** 2
            keep = (candidates != i) & (d2 <= 1000**2)
            yield i, candidates[keep], d2[keep]


def competition(rows):
    if rows.empty or not rows.id.is_unique or rows.id.isna().any():
        raise ValueError("Expected unique listing IDs")
    x = rows.x_m.to_numpy(dtype=float)
    y = rows.y_m.to_numpy(dtype=float)
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError("Expected finite projected coordinates")
    hosts = pd.factorize(rows.host_id)[0]
    strata = pd.factorize(pd.MultiIndex.from_frame(rows[["room_type", "accommodates"]]))[0]
    records = []
    for i, peers, distance2 in _neighbors(x, y):
        if peers.size:
            nearest = math.sqrt(distance2.min())
        else:
            # Only isolated listings need a search beyond the largest radius.
            distances = np.hypot(x - x[i], y - y[i])
            distances[i] = np.inf
            nearest = distances.min() if len(rows) > 1 else np.nan
        record = {"id": rows.id.iat[i], "nearest_m": nearest}
        comparable = strata[peers] == strata[i]
        for r in RADII:
            area = math.pi * (r / 1000) ** 2
            inside = distance2 <= r*r
            count = np.count_nonzero(inside)
            similar = np.count_nonzero(inside & comparable)
            sizes = np.bincount(hosts[peers[inside]])
            record[f"count_{r}"] = count
            record[f"density_{r}"] = count / area
            record[f"comparable_count_{r}"] = similar
            record[f"comparable_density_{r}"] = similar / area
            record[f"host_hhi_{r}"] = sizes @ sizes / count**2 if count else np.nan
        records.append(record)
    return pd.DataFrame(records)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _check(frame, ids, dictionary):
    if not frame.columns.is_unique or set(frame.columns) != set(dictionary):
        raise ValueError("Feature dictionary mismatch")
    if (
        frame.empty or not frame.id.is_unique or len(frame) != len(ids)
        or set(frame.id) != set(ids)
        or not all(isinstance(key, str) and key.isdecimal() for key in frame.id)
    ):
        raise ValueError("Expected exactly one row per listing ID")


def _paths(cache, name):
    _private(cache)
    if not name.isidentifier() or name == "listings":
        raise ValueError("Invalid layer name")
    return cache / f"{name}.csv.gz", cache / f"{name}.manifest.json"


def write_features(cache, name, frame, ids, dictionary, sources):
    data, manifest = _paths(cache, name)
    _check(frame, ids, dictionary)
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        staged = Path(temp) / data.name
        frame.to_csv(staged, index=False, compression={"method": "gzip", "mtime": 0})
        metadata = {
            "layer": name, "snapshot": "2026-12-02", "crs": "EPSG:31983",
            "built_utc": datetime.now(UTC).isoformat(),
            "rows": len(frame), "columns": list(frame.columns), "dictionary": dictionary,
            "sources": sources, "sha256": sha256(staged),
        }
        sidecar = Path(temp) / manifest.name
        sidecar.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
        staged.replace(data)
        sidecar.replace(manifest)


def read_features(cache, name, ids):
    """Read text losslessly. Convert numeric fields explicitly after validation."""
    data, manifest = _paths(cache, name)
    meta = json.loads(manifest.read_bytes())
    if (
        meta["layer"] != name or meta["snapshot"] != "2026-12-02"
        or meta["crs"] != "EPSG:31983" or sha256(data) != meta["sha256"]
    ):
        raise ValueError("Feature manifest or hash mismatch")
    frame = pd.read_csv(data, dtype="string", keep_default_na=False)
    if list(frame.columns) != meta["columns"] or len(frame) != meta["rows"]:
        raise ValueError("Feature schema mismatch")
    _check(frame, ids, meta["dictionary"])
    return frame


def base_sources(cache):
    return [
        {"file": filename, "sha256": sha256(cache / filename), "url": url,
         "credit": credit, "license": license_url, "vintage": vintage}
        for filename, url, credit, license_url, vintage in [
            ("listings.csv.gz", LISTINGS, "Inside Airbnb / Housing Justice Data Lab",
             "https://creativecommons.org/licenses/by/4.0/", "2026-12-02"),
            ("distritos.geojson", DISTRICTS, "Prefeitura de São Paulo / SMUL / Geoinfo",
             "https://creativecommons.org/licenses/by-sa/4.0/", "2026-11-16"),
        ]
    ]


def build(cache, *, fetch=False):
    rows = load_base(cache, fetch=fetch)
    sources = base_sources(cache)
    base = {key: f"Inside Airbnb {key} (source text)" for key in source.FIELDS}
    base.update({
        "cents": "Advertised BRL centavos/night, blank if unavailable",
        "x_m": "EPSG:31983 easting (m)", "y_m": "EPSG:31983 northing (m)",
        "assignment": "GeoSampa assignment status", "district_code": "Municipal code (text)",
        "district": "Municipal district name", "near": "Within 150 m of a district edge (True/False)",
    })
    write_features(cache, "base", rows, rows.id, base, sources)
    dictionary = {"id": base["id"], "nearest_m": "Nearest other listing (m), blank if alone"}
    for r in RADII:
        for prefix, scope in [("", "All"), ("comparable_", "Same room type and capacity")]:
            description = f"{scope} other listings within {r} m inclusive"
            dictionary[f"{prefix}count_{r}"] = description
            dictionary[f"{prefix}density_{r}"] = description + " per km² of full disk"
        dictionary[f"host_hhi_{r}"] = (
            f"Sum of squared host shares of all other listings within {r} m, blank if none"
        )
    write_features(cache, "competition", competition(rows), rows.id, dictionary, sources)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true", help="Download missing pinned inputs")
    args = parser.parse_args()
    snapshot = build(args.cache, fetch=args.fetch)
    print(f"{len(snapshot)} listings, {snapshot.cents.count()} positive prices, "
          f"{snapshot.cents.isna().sum()} blanks, {snapshot.district_code.nunique()} districts, "
          f"{snapshot.near.sum()} near boundaries")
