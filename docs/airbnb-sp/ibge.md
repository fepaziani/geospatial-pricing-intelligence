# São Paulo census context

**Use district densities for a first comparison.** Of 46,621 approximate
listing locations on 2 December 2026, only 96 matched points are farther
than 150 m from their census tract boundary. Tract measures describe the
vicinity of a reported point. Assigning a resident's income or a household
type to a listing from these figures would be an ecological error.

## Reproduce locally

Follow [base setup](base.md) first. The [census manifest](ibge-sources.md)
covers the definitive 2022 release, files, rights, checks and changes.
Use a separate analysis environment with the project dependencies.
We used Python 3.13.5, pandas 3.1.2, PyArrow 26.0.1 and Shapely 2.2.0.
PyArrow reads Parquet and Shapely performs metric geometry operations.
Neither requires a change to the dashboard environment.

```sh
umask 077
export SP_CACHE=/tmp/sp-8c8a9041
export SP_IBGE_CACHE="$SP_CACHE"
# For a new base cache only, add --fetch to the next command once.
python -m analysis.sp_ibge "$SP_CACHE" > "$SP_CACHE/ibge_audit.csv"
diff -u docs/airbnb-sp/ibge-districts.csv "$SP_CACHE/ibge_audit.csv"
python -m unittest discover -s tests -p test_sp_ibge.py -v
ruff check analysis/sp_ibge.py tests/test_sp_ibge.py
```

Rebuilding offline took about 13 seconds. The snapshot tests require
SP_IBGE_CACHE and the base build. They rewrite the ibge layer, so use
one writer. Geometry tests require Shapely. Other fixtures work with
base dependencies. On changed hashes stop and recover the pinned inputs.
Read the private ibge.csv.gz and ibge.manifest.json through the base API.

```python
from analysis.sp_base import load_base, read_features
rows = load_base(cache)  # pathlib.Path
context = read_features(cache, "ibge", rows.id)
joined = rows.merge(context, on="id", validate="1:1")
```

All layer fields read as text. Keep id and tract as text, parse blank
measures as missing and map True/False strings explicitly. The module's
DICTIONARY and the sidecar describe every field.

## Measures and gaps

Census totals for São Paulo are 11,451,999 residents and 4,996,529
dwellings across 1,521.202 km². Density uses the published whole area
including sparsely settled land and water. Large tracts can dilute density.
The four-year gap allows for substantial changes in stock and population.

| Tract field | Definition | Missing listings |
|---|---|---:|
| population_km2 | All residents V0001 / area_km2 | 1 |
| private_units_km2 | All private dwellings V0003 / area_km2 | 1 |
| occupied_share | Occupied private V0007 / V0003, fraction | 473 |
| residents_per_occupied | Published V0005 for occupied private dwellings | 560 |
| head_income_brl | V06004 nominal monthly mean BRL of earning responsible persons in occupied permanent private dwellings | 1,030 |

Private stock includes 4,992,162 units of which 4,316,336 were occupied.
It excludes 4,367 collective dwellings. The occupancy share includes
improvised private units and its complement includes occasional use.
It cannot measure short-term rental availability. In 407 tracts V0003
is zero and in 443 V0007 is zero. Leave the corresponding share or mean
blank. Using V0001 for household size would include collective residents.

