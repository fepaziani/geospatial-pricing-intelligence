# São Paulo enriched dictionary

One row per detailed listing. [Coverage](coverage.csv) gives exact counts
for every expanded name. All fields are complete unless indicated below.
All are UTF-8 strings on read, including decimal identifiers. Empty means
missing, zero is observed, flags are True/False. Convert only measures.
The [manifest](manifest.csv) identifies each vintage and provider.

## Listings and assignment

[Inside Airbnb, December 2 snapshot](source.md), collected December 2–3,
2026. Retain the following for joins and audits. IDs and collection details
can identify hosts or the collection process and should stay out of predictors.

| Field | Meaning and units |
|---|---|
| id | Listing key, decimal text. 40,553 keys exceed 2⁵³. |
| host_id | Platform host account key for grouping. Ownership can span accounts. |
| scrape_id | Collection batch identifier. |
| last_scraped, calendar_last_scraped | Listing and calendar collection days (ISO dates). |
| source | city scrape or previous scrape. The latter can be stale. |
| price, cents | Advertised nightly local price in source text and parsed BRL centavos. Both blank on 2,129 rows. Target only. Never feed either version or its availability to predictors. |

Candidate listing attributes are **room_type** (platform category) and
**accommodates** (guest capacity, integer people). These define comparables
but omit differences in quality and booking terms. Verify both as of scoring.

The following spatial fields use those listings and the November 16, 2026
GeoSampa district layer. Approximate points can move across borders. Use
coordinates and labels only under spatial holdouts. Treat assignment and
edge flags as diagnostics. Avoid duplicate geographic encodings.

| Field | Meaning and units |
|---|---|
| latitude, longitude | Original WGS84 decimal degrees as text, approximate location. |
| x_m, y_m | SIRGAS 2000 / UTM 23S easting and northing in metres (EPSG:31983). |
| neighbourhood_cleansed, neighbourhood_group_cleansed | Publisher spatial labels at neighborhood and group level, respectively. |
| assignment | District relation, matched for every unique interior here. |
| district_code, district | GeoSampa district code (text) and name at point. |
| near | Within 150 m inclusive of any district edge, including city boundary. |

## Other supply

[December 2026 snapshot](base.md), same approximate points. **nearest_m**
is Euclidean distance in metres to the nearest other ID at any distance
(blank for a singleton). The following suffix R takes 250, 500 and 1000
in metres. Use inclusive full disks across districts with self excluded.
Include colocated, same-host, unpriced and previous-scrape records.
These describe contemporaneous visible inventory. Held-out supply would
leak the validation population. Recompute every measure inside each split.

| Field | Meaning and units |
|---|---|
| count_R, comparable_count_R | Other listings, all and exact room_type plus accommodates matches respectively. |
| density_R, comparable_density_R | Corresponding counts per km² of disk, including area outside the city. Deterministic rescalings. |
| host_hhi_R | Sum of squared host shares of all peers (unitless, up to 1), undefined without peers. Missing on 639, 196, 53 rows in ascending radius order. |

## Census

[IBGE definitive 2022 sectors](ibge.md), Ipea v1.0.0 and projected
GeoSampa geometry. Compare against 2026 districts. These describe areas
four years earlier. Use only vintages available by prediction time and
check spatial transfer. Keep codes, flags and status for audit. Geography
and missingness can proxy social conditions. Never infer guest or host
income from an area average.

| Field | Meaning, units and blanks |
|---|---|
| tract_status | Point relation (matched, outside, boundary, ambiguous). One outside. |
| tract | 15-digit CD_SETOR, unique strict interior only. |
| tract_near | Within 150 m inclusive of assigned sector edge, including holes. |
| tract_crosses | More than 1% of sector area in each of at least two municipal districts. |
| district_disagrees | Normalized IBGE parent name differs from municipal point district. |
| population_km2, private_units_km2 | V0001 residents and V0003 private dwellings respectively per km² of entire tract. All six fields from tract through private_units_km2 blank for the outside point. |
| occupied_share | V0007 occupied private / V0003 private dwellings (fraction), blank for unmatched or no private stock (473). |
| residents_per_occupied | V0005 people per occupied private dwelling where V0007 positive. 560 blanks including unmatched. |
| head_income_brl | V06004 mean monthly nominal BRL among earning responsible persons in occupied permanent private dwellings. 1,030 blanks. |
| income_status | reported, no_record (absent income row), missing_count (V06001 absent), missing_mean (V06004 absent despite count), unmatched. Suppression cannot be separated reliably. |
| district_population_km2, district_private_units_km2 | As above in residents or private dwellings per km², dividing **sums** over the corresponding IBGE parent, mapped by municipal district name even without a tract. |

## Access

[GeoSampa urban sites](urban.md), 2026 catalog revisions. All four fields
measure minimum straight-line metres in EPSG:31983. An empty site set
would yield blanks. Check opening dates and historical availability before
temporal use. These can proxy centrality. They measure neither journey
duration nor service quality.

| Field | Candidate sites and vintage |
|---|---|
| metro_m | December 2 metro including monorail and six assisted Line 6 project points. |
| rail_m | January 15 metropolitan train, including nearby external stations. |
| station_m | Both sets combined, interchanges regrouped before taking distances. Centers average distinct positions, so this can differ from the minimum of the two distances. |
| hospital_m | November 19 municipal Hospital inventory, distinct point locations. Outside-city omissions possible. |
