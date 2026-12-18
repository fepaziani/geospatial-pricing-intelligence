"""Profile the pinned Inside Airbnb and GeoSampa São Paulo snapshots."""
import argparse
import csv
import gzip
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from itertools import pairwise
from pathlib import Path

import pandas as pd

LISTINGS_SHA = "a8beca02282486a4294acc3412903de80de92b48489567636bdc009860c9705d"
DISTRICTS_SHA = "829225e0d7a198765e4f17f94dd9c36d3c68da6ba614bc3c026aa23dd7774665"
DISTRICT_CONTENT_SHA = "0aea7f1ae9e0038cc5073dea08295ceeb69b111ead3f9b50fa3ad9271bd14fc0"
FIELDS = (
    "id", "host_id", "latitude", "longitude", "scrape_id", "last_scraped",
    "calendar_last_scraped", "neighbourhood_cleansed", "neighbourhood_group_cleansed",
    "room_type", "accommodates", "source", "price",
)
DISTRICTS = {
    "35": "Itaim Bibi", "66": "República", "32": "Moema",
    "19": "Capão Redondo", "80": "Tatuapé", "37": "Itaquera",
}
ROOMS = {"Entire home/apt", "Private room", "Shared room", "Hotel room"}
PRICE = re.compile(r"(-?)\$((?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\.[0-9]{2})")
UNCERTAINTY = 150
MIN_COMPARE = 20
MIN_SUMMARY = 5


def verified(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Input does not match the pinned SHA-256")


def load_listings(path):
    verified(path, LISTINGS_SHA)
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader)
        if len(header) != 90 or len(set(header)) != len(header):
            raise ValueError("Unexpected listings header")
        indices = [header.index(field) for field in FIELDS]
        records = []
        for cells in reader:
            if len(cells) != len(header):
                raise ValueError("Unexpected listing row width")
            records.append(tuple(cells[index] for index in indices))
    listings = pd.DataFrame(records, columns=FIELDS, dtype="string")
    if any(records[index] != row for index, row in enumerate(
        listings.itertuples(index=False, name=None)
    )):
        raise ValueError("Listing input fields changed during ingestion")
    return listings


def label_key(value):
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", value.casefold())
        if not unicodedata.combining(ch)
    ).strip()


def utc_dates(values):
    invalid = 0
    for value in values:
        try:
            invalid += date.fromisoformat(value).isoformat() != value
        except ValueError:
            invalid += bool(value)
    return invalid


def parse_price(value):
    match = PRICE.fullmatch(value)
    if match is None:
        return None
    sign, amount = match.groups()
    cents = int(amount.replace(",", "").replace(".", ""))
    return -cents if sign else cents


def project(latitude, longitude):
    """UTM 23S forward series through terms in A^6 on the GRS80 ellipsoid.

    Use the WGS84/SIRGAS 2000 null geographic transformation at this scale.
    """
    phi = math.radians(latitude)
    delta = math.radians(longitude + 45)
    a = 6378137
    f = 1 / 298.257222101
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    sin_phi, cos_phi = math.sin(phi), math.cos(phi)
    n = a / math.sqrt(1 - e2 * sin_phi**2)
    t = math.tan(phi)**2
    c = ep2 * cos_phi**2
    b = delta * cos_phi
    meridian = a * (
        (1 - e2/4 - 3*e2**2/64 - 5*e2**3/256) * phi
        - (3*e2/8 + 3*e2**2/32 + 45*e2**3/1024) * math.sin(2*phi)
        + (15*e2**2/256 + 45*e2**3/1024) * math.sin(4*phi)
        - 35*e2**3/3072 * math.sin(6*phi)
    )
    x = n * (b + (1-t+c)*b**3/6 + (5-18*t+t*t+72*c-58*ep2)*b**5/120)
    y = meridian + n * math.tan(phi) * (
        b*b/2 + (5-t+9*c+4*c*c)*b**4/24 + (61-58*t+t*t+600*c-330*ep2)*b**6/720
    )
    return 500_000 + 0.9996*x, 10_000_000 + 0.9996*y


