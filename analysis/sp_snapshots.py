"""Private, dated São Paulo inventories."""

import argparse
from pathlib import Path

import pandas as pd

from analysis import airbnb_sp, sp_base, sp_properties

# Catalog date -> scrape ID, observed collection bounds, compressed SHA-256
SNAPSHOTS = {
    "2026-06-14": (
        "20260614072545",
        "2026-06-14",
        "2026-06-16",
        "bcac253acef155de0fed15f4c565a294ff9558a040f8dedffc3467dc77de18fe",
    ),
    "2026-09-14": (
        "20260914164121",
        "2026-09-16",
        "2026-09-19",
        "37890e60aef92a54744ae6bb499568f428b75ed45b64fb8daae2cbaa9546c94b",
    ),
    "2026-12-02": (
        "20261202011417",
        "2026-12-02",
        "2026-12-03",
        airbnb_sp.LISTINGS_SHA,
    ),
}


def normalize(rows, snapshot):
    scrape, first, last, _ = SNAPSHOTS[snapshot]
    if not (rows.scrape_id.eq(scrape) & rows.last_scraped.between(first, last)).all():
        raise ValueError("Unexpected collection dates or scrape ID")
    if rows.id.duplicated().any():
        raise ValueError("Duplicate listing within snapshot")
    layer = rows[list(airbnb_sp.FIELDS)].copy()
    layer["snapshot"] = snapshot
    layer[["x_m", "y_m"]] = [
        airbnb_sp.project(float(lat), float(lon))
        for lat, lon in zip(layer.latitude, layer.longitude, strict=True)
    ]
    layer["cents"] = layer.price.map(
        lambda price: str(airbnb_sp.parse_price(price)) if price else ""
    )
    return sp_properties.assemble(rows[list(sp_properties.RAW)], layer)


def load_snapshot(cache: Path, snapshot: str, *, fetch=False):
    def validate(path):
        airbnb_sp.verified(path, SNAPSHOTS[snapshot][3])
        rows = pd.read_csv(
            path,
            dtype="string",
            keep_default_na=False,
            usecols=set(airbnb_sp.FIELDS).union(sp_properties.RAW),
        )
        return normalize(rows, snapshot)

    url = sp_base.LISTINGS.replace("2026-12-02", snapshot)
    filename = "listings.csv.gz" if snapshot == "2026-12-02" else f"{snapshot}.gz"
    return sp_base.acquire(cache, filename, url, validate, fetch=fetch)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args(argv)
    rows = pd.concat(
        [load_snapshot(args.cache, date, fetch=args.fetch) for date in SNAPSHOTS],
        ignore_index=True,
    )
    rows.to_parquet(args.cache / "snapshots.parquet", index=False, compression="zstd")


if __name__ == "__main__":
    main()
