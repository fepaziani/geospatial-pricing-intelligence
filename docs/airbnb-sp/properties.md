# Current São Paulo property sample

Use the [snapshot setup, credits and terms](README.md) and its pinned analysis
environment. The offline loader verifies both documented gzip hashes and the
enriched sidecar, checks 46,621 raw and enriched IDs, 53 enriched fields,
96 districts and 44,492 positive prices before joining by decimal text ID.
A differently compressed rebuild needs verification before changing the pin.
The CLI writes aggregate JSON to stdout. No cache files change.

```sh
export SP_CACHE="$HOME/.local/share/service-pricing-portfolio/sp-2026-12-02"
python -m analysis.sp_properties "$SP_CACHE"
SP_PROPERTIES_CACHE="$SP_CACHE" python -m unittest discover -s tests -p test_sp_properties.py
```

Without SP_PROPERTIES_CACHE the private case skips. For synthetic tests
use `from test_sp_properties import fixture` under unittest discovery.
`assemble(*fixture())` exercises a reduced schema with shuffled IDs.

```python
import os
from pathlib import Path
from analysis.sp_properties import GROUPS, load_properties

rows = load_properties(Path(os.environ["SP_CACHE"]))
supply = rows.loc[rows.is_current]
sample = rows.loc[rows.eligible]
X = sample.loc[:, list(GROUPS["property"])]
y = sample.target_brl
```

On December 2, 2026, excluding 1,553 previous listings (320 positive)
leaves 45,068 city scrape listings in raw order. Keep 896
`unpriced_current` rows for supply. Only the remaining 44,172 have
`target_brl`, a positive advertised nightly price in reais. The price group
also retains raw price and nullable integer cents for auditing all rows.

Use GROUPS for explicit selection. Keep audit IDs and flags, prices and
host_id outside predictors. The host group includes listing count, identity
verification and superhost status. Reviews include counts, scores and
monthly rate. Location and snapshot_peers retain [text fields](dictionary.md)
with blanks converted to missing. Convert x_m and y_m to numeric for spatial
work (EPSG:31983). Rebuild peers inside each training fold. Snapshot peers
include previous and held-out listings. Store any downstream row files in
separate private task directories outside Git.

Property fields cover types, capacity, bedrooms, beds, bathrooms, minimum
and maximum nights, distinct amenity count and exact advertised labels
(see AMENITIES). Empty lists count as zero, blank input stays unknown.
Numeric baths take precedence. Explicit counts, half-baths and “No bathroom”
supply fallback values. Unnumbered shared or dedicated descriptions stay
unknown. Instant booking was entirely blank and omitted. No imputation,
category fitting or filtering on feature completeness occurs here.

| Missing field | Inventory | Eligible |
|---|---:|---:|
| Bedrooms | 266 | 175 |
| Beds | 373 | 355 |
| Bathrooms | 179 | 92 |
| Overall rating | 5,830 | 5,351 |
| Each component score and monthly rate | 5,857 | 5,366 |

See CLI keys `missing` and `missing_eligible` for every column.
