"""Build the local December 2026 São Paulo analytical snapshot."""

import argparse
import json
from pathlib import Path

import pandas as pd

from analysis import sp_base, sp_ibge, sp_urban


def combine(base, competition, ibge, urban):
    if base.empty or not all(
        isinstance(key, str) and key.isdecimal() for key in base.id
    ):
        raise ValueError("Expected decimal text listing IDs")
    result = base
    for layer in (competition, ibge, urban):
        if len(layer) != len(base) or set(layer.id) != set(base.id):
            raise ValueError("Listing IDs changed")
        result = result.merge(layer, on="id", validate="1:1", suffixes=(False, False))
    return result


def build(cache):
    """Revalidate raw pins and regenerate each layer offline before joining."""
    ids = sp_base.build(cache).id
    sp_ibge.build(cache)
    sp_urban.build(cache)
    frames = []
    dictionary = {}
    sources = {}
    for name in ("base", "competition", "ibge", "urban"):
        frames.append(sp_base.read_features(cache, name, ids))
        meta = json.loads((cache / f"{name}.manifest.json").read_bytes())
        dictionary.update(meta["dictionary"])
        for source in meta["sources"]:
            if sources.setdefault(source["file"], source) != source:
                raise ValueError("Conflicting source metadata")
    result = combine(*frames)
    sp_base.write_features(
        cache, "enriched", result, ids, dictionary, list(sources.values())
    )
    return sp_base.read_features(cache, "enriched", ids)


def district_samples(rows):
    keys = ["district_code", "district"]
    groups = rows.groupby(keys)
    result = groups.agg(listings=("id", "size"), hosts=("host_id", "nunique"))
    result["priced"] = groups.cents.agg(lambda x: x.ne("").sum())
    result["near"] = groups.near.agg(lambda x: x.eq("True").sum())
    result["previous"] = groups.source.agg(lambda x: x.eq("previous scrape").sum())
    missing = rows.eq("").groupby([rows.district_code, rows.district]).sum()
    return result.join(missing.loc[:, missing.any()].add_prefix("missing_"))


def current_supply(rows):
    """Sensitivity only. Exclude previous scrapes as both centers and peers."""
    fields = ["id", "x_m", "y_m", "host_id", "room_type", "accommodates"]
    return sp_base.competition(rows.loc[rows.source.eq("city scrape"), fields])


def coverage(rows):
    missing = rows.eq("").sum()
    return pd.DataFrame(
        {"present": len(rows) - missing, "missing": missing}
    ).rename_axis("feature")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    cache = parser.parse_args(argv).cache
    rows = build(cache)
    coverage(rows).to_csv(cache / "coverage.csv")
    district_samples(rows).to_csv(cache / "district-samples.csv")
    data = cache / "enriched.csv.gz"
    print(
        f"{len(rows)} rows, {len(rows.columns)} columns, {sp_base.sha256(data)}  {data}"
    )


if __name__ == "__main__":
    main()