class District:
    def __init__(self, feature):
        properties = feature["properties"]
        self.code = properties["cd_distrito_municipal"]
        self.name = properties["nm_distrito_municipal"]
        geometry = feature["geometry"]
        if geometry["type"] != "Polygon":
            raise ValueError("Expected the polygon schema of the pinned layer")
        vertices = [point for ring in geometry["coordinates"] for point in ring]
        xs, ys = zip(*vertices)
        self.bounds = min(xs), min(ys), max(xs), max(ys)
        self.edges = defaultdict(list)
        for ring in geometry["coordinates"]:
            if len(ring) < 4 or ring[0] != ring[-1]:
                raise ValueError("Unclosed or degenerate district ring")
            for (x1, y1), (x2, y2) in pairwise(ring):
                # The same band supports horizontal ray tests and the distance screen.
                start = math.floor((min(y1, y2) - UNCERTAINTY) / UNCERTAINTY)
                stop = math.floor((max(y1, y2) + UNCERTAINTY) / UNCERTAINTY)
                for band in range(start, stop + 1):
                    self.edges[band].append((x1, y1, x2, y2))

    def relation(self, x, y):
        left, bottom, right, top = self.bounds
        if not (left - UNCERTAINTY <= x <= right + UNCERTAINTY
                and bottom - UNCERTAINTY <= y <= top + UNCERTAINTY):
            return False, False, False
        inside = False
        min_squared = math.inf
        for x1, y1, x2, y2 in self.edges[math.floor(y / UNCERTAINTY)]:
            dx, dy = x2 - x1, y2 - y1
            if (y1 > y) != (y2 > y) and x < x1 + dx * (y - y1) / dy:
                inside = not inside
            if min(x1, x2) - UNCERTAINTY <= x <= max(x1, x2) + UNCERTAINTY:
                length_squared = dx*dx + dy*dy
                fraction = ((x-x1)*dx + (y-y1)*dy) / length_squared if length_squared else 0
                fraction = max(0, min(1, fraction))
                min_squared = min(min_squared, (x-x1-fraction*dx)**2 + (y-y1-fraction*dy)**2)
        edge = min_squared <= 1e-12
        return inside and not edge, edge, min_squared <= UNCERTAINTY**2


def load_districts(path):
    raw = path.read_bytes()
    data = json.loads(raw)
    if hashlib.sha256(raw).hexdigest() != DISTRICTS_SHA:
        # WFS generates a new response timestamp and can reorder features.
        content = {key: value for key, value in data.items() if key != "timeStamp"}
        content["features"] = sorted(
            data["features"], key=lambda feature: feature["properties"]["cd_distrito_municipal"],
        )
        encoded = json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
        if hashlib.sha256(encoded).hexdigest() != DISTRICT_CONTENT_SHA:
            raise ValueError("GeoSampa content has changed since the verified export")
    if data["crs"]["properties"]["name"] != "urn:ogc:def:crs:EPSG::31983":
        raise ValueError("Expected projected GeoSampa coordinates")
    districts = [District(feature) for feature in data["features"]]
    names = {district.code: label_key(district.name) for district in districts}
    if len(districts) != 96 or len(names) != 96 or len(set(names.values())) != 96:
        raise ValueError("Expected 96 distinct municipal districts")
    if any(names.get(code) != label_key(name) for code, name in DISTRICTS.items()):
        raise ValueError("Municipal district code/name mismatch")
    return districts


def assign(latitude, longitude, districts):
    if not (math.isfinite(latitude) and math.isfinite(longitude)
            and -90 <= latitude <= 90 and -180 <= longitude <= 180):
        return "invalid", "", "", False
    # Deliberately broad screen around São Paulo before the UTM transformation.
    if not (-24.1 <= latitude <= -23.1 and -47.0 <= longitude <= -46.2):
        return "outside_screen", "", "", False
    x, y = project(latitude, longitude)
    matches = []
    near = False
    edge = False
    for district in districts:
        inside, on_edge, nearby = district.relation(x, y)
        near |= nearby
        edge |= on_edge
        if inside:
            matches.append(district)
    if edge or len(matches) > 1:
        return ("boundary" if edge else "multiple"), "", "", near
    if not matches:
        return "unmatched", "", "", near
    match = matches[0]
    return "matched", match.code, match.name, near