**Household income remains unavailable at this resolution in the verified
tables.** The [basic questionnaire](https://anda.ibge.gov.br/np_download/censo2022/questionario_basico_completo_CD2022_atualizado_20220906.pdf#page=5)
asks the responsible person about income. V06004 excludes other members
and people without income. Treat it as a local socioeconomic proxy only.
V06001 counts responsible persons, a different universe from the earners,
so it cannot weight an exact district mean. No income rollup, inflation
adjustment, unverified vulnerability index or sample estimate is used.

| income_status | Tracts | Listings |
|---|---:|---:|
| reported | 26,672 | 45,591 |
| no_record (zero residents) | 412 | 553 |
| missing_count (V06001 and V06004 absent) | 212 | 471 |
| missing_mean (only V06004 absent of the pair) | 5 | 5 |
| unmatched | — | 1 |

[IBGE confidentiality guidance](https://agenciadenoticias.ibge.gov.br/media/com_mediaibge/arquivos/0b3f95b42688832ce81891a89f5b7a88.pdf#page=13)
describes withholding most variables in tracts with fewer than five
permanent private dwellings. [Ipea's conversion](https://github.com/ipea/censobr_prep_data/blob/main/R/census_tracts_2022.R)
collapses X and other missing markers. These counts measure missingness.
The exact suppressed subset is unknown. Preserve blanks and never reverse
suppression or substitute zero. [Molina's review of poverty mapping](https://www.statistics.gov.hk/wsc/IPS080-P3-S.pdf)
explains how small-area estimation depends on auxiliary data, model
assumptions and uncertainty assessment. These are direct census summaries.
No small-area model has been fitted.

## Geography and sensitivity

Following the point and polygon examples in the [GeoPandas spatial join
gallery](https://geopandas.org/en/stable/gallery/spatial_joins.html) and
[open PostGIS workshop](https://postgis.net/workshops/postgis-intro/joins.html),
query intersections in EPSG:31983. Require a single intersecting polygon
and strict interior. Keep ambiguous overlaps, exact boundaries and outside
points unassigned. No centroid, snapping, nearest fallback or interpolation.

* **Districts** matched all 46,621 IDs in 96 municipal districts. Group
  census totals by their IBGE parent, checked by nine-digit code prefix
  and normalized uppercase, accent-free name. All 96 names correspond
  one-to-one. Select the corresponding totals by the municipal point
  assignment. Both district_population_km2 and district_private_units_km2
  divide summed counts by summed IBGE area and have zero blanks. The
  denominators follow census geography even where district lines differ.
* **Tracts** matched 46,620 IDs in 6,493 tracts across all 96 districts.
  Zero ambiguous or boundary-only matches. One Vila Sônia point lies
  3.49 m outside the mesh and keeps district fields only. The
  [96-district audit](ibge-districts.csv) counts listings grouped by
  municipal district. Excluded counts are also the null counts for each
  tract density. Share, size and income nulls include exclusions.
* **Crossings** use polygon intersections. Any positive area in multiple
  municipal districts flags 2,581 tracts covering 6,871 listings. To
  reduce sensitivity to narrow slivers, tract_crosses requires over 1%
  of tract area in each of at least two districts. That flags 1,661
  tracts and 5,597 listings. For 243 points the IBGE parent differs from
  the municipal assignment, including 236 in flagged tracts. Keep both
  diagnostics. Never split a population count by area.
* **Displacement** can change the tract for almost every listing.
  At the [approximate 150 m scale](https://insideairbnb.com/data-assumptions/),
  46,524 matches are within range of their tract boundary, versus 10,877
  listings near municipal district edges. A 150 m disk intersects a
  median of 9 tracts (95th percentile 22, maximum 41), with multiple
  candidates for 46,521 IDs. Exposure to an edge can include an outer
  boundary. The 96 interior matches have median population density 420
  versus 10,032 residents/km² near edges. Dropping exposed points would
  severely change the population under study.

To repeat the extra crossing and disk diagnostics with the same cache and
rows as above, use the actual polygons including holes.

```python
import json
import numpy as np
import shapely as sh
from analysis.sp_ibge import crossings, load_tracts

tracts = load_tracts(cache)
districts = json.loads((cache / "distritos.geojson").read_bytes())
shapes = [sh.geometry.shape(f["geometry"]) for f in districts["features"]]
for cutoff in (0, 0.01):
    mask = crossings(tracts, shapes, cutoff)
    print(mask.sum(), context.tract.isin(tracts.tract[mask]).sum())
i, _ = sh.STRtree(tracts.geometry).query(
    sh.points(rows.x_m, rows.y_m), predicate="dwithin", distance=150
)
counts = np.bincount(i, minlength=len(rows))
print(np.quantile(counts, [0.5, 0.95, 1]), (counts >= 2).sum())
```
