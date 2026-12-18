"""Offline São Paulo property inventory and current advertised prices."""

import argparse
import json
from pathlib import Path

import pandas as pd

from analysis import airbnb_sp, sp_base

SCORES = tuple(
    "review_scores_" + name
    for name in (
        "rating",
        "accuracy",
        "cleanliness",
        "checkin",
        "communication",
        "location",
        "value",
    )
)
COUNTS = ("number_of_reviews", "number_of_reviews_ltm", "number_of_reviews_l30d")
AMENITIES = {
    "amenity_wifi": "Wifi",
    "amenity_kitchen": "Kitchen",
    "amenity_ac": "Air conditioning",
    "amenity_elevator": "Elevator",
    "amenity_workspace": "Dedicated workspace",
    "amenity_self_checkin": "Self check-in",
    "amenity_washer": "Washer",
}
FLAGS = ("host_is_superhost", "host_identity_verified")
NUMERIC = (
    "bedrooms",
    "bathrooms",
    "beds",
    "minimum_nights",
    "maximum_nights",
    "host_listings_count",
    "reviews_per_month",
    *COUNTS,
    *SCORES,
)
RAW = ("id", "price", "bathrooms_text", "property_type", "amenities", *FLAGS, *NUMERIC)


def _properties(rows):
    for field in ("accommodates", *NUMERIC):
        if field in rows:
            rows[field] = pd.to_numeric(rows[field].replace("", pd.NA)).astype(
                "Float64"
            )
    for field in FLAGS:
        if field in rows:
            rows[field] = rows[field].map({"t": True, "f": False}).astype("boolean")

    text = rows.pop("bathrooms_text").str.lower().str.strip()
    counts = text.str.extract(
        r"^(\d+(?:\.\d+)?) (?:shared |private )?baths?$", expand=False
    )
    counts = counts.mask(text.eq("no bathroom"), "0")
    counts = counts.mask(text.str.fullmatch(r"(?:shared |private )?half-bath"), "0.5")
    rows["bathrooms"] = rows.bathrooms.fillna(counts.astype("Float64"))

    items = rows.pop("amenities").map(lambda s: set(json.loads(s)) if s else None)
    rows["amenity_count"] = items.map(len, na_action="ignore").astype("Int64")
    for field, label in AMENITIES.items():
        rows[field] = items.map(
            lambda values, label=label: label in values, na_action="ignore"
        ).astype("boolean")


def assemble(raw, enriched):
    """Return inventory in raw listing order."""
    if set(raw.id) != set(enriched.id) or not all(
        isinstance(key, str) and key.isdecimal() for key in raw.id
    ):
        raise ValueError("Expected identical decimal text IDs")
    rows = raw.merge(enriched, on="id", validate="one_to_one", suffixes=("_raw", ""))
    cents = pd.Series(
        pd.array(rows.price_raw.map(airbnb_sp.parse_price), dtype="Int64")
    )
    if not (
        rows.price_raw.eq(rows.price).all()
        and rows.price.eq("").eq(cents.isna()).all()
        and rows.cents.eq(cents.astype("string").fillna("")).all()
    ):
        raise ValueError("Inconsistent prices")
    rows["cents"] = cents
    rows["is_current"] = rows.source.eq("city scrape")
    rows["eligible"] = rows.is_current & rows.cents.gt(0).fillna(False)
    rows["unpriced_current"] = rows.is_current & rows.cents.isna()
    rows["target_brl"] = rows.cents.where(rows.eligible) / 100
    _properties(rows)
    return rows.drop(columns="price_raw").replace("", pd.NA)


GROUPS = {
    "audit": (
        "id",
        "source",
        "scrape_id",
        "last_scraped",
        "calendar_last_scraped",
        "is_current",
        "eligible",
        "unpriced_current",
    ),
    "price": ("price", "cents", "target_brl"),
    "host": (
        "host_id",
        "host_listings_count",
        "host_is_superhost",
        "host_identity_verified",
    ),
    "property": (
        "room_type",
        "property_type",
        "accommodates",
        "bedrooms",
        "bathrooms",
        "beds",
        "minimum_nights",
        "maximum_nights",
        "amenity_count",
        *AMENITIES,
    ),
    "reviews": (*COUNTS, "reviews_per_month", *SCORES),
    "location": (
        "latitude",
        "longitude",
        "x_m",
        "y_m",
        "assignment",
        "near",
        "district",
        "district_code",
        "neighbourhood_cleansed",
        "neighbourhood_group_cleansed",
        "tract_status",
        "tract",
        "tract_near",
        "tract_crosses",
        "district_disagrees",
        "population_km2",
        "private_units_km2",
        "occupied_share",
        "residents_per_occupied",
        "head_income_brl",
        "income_status",
        "district_population_km2",
        "district_private_units_km2",
        "metro_m",
        "rail_m",
        "station_m",
        "hospital_m",
    ),
    "snapshot_peers": (
        "nearest_m",
        *(
            f"{metric}_{radius}"
            for radius in sp_base.RADII
            for metric in (
                "count",
                "density",
                "comparable_count",
                "comparable_density",
                "host_hhi",
            )
        ),
    ),
}


def load_properties(cache: Path):
    """Read the documented private snapshot without regenerating any layers."""
    path = cache / "listings.csv.gz"
    airbnb_sp.verified(path, airbnb_sp.LISTINGS_SHA)
    raw = pd.read_csv(path, usecols=RAW, dtype="string", keep_default_na=False)
    if sp_base.sha256(cache / "enriched.csv.gz") != (
        "83a780a25ecd3198bda4862b0a74774ed7d360a5c3dbb7be8030205b9bab8a11"
    ):
        raise ValueError("Expected documented enriched gzip")
    layer = sp_base.read_features(cache, "enriched", raw.id)
    if not (
        layer.shape == (46621, 53)
        and layer.district_code.nunique() == 96
        and raw.price.map(airbnb_sp.parse_price).gt(0).sum() == 44492
        and layer.source.eq("city scrape").sum() == 45068
    ):
        raise ValueError("Unexpected São Paulo sample")
    return assemble(raw, layer)


def summary(rows):
    eligible = rows.loc[rows.eligible]
    return {
        "inventory": len(rows),
        "previous": int((~rows.is_current).sum()),
        "previous_positive": int((~rows.is_current & rows.cents.gt(0)).sum()),
        "current": int(rows.is_current.sum()),
        "unpriced_current": int(rows.unpriced_current.sum()),
        "eligible": len(eligible),
        "missing": rows.isna().sum().to_dict(),
        "missing_eligible": eligible.isna().sum().to_dict(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args(argv)
    print(json.dumps(summary(load_properties(args.cache)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