def price_summary(rows, minimum=MIN_SUMMARY):
    prices = rows["cents"].dropna()
    result = {"rows": len(rows), "priced": len(prices), "sparse": len(prices) < MIN_COMPARE}
    if len(prices) >= minimum:
        quartiles = prices.quantile([0.25, 0.5, 0.75], interpolation="linear")
        result.update(
            sum_cents=int(prices.sum()),
            quartiles_brl=[round(float(value) / 100, 4) for value in quartiles],
        )
    return result


def grouped(rows, fields):
    return [
        dict(zip(fields, key, strict=True)) | price_summary(group)
        for key, group in rows.groupby(list(fields), sort=True)
    ]


def compare(rows):
    target = rows[rows["district_code"].isin(DISTRICTS) & rows["comparable"]]
    interior = target[~target["near"]]
    groups = dict(tuple(target.groupby(["room_type", "guests", "district_code"])))
    inside_groups = dict(tuple(interior.groupby(["room_type", "guests", "district_code"])))
    empty = target.iloc[:0]
    comparisons = []
    for room, guests in sorted({key[:2] for key in groups}):
        cells = {}
        for code, name in DISTRICTS.items():
            key = room, guests, code
            all_points = price_summary(groups.get(key, empty))
            far_points = price_summary(inside_groups.get(key, empty))
            cells[name] = {"assigned": all_points, "interior": far_points}
        comparisons.append({
            "room_type": room, "guests": int(guests), "districts": cells,
            "eligible_at_20": [
                name for name, cell in cells.items() if cell["assigned"]["priced"] >= MIN_COMPARE
            ],
            "interior_eligible_at_20": [
                name for name, cell in cells.items() if cell["interior"]["priced"] >= MIN_COMPARE
            ],
            "eligible_at_10": [
                name for name, cell in cells.items() if cell["assigned"]["priced"] >= 10
            ],
        })
    return comparisons


