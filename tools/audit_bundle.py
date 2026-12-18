"""Inspect only the pinned, trusted local bundle; print structure, never values."""

import hashlib
import io
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import Pipeline

PIN = "419074a09c857c578363e1e34357ea6c82c51fb0a602c00f5c5ce9ec1d024db0"
PATH = Path.home() / ".local/share/service-pricing-portfolio/models/sp-aca03/frozen/bundle.joblib"
KEYS = {"reference", "models", "radii", "districts", "pooled", "minimum", "lock", "n_cal"}


def audit():
    payload = PATH.read_bytes()
    if hashlib.sha256(payload).hexdigest() != PIN:
        raise ValueError("Unexpected SHA-256; refusing to deserialize")
    bundle = joblib.load(io.BytesIO(payload))
    if type(bundle) is not dict or set(bundle) != KEYS:
        raise ValueError("Unexpected bundle schema")
    if set(bundle["models"]) != {"baseline", "winner"}:
        raise ValueError("Unexpected model names")
    if set(bundle["lock"]) != {"seed", "baseline", "winner", "scores"}:
        raise ValueError("Unexpected lock schema")
    districts = bundle["districts"]
    if not isinstance(districts, pd.DataFrame) or set(districts.columns) != {"size", "mean"}:
        raise ValueError("Unexpected district diagnostic schema")
    if len(districts) > 96 or not districts.index.is_unique:
        raise ValueError("Unexpected diagnostic district count")
    fields = bundle["reference"]
    from analysis.sp_model import LOCATION, PROPERTY
    if set(fields) != set(PROPERTY + LOCATION):
        raise ValueError("Unexpected feature names")

    report = {
        "sha256_verified": True,
        "bundle_bytes": len(payload),
        "top_level_keys": sorted(bundle),
        "features": sorted(fields),
        "district_summary_shape": list(districts.shape),
        "models": {},
        "limitations": "Structural check only; no proof against memorization or clearance of rights.",
    }
    for name, model in bundle["models"].items():
        if type(model) is not Pipeline or len(model.steps) != 2:
            raise ValueError("Unexpected pipeline")
        prep, target = (step for _, step in model.steps)
        if type(prep) is not ColumnTransformer or type(target) is not TransformedTargetRegressor:
            raise ValueError("Unexpected model components")
        reg = target.regressor_
        if type(reg) is not HistGradientBoostingRegressor:
            raise ValueError("Unexpected estimator")
        arrays = {
            key: list(value.shape)
            for key, value in vars(reg).items()
            if isinstance(value, np.ndarray)
        }
        report["models"][name] = {
            "pipeline": type(model).__name__,
            "preprocessor": type(prep).__name__,
            "regressor": type(reg).__name__,
            "iterations": int(reg.n_iter_),
            "direct_regressor_array_shapes": arrays,
        }
    return report


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
