# Estimate an advertised nightly price in São Paulo

Install with `python -m pip install -r requirements-model.txt -r requirements.txt`.
Use the same model environment and trusted local `bundle.joblib` produced by
[the June freeze](forward.md). Joblib loading can execute code. Keep the
bundle private and never accept an upload as the model.

Save this as `nightly.py` at the repository root.

```python
import os
import streamlit as st
from analysis.sp_predict import Predictor

@st.cache_resource
def load(path):
    return Predictor(path)

model = load(os.environ["SP_BUNDLE"])
guests = st.number_input("Guests", min_value=1, value=2)
quote = model.predict({
    "latitude": -23.56, "longitude": -46.65, "district": "Bela Vista",
    "property_type": "Entire rental unit", "room_type": "Entire home/apt",
    "accommodates": guests, "bedrooms": 1, "bathrooms": 1.5,
    "beds": 1, "minimum_nights": 2, "amenity_wifi": True,
})
st.metric("Advertised BRL per night", f"R$ {quote['point_brl']:.2f}")
st.write(f"Nominal {quote['level']:.0%} range in BRL "
         f"{quote['lower_brl']:.2f} to {quote['upper_brl']:.2f}")
st.json(quote)
```

From the same shell as the freeze, run

```sh
SP_BUNDLE="$run/frozen/bundle.joblib" OMP_NUM_THREADS=1 python -m streamlit run nightly.py
```

Change the path or clear the resource cache when replacing a bundle.
Outside Streamlit, construct one predictor and reuse it across calls.

## One mapping per call

Required fields use Python strings and numbers. Invalid fields and extra
keys raise `ValueError`. A non-mapping raises `TypeError`.

| Field | Value |
|---|---|
| latitude, longitude | Decimal degrees within −24.1 to −23.1 and −47.0 to −46.2 respectively. The training projection produces EPSG:31983 metres. |
| district | Exact Inside Airbnb `neighbourhood_cleansed` label. Supply this independently. The bounding box checks neither city membership nor agreement with the label. |
| room_type | Entire home/apt, Private room, Shared room or Hotel room |
| property_type | Original listing category. Use nonempty trimmed text for all labels. |
| accommodates | Positive whole guest count |

Optional fields may be omitted or set to `None` for fitted imputation.
All supplied numbers must be finite. Supply raw counts before transformation.

- `bedrooms`, `beds`, `amenity_count` accept nonnegative whole counts.
- `bathrooms` accepts nonnegative numbers including half baths.
- `minimum_nights` and `maximum_nights` accept positive whole counts in order.
- `amenity_wifi`, `amenity_kitchen`, `amenity_ac`, `amenity_elevator`,
  `amenity_workspace`, `amenity_self_checkin` and `amenity_washer` accept booleans.

## Returned dictionary

- `point_brl`, `lower_brl`, `upper_brl` are unrounded BRL per night.
  `level` is 0.90 nominal. Observed December coverage was 88.24% overall
  and varied by district.
- Add every signed `delta_<field>` to `base_brl` to recover the point.
  These BRL changes follow the frozen reference and B field order,
  including district, x_m and y_m. Order matters. They describe the model
  and do not measure causal effects.
- `district` echoes the label. `support` counts June development listings.
  `oof_mae_brl` estimates typical absolute error on held-out spatial folds.
  `source` is `district` for at least 30 listings. Both `sparse` (1–29)
  and `unseen` (zero, including misspellings) use pooled error. This
  diagnostic does not adjust the interval.