def analyze(rows, districts):
    duplicates = rows["id"].duplicated(keep=False)
    valid_ids = rows["id"].str.fullmatch(r"[0-9]+")
    valid_hosts = rows["host_id"].str.fullmatch(r"[0-9]+")
    parsed = [parse_price(value) for value in rows["price"]]
    positive = pd.array([value if value and value > 0 else None for value in parsed], dtype="Int64")
    unique = valid_ids & ~duplicates
    capacity = rows["accommodates"].str.fullmatch(r"[1-9][0-9]*")
    lat = pd.to_numeric(rows["latitude"], errors="coerce")
    lon = pd.to_numeric(rows["longitude"], errors="coerce")
    assigned = pd.DataFrame(
        (assign(y, x, districts) for y, x in zip(lat, lon, strict=True)),
        columns=["assignment", "district_code", "district", "near"], index=rows.index,
    )
    rows = rows.assign(
        cents=positive, guests=rows["accommodates"].where(capacity).astype("Int64"),
        comparable=capacity & rows["room_type"].isin(ROOMS),
    ).join(assigned)
    rows["disagrees"] = (
        rows["assignment"].eq("matched") & rows["neighbourhood_cleansed"].ne("")
        & rows["district"].map(label_key).ne(rows["neighbourhood_cleansed"].map(label_key))
    )
    eligible = rows[unique]
    priced = eligible["cents"].dropna()
    lower, upper = priced.quantile([0.01, 0.99])
    within = eligible["cents"].between(lower, upper).fillna(False)
    target = eligible[eligible["district_code"].isin(DISTRICTS)]
    neighborhood_room = grouped(eligible, ["neighbourhood_cleansed", "room_type"])
    reported_sum = sum(group.get("sum_cents", 0) for group in neighborhood_room)
    dates = ("last_scraped", "calendar_last_scraped")
    labels = ("neighbourhood_cleansed", "neighbourhood_group_cleansed")
    matched = eligible[eligible["assignment"].eq("matched")]
    return {
        "input_rows": len(rows),
        "missing": {field: int(rows[field].str.strip().eq("").sum()) for field in FIELDS},
        "identities": {
            "distinct_listings": int(rows.loc[valid_ids, "id"].nunique()),
            "duplicate_id_rows": int((duplicates & valid_ids).sum()),
            "invalid_listing_ids_including_blank": int((~valid_ids).sum()),
            "invalid_host_ids_including_blank": int((~valid_hosts).sum()),
            "distinct_hosts": int(rows.loc[valid_hosts, "host_id"].nunique()),
            "listing_ids_above_2_to_53": sum(int(value) > 2**53 for value in rows.loc[valid_ids, "id"]),
            "retained_fields_equal_to_source": True,
        },
        "dates": {field: dict(Counter(rows[field])) for field in ("scrape_id", *dates)},
        "invalid_nonblank_dates": {field: utc_dates(rows[field]) for field in dates},
        "capacity": dict(Counter(rows["accommodates"])),
        "invalid_capacity_including_blank": int((~capacity).sum()),
        "invalid_room_type_including_blank": int((~rows["room_type"].isin(ROOMS)).sum()),
        "labels": {
            field: int(rows.loc[rows[field].str.strip().ne(""), field].nunique()) for field in labels
        },
        "coordinate_precision_digits": {
            field: dict(Counter(rows[field].str.partition(".")[2].str.len().tolist()))
            for field in ("latitude", "longitude")
        },
        "price_reconciliation": {
            "positive": sum(value is not None and value > 0 for value in parsed),
            "blank": int(rows["price"].eq("").sum()),
            "malformed": sum(
                bool(raw) and value is None for raw, value in zip(rows["price"], parsed, strict=True)
            ),
            "zero": parsed.count(0),
            "negative": sum(value is not None and value < 0 for value in parsed),
        },
        "all": price_summary(eligible),
        "extremes": {
            "p01_p99_brl": [float(lower) / 100, float(upper) / 100],
            "below_p01": int((priced < lower).sum()),
            "above_p99": int((priced > upper).sum()),
            "below_brl_50": int((priced < 5000).sum()),
            "at_least_brl_10000": int((priced >= 1_000_000).sum()),
            "trimmed": price_summary(eligible[within]),
        },
        "by_source": grouped(eligible, ["source"]),
        "by_neighborhood_room": neighborhood_room,
        "neighborhood_room_reconciliation": {
            "rows": sum(group["rows"] for group in neighborhood_room),
            "priced": sum(group["priced"] for group in neighborhood_room),
            "published_sum_cents": reported_sum,
            "pooled_suppressed_sum_cents": int(priced.sum()) - reported_sum,
        },
        "spatial": {
            "states": {
                state: int(rows["assignment"].eq(state).sum())
                for state in ("invalid", "outside_screen", "unmatched", "boundary", "multiple", "matched")
            },
            "near_by_state": dict(Counter(rows.loc[rows["near"], "assignment"])),
            "distinct_assigned": int(matched["district_code"].nunique()),
            "matched_with_source_label": int(matched["neighbourhood_cleansed"].ne("").sum()),
            "label_disagreements": int(matched["disagrees"].sum()),
            "label_disagreements_interior": int((matched["disagrees"] & ~matched["near"]).sum()),
            "six_districts": {
                name: {
                    **price_summary(target[target["district_code"].eq(code)]),
                    "near": int((target["district_code"].eq(code) & target["near"]).sum()),
                    "label_disagreements": int((target["district_code"].eq(code) & target["disagrees"]).sum()),
                }
                for code, name in DISTRICTS.items()
            },
        },
        "matched_room_capacity": compare(eligible),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("listings", type=Path, help="Pinned Inside Airbnb CSV gzip")
    parser.add_argument("districts", type=Path, help="Pinned GeoSampa WFS GeoJSON")
    args = parser.parse_args()
    result = analyze(load_listings(args.listings), load_districts(args.districts))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
