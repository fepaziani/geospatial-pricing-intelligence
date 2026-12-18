# ITBI geographic enrichment — local reproduction

The detailed geographic result tables and map images are not redistributed.

## Fields and availability

* The private file contains only eligible records. See the [source field
  guide](README.md#field-guide). Use payment_month plus source_row to
  rejoin one-to-one. Keep sql and registry plus registration for leakage
  checks and grouping. block, fiscal_parts, geo_status, district_disagrees
  and radius_m document linkage or uncertainty. Treat keys as text where
  supplied. Use transaction_date for instrument timing. Payment month is
  a reporting field. Check availability of use_code, standard_code, acc,
  land_m2, frontage_m, ideal_fraction and area_m2 before predictive use.
  The IPTU exercise can postdate the instrument.
* district_code is the unpadded GeoSampa text code. district is the
  normalized uppercase label. The [96 pinned districts](../airbnb-sp/analysis.md)
  have a 16 November 2026 update, including a late Itaquera–São Miguel
  revision. Compare [Censo 2022](../airbnb-sp/ibge-sources.md) parents
  by normalized name after checking 96 distinct parents and the same name
  set. Municipal and IBGE codes belong to separate namespaces.
  district_population_km2 and district_private_units_km2 divide IBGE
  parent totals by summed census km². All matched rows have these measures.
* Of 27,301 verified census tracts, assign tract (15-digit text) using
  the same full-containment rule. Only 79,019 matched rows qualify, all
  agreeing on district by parent name. Their median amount is R$490,000
  versus R$451,976 among 134,882 without tract. Avoid complete-case
  selection. population_km2 and private_units_km2 are tract densities.
  occupied_share is occupied over private dwellings (78,873 observed),
  residents_per_occupied is the census mean (78,860) and head_income_brl
  is nominal monthly mean income of earning responsible persons (78,750).
  Retain missing values. These describe areas, never individual buyers.
* x_m and y_m are the midpoint of the bounding box over all fiscal parts,
  possibly outside the block. radius_m is half the diagonal. Conditional
  on the correct fiscal geometry it bounds the error in straight-line
  nearest-site distance from using this midpoint. Across matched rows
  the 95th percentile is 397 m and maximum 1,399 m. metro_m, rail_m,
  station_m (combined) and hospital_m use [Sprint 5 sites](../airbnb-sp/urban.md)
  with operating layers only, excluding project points. Metro vintage
  2 December 2026, rail 15 January 2026, hospital 19 November 2026.
  All four are complete for matches. Complex centers and municipal
  inventories omit entrance, route and cross-border effects.
* Geography and site measures are retrospective context. They can
  postdate transactions. Require as-of evidence or explicit retrospective
  scenarios for future predictor use. declared_brl, price_cents and
  brl_per_built_m2 are outcomes or transformations. All district file
  statistics (volume, properties as distinct SQL count, value, rate and
  spatial diagnostics) are **descriptive only**. Keep them out of predictors.
  Any future sales-based features require training-only historical data.

## Private handoff and reproduction

Use the same private directory across worktrees. The staging path is
`/var/tmp/itbi-7b0ec8c2`. Final ops should persist the verified inputs and
outputs under the existing private project data directory outside Git,
then change the environment variable. Keep the [three workbooks and ITBI
snapshot](README.md), both itbi_geo files, and all files listed under
inputs in itbi_geo.manifest.json. Ignore the truncated probe quadra.geojson.
All data remain local. ITBI redistribution rights are unresolved.
Credit Prefeitura de São Paulo / Fazenda, GeoSampa / SMUL / Geoinfo,
STM / Metrô, STM / CPTM, SMS / SES and IBGE via censobr.
[GeoSampa terms and attribution](../airbnb-sp/layers.md) apply separately
to adapted geography ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)).

Snapshot SHA-256 for transfer verification:

```text
970fe83fa15d06e42af115e48c7ab32a6aa6f2f407c5011002cd9c25a449cb7e  itbi.parquet
144f6c8999228b24e3b2f8deacf6116d56c438f39a8126fb35c56dad09e44c6c  itbi.manifest.json
302accd67d5f01df2d86d5d2331a81c259cb06a5a02a2b61adf8a96eda95a1b9  itbi_geo.parquet
9bf357b73b02631a7b9cc33c9d6da43d7a7e85bc86f28c28e68383554db2287e  itbi_geo.manifest.json
```

Use Python 3.12 and requirements-analysis.txt. Keep one writer. Read
selectively without regenerating the ITBI data. The loader checks the
output digest, input ITBI pin, dimensions and selected columns.

```python
import os
from pathlib import Path
from analysis import sp_itbi_geo

cache = Path(os.environ["ITBI_CACHE"])
rows = sp_itbi_geo.load(cache, columns=[
    "payment_month", "source_row", "sql", "registry", "registration",
    "geo_status", "district_code", "area_m2", "declared_brl"
])
```

Offline rebuild, map comparison and checks, each snapshot test in its
own process. Use a writable temporary directory outside the checkout.
Never run combined opt-in discovery on the low-memory host.

```sh
set -e
umask 077
export ITBI_CACHE=/var/tmp/itbi-7b0ec8c2 TMPDIR=/var/tmp
export OPENBLAS_NUM_THREADS=1 MALLOC_ARENA_MAX=2
python -m analysis.sp_itbi_geo "$ITBI_CACHE"
out="$(mktemp -d)"
python -m analysis.sp_itbi_maps "$ITBI_CACHE" "$out"
printf "Private map outputs: %s\n" "$out"
export ITBI_GEO_CACHE="$ITBI_CACHE"
unset ITBI_CACHE
for case_name in reject_incomplete fiscal_parts eligible_join individual_rates private_publication district_outputs; do
    python -m unittest discover -s tests -p test_sp_itbi_geo.py -k "$case_name"
done
unset ITBI_GEO_CACHE
python -m unittest discover -s tests
```

The enrichment reads 17 source columns including decision in 25,000-row
batches. GeoJSON decoding keeps page text and expands one feature at a
time. The census loader sorts offsets before hashing to preserve the
Sprint 5 content pin. Block and tract intersections use a spatial index
once per layer. sp_enrich.combine checks one-to-one block features before
a many-to-one left join to sales. The private result has 218,192 rows
and 37 columns. Maps use five columns only.

Provenance for recovery: the district, census and three operating-site
files were copied from the pinned Sprint 5 cache. See the input manifest,
[base](../airbnb-sp/base.md), [census](../airbnb-sp/ibge.md) and
[urban](../airbnb-sp/urban.md) for names and source links. Fiscal pages
quadra-{start}.geojson were obtained on 15 December 2026 with this
request, replacing START with 0, 25000 and 50000 in order.

```text
https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=geoportal:quadra_fiscal&srsName=EPSG:31983&outputFormat=application%2Fjson&sortBy=cd_identificador_original_quadra_fiscal&count=25000&startIndex=START
```

Verify complete pages and canonical hashes in sp_itbi_geo.PAGES
(consecutive sorted-key JSON feature encodings excluding request-specific
id). Live layers can rotate. Stop on changed inputs, invalid schema,
incomplete data or failed checks. Recover pinned bytes. No automatic
retry, at most two retries for transient failures. No silent repinning.
