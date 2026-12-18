"""Local, non-price inputs for the Airbnb estimator."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pandas as pd

BUNDLE_SHA256 = "419074a09c857c578363e1e34357ea6c82c51fb0a602c00f5c5ce9ec1d024db0"


def default_bundle() -> Path:
    return (
        Path.home()
        / ".local/share/service-pricing-portfolio/models/sp-aca03/frozen/bundle.joblib"
    )


def verified_bundle(path: Path) -> BytesIO:
    """Hash the exact bytes that will be deserialized; fail closed on mismatch."""
    payload = path.read_bytes()
    if sha256(payload).hexdigest() != BUNDLE_SHA256:
        raise ValueError("Unexpected model bundle SHA-256")
    return BytesIO(payload)


PROPERTY_NAMES = {
    "rental unit": "apartamento",
    "apartment": "apartamento (categoria alternativa)",
    "condo": "unidade em condomínio",
    "home": "casa",
    "house": "casa (categoria alternativa)",
    "loft": "loft",
    "serviced apartment": "apartamento com serviços",
    "guest suite": "suíte de hóspedes",
    "guesthouse": "casa de hóspedes",
    "townhouse": "sobrado",
    "cottage": "casa de campo",
    "villa": "vila",
    "bungalow": "bangalô",
    "chalet": "chalé",
    "cabin": "cabana",
    "hotel": "hotel",
    "boutique hotel": "hotel boutique",
    "hostel": "hostel",
    "bed and breakfast": "pousada",
    "tiny home": "minicasa",
    "place": "acomodação",
}


def property_label(value: str) -> str:
    """Translate common categories without changing the original model value."""
    for prefix, label in (
        ("Entire ", "Imóvel inteiro"),
        ("Private room in ", "Quarto privativo"),
        ("Shared room in ", "Quarto compartilhado"),
        ("Room in ", "Quarto"),
    ):
        if value.startswith(prefix):
            kind = value.removeprefix(prefix).lower()
            if kind in PROPERTY_NAMES:
                return f"{label} · {PROPERTY_NAMES[kind]}"
            return f"{label} · {kind}"
    return (PROPERTY_NAMES[value.lower()].capitalize() if value.lower() in PROPERTY_NAMES
            else f"Outra categoria · {value}")


def district_point(rows, district: str) -> tuple[float, float]:
    """Choose an observed point near the coordinate-wise median of current supply."""
    local = rows.loc[
        rows.is_current & rows.neighbourhood_cleansed.eq(district),
        ["latitude", "longitude"],
    ].apply(pd.to_numeric, errors="coerce")
    local = local.loc[
        local.latitude.between(-24.1, -23.1) & local.longitude.between(-47, -46.2)
    ]
    if local.empty:
        raise ValueError("No valid current coordinates for district")
    # A coordinate-wise median is robust to outliers but may fall outside
    # the district. Return an actual observed pair, with deterministic ties.
    center = local.median()
    distance = (local.latitude - center.latitude) ** 2 + (
        (local.longitude - center.longitude) * 0.916
    ) ** 2
    ranked = local.assign(distance=distance).sort_values(
        ["distance", "latitude", "longitude"]
    )
    point = ranked.iloc[0]
    return float(point.latitude), float(point.longitude)
