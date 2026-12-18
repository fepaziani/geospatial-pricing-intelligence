"""Single-listing inference for the frozen São Paulo B pipeline."""

from collections.abc import Mapping
from math import isfinite
from pathlib import Path
from typing import Any, BinaryIO

import pandas as pd

from analysis import airbnb_sp, sp_model, sp_properties, sp_validation


def _validate(listing: Mapping[str, Any]) -> None:
    if not isinstance(listing, Mapping):
        raise TypeError("Expected a listing mapping")
    unknown = set(listing).difference(
        sp_model.PROPERTY, {"latitude", "longitude", "district"}
    )
    if unknown:
        raise ValueError(f"Unexpected fields {unknown}")
    for key in ("district", "property_type", "room_type"):
        value = listing.get(key)
        if not isinstance(value, str) or not value.strip() or value != value.strip():
            raise ValueError(f"Expected nonempty trimmed text for {key}")
    if listing["room_type"] not in airbnb_sp.ROOMS:
        raise ValueError("Unknown room_type")
    for key, low, high in (("latitude", -24.1, -23.1), ("longitude", -47.0, -46.2)):
        value = listing.get(key)
        if not isinstance(value, (int, float)) or not low <= value <= high:
            raise ValueError(f"Expected São Paulo {key} between {low} and {high}")
    for key in sp_model.PROPERTY:
        value = listing.get(key)
        if key in sp_model.CATEGORICAL or (value is None and key != "accommodates"):
            continue
        if key in sp_properties.AMENITIES:
            if not isinstance(value, bool):
                raise ValueError(f"Expected boolean for {key}")
            continue
        minimum = int(key in ("accommodates", "minimum_nights", "maximum_nights"))
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or value < minimum
            or not isfinite(value)
            or (key != "bathrooms" and not float(value).is_integer())
        ):
            raise ValueError(f"Invalid {key}")
    if (
        listing.get("minimum_nights") is not None
        and listing.get("maximum_nights") is not None
        and listing["minimum_nights"] > listing["maximum_nights"]
    ):
        raise ValueError("maximum_nights must cover minimum_nights")


class Predictor:
    """Load a trusted local validation bundle once per instance."""

    def __init__(self, path: str | Path | BinaryIO):
        import joblib

        self._bundle = joblib.load(path)

    def predict(self, listing: Mapping[str, Any]) -> dict[str, Any]:
        _validate(listing)
        row = {name: listing.get(name) for name in sp_model.PROPERTY}
        row["neighbourhood_cleansed"] = listing["district"]
        row["x_m"], row["y_m"] = airbnb_sp.project(
            listing["latitude"], listing["longitude"]
        )
        result = sp_validation.predict(self._bundle, pd.DataFrame([row]))
        return {
            **result.iloc[0].to_dict(),
            "level": 0.9,
            "district": listing["district"],
        }
