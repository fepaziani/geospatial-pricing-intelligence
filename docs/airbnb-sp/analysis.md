# São Paulo advertised nightly prices, December 2026

The snapshot supports descriptive comparisons for **Itaim Bibi, República, Moema and Tatuapé** in four exact room-type and guest-capacity strata shared by those four districts. **Capão Redondo and Itaquera** lack enough priced listings per stratum for the primary comparison. The citywide median asking price is **BRL 350/night**. Listed prices do not establish what guests paid, occupancy, revenue, or all-in charges.

## Inputs and reproduction

- **Listings.** Inside Airbnb. (2026). *São Paulo, Brazil, detailed Airbnb listings, 2 December 2026* [Data set]. Housing Justice Data Lab. The fresh download matches the 32,417,763-byte gzip and SHA-256 in the source manifest. Both temporary directories were mode 700 and both gzip copies mode 600. Gzip integrity passed. Analytic changes include integer-cent parsing, aggregation and point assignment. [Source and refetch commands](source.md) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Districts.** Prefeitura do Município de São Paulo / SMUL / Geoinfo, GeoSampa Distrito, catalog UUID `51f75eab-6d90-451e-9f80-c21c1ac72630`. The WFS response timestamp is 2026-12-15T00:16:55.827Z. All 96 features carry a 2026-11-16 update date, consistent with the catalog revision after the recorded 2026-10-27 Itaquera–São Miguel change. That identifies the live export vintage, without independently replaying the earlier geometry. The WFS advertised `geoportal:distrito_municipal`. DescribeFeatureType confirmed `cd_distrito_municipal` and `nm_distrito_municipal`. The 4,930,100-byte response declared EPSG:31983; all 96 polygon features and all six municipal map code/name pairs were verified. This analysis uses the original polygons and publishes aggregates. [Layer and license references](layers.md) · [Catalog](https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/51f75eab-6d90-451e-9f80-c21c1ac72630)

Use a private temporary directory as in the source manifest. Set `dir` to that same directory with the verified listings gzip and run from the repository root with pandas installed.

```sh
umask 077
wfs='https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs'
curl -fsSLG "$wfs" \
  --data 'service=WFS&version=2.0.0&request=DescribeFeatureType&typeNames=geoportal:distrito_municipal' \
  -o "$dir/schema.xml"
curl -fsSLG "$wfs" \
  --data 'service=WFS&version=2.0.0&request=GetFeature&typeNames=geoportal:distrito_municipal&srsName=EPSG:31983' \
  --data-urlencode 'outputFormat=application/json' -o "$dir/distritos.geojson"
sha256sum "$dir/schema.xml" "$dir/distritos.geojson"
gzip -t "$dir/listings.csv.gz"
python analysis/airbnb_sp.py "$dir/listings.csv.gz" "$dir/distritos.geojson" > "$dir/results-1.json"
python analysis/airbnb_sp.py "$dir/listings.csv.gz" "$dir/distritos.geojson" > "$dir/results-2.json"
cmp "$dir/results-1.json" "$dir/results-2.json"
sha256sum "$dir/results-1.json" "$dir/results-2.json"
ruff check
```

Original schema SHA-256 was `67e7ad40f95b89234ee60ba50e06a861e431a2ce982615519479fc7aa1be3e61`. Original boundary SHA-256 was `829225e0d7a198765e4f17f94dd9c36d3c68da6ba614bc3c026aa23dd7774665`. A fresh response can carry a new server timestamp. The script also accepts the pinned content hash `0aea7f1ae9e0038cc5073dea08295ceeb69b111ead3f9b50fa3ad9271bd14fc0`, computed after dropping only the top-level response timestamp, sorting the features by district code and serializing compact JSON with sorted object keys. Geometry, attributes, counts and CRS must still match.

The two runs on the original verified inputs and a third run with a fresh WFS response produced byte-identical JSON, SHA-256 `96bdbdb689f4aed46488a451495d818c7ccb7fa95c30a761b2eeacade05c7b1b`, with Python 3.13.5 and pandas 3.1.2. Ruff 0.17.7 passed. An independent local check used Python CSV, Decimal and inclusive quartiles for all neighborhood-room and district-room-capacity groups and used pyproj 3.8.0 and Shapely 2.2.0 for spatial verification. It reproduced the published counts, sums and quartiles, and every point's assignment and 150 m flag. The maximum projected-coordinate difference was 0.000007 m. The committed script requires pandas and the standard library.

## Listing and price reconciliation

The strict CSV read kept the selected 13 fields as strings and checked each against the source before deriving numeric or spatial columns. Listing IDs, host IDs, coordinate text, scrape ID and both day fields were retained losslessly in local processing. There were **46,621 rows and distinct listing IDs**, **0 duplicate ID rows**, **16,640 distinct hosts** and **40,553 listing IDs above 2⁵³**. Every field retained for the analysis was populated except `price`. IDs were decimal strings and both day fields contained 27,627 December 2 and 18,994 December 3 values under one scrape ID. Capacity was integral, with values 1–16 and 29. All four known room types appeared. Source labels covered 96 neighborhoods and 32 neighborhood groups, with zero blanks in either cleaned label.

Parse the formatted `price` directly to integer cents, interpret local currency as BRL/night and leave blanks missing. Exclude duplicate-ID rows and invalid listing IDs from price summaries if encountered. The 46,621 rows reconcile to **44,492 positive prices + 2,129 blanks**, with zero malformed, zero negative and zero zero prices. Median and quartiles use linear interpolation and one weight per listing. Exact-scope district comparisons require a recognized room type and positive integer capacity. There were no capacity or room exclusions.

| Scope | Rows | Priced | Q1 / median / Q3, BRL/night | Sum, cents |
| --- | ---: | ---: | --- | ---: |
| All | 46,621 | 44,492 | 260 / 350 / 459.42 | 2,006,342,741 |
| City scrape | 45,068 | 44,172 | 261.50 / 350 / 460 | 1,991,145,274 |
| Previous scrape | 1,553 | 320 | 159.6375 / 270 / 420 | 15,197,467 |
| Prices within inclusive P01–P99 | 43,609 | 43,609 | 263 / 350 / 455 | 1,727,976,386 |

The raw price sample includes 74 prices below BRL 50 and 59 at BRL 10,000 or more. The main analysis includes all positive prices. The tail check drops 441 below BRL 79 and 442 above BRL 2,150 and leaves the median unchanged.

The JSON `by_neighborhood_room` reports listing counts, priced counts, quartiles and exact cent sums by cleaned source neighborhood and room type. It has 239 observed groups. Of these, 121 have 20 or more prices, 63 have 5–19 and 55 have fewer than five. Counts reconcile to 46,621 rows and 44,492 prices across the groups. To avoid displaying very small cells' prices directly, suppress quartiles and individual group sums below five prices. The 116 prices in suppressed cells sum to 2,925,722 cents pooled, and the displayed group sums total 2,003,417,019 cents. Neither the report nor JSON contains listing or host identifiers or individual coordinates.

## Spatial validation

Transform WGS84 longitude/latitude to GeoSampa's SIRGAS 2000 / UTM 23S coordinates, using a null geographic datum transformation at this scale. The script validates finite geographic coordinates, then screens against a broad São Paulo bounding box (latitude −24.1 to −23.1 and longitude −47.0 to −46.2) before projection. Check polygon interiors, edge hits and boundary proximity against the full layer before filtering to the six districts. A unique polygon interior permits assignment. Exact edge hits (within 1 μm computational tolerance) and multiple interiors remain ambiguous. Points without an interior or edge remain unmatched. The independent topology check found 96 individually valid polygons but imperfect coverage, with about 21 m² of overlap and 1,518 internal holes in the union totaling about 423 m². The analysis uses the exported topology without repair.

**46,621 matched**, covering all 96 districts. Invalid, outside-screen, unmatched, exact-edge and multiple-interior counts were all **zero**. All matched rows had source neighborhood labels, with **zero disagreements** after case and accent normalization. Label agreement measures consistency with the supplied approximate positions. It cannot verify true addresses because Inside Airbnb derives labels spatially as well. There were **10,877 near-boundary points (23.3%)** within 150 m of any district or municipal boundary. The JSON gives the coordinate-text precision distribution, ranging from one to 15 decimal places. Trailing zero omission and displacement mean text precision alone cannot establish positional accuracy. The 150 m screen is a sensitivity analysis based on the publisher's approximate displacement description. [Inside Airbnb data assumptions](https://insideairbnb.com/data-assumptions/)

| Official district | Code | Assigned | Near ≤150 m | Label disagreements | Priced | Cent sum | Largest exact stratum, priced |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Itaim Bibi | 35 | 4,921 | 1,313 | 0 | 4,755 | 257,533,876 | 2,360 |
| República | 66 | 4,028 | 1,133 | 0 | 3,807 | 140,125,628 | 2,113 |
| Moema | 32 | 3,050 | 610 | 0 | 2,939 | 142,606,259 | 1,631 |
| Capão Redondo | 19 | 13 | 3 | 0 | 13 | 385,295 | 3 |
| Tatuapé | 80 | 553 | 19 | 0 | 536 | 25,979,319 | 333 |
| Itaquera | 37 | 66 | 8 | 0 | 64 | 3,501,240 | 15 |

## Matched district comparisons

Match on exact room type and capacity, and require **20 priced listings per district in a stratum** for the primary descriptive comparison. With 20 prices each quartile is supported by roughly five observations in its corresponding tail. This is a reporting threshold, with no claim of statistical power or independent observations. Counts from 5 to 19 are sparse descriptive results, and 10 is a relaxed sensitivity threshold. The JSON `matched_room_capacity` contains all 31 observed strata among the six districts, including a cell for each district, with counts and eligible summaries both before and after removing near-boundary points.

Each cell below shows the **median BRL/night (priced count)** for the primary comparisons. A dash indicates an insufficient count. Capão Redondo and Itaquera fall below 20 in every stratum, including all ten below. Shared and hotel rooms have no primary comparison.

| Room type | Guests | Itaim Bibi | República | Moema | Capão Redondo | Tatuapé | Itaquera |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Entire home/apt | 1 | 400 (23) | 126 (57) | — | — | — | — |
| Entire home/apt | 2 | 440 (2,360) | 287 (2,113) | 380 (1,631) | — | 368 (333) | — |
| Entire home/apt | 3 | 447.60 (720) | 295 (635) | 409 (431) | — | 415 (63) | — |
| Entire home/apt | 4 | 529.225 (948) | 302.50 (535) | 444.50 (570) | — | 449 (53) | — |
| Entire home/apt | 5 | 682.50 (102) | 305.25 (132) | 569.50 (48) | — | — | — |
| Entire home/apt | 6 | 863 (82) | 379.50 (71) | 790.25 (40) | — | — | — |
| Private room | 1 | 159.07 (152) | 133.33 (57) | 135.40 (34) | — | — | — |
| Private room | 2 | 240 (213) | 183.20 (126) | 329.50 (68) | — | 328 (29) | — |
| Private room | 3 | 230.32 (34) | 220 (30) | — | — | — | — |
| Private room | 4 | 458 (30) | — | 459 (57) | — | — | — |

Removing points within 150 m leaves eight of the ten strata with at least two eligible districts. The two lost are entire homes for one guest (Itaim Bibi drops to 17) and private rooms for three guests (República drops to 19). Among two-guest entire homes, the four eligible medians keep their order at 462, 387, 368 and 279.25 BRL for Itaim Bibi, Moema, Tatuapé and República. The two-guest private-room median for Moema changes from 329.50 to 401.25 BRL, based on 68 and 52 prices respectively. For four-guest entire homes, the Tatuapé and Moema medians tie at 450 BRL in the interior sample.

At the relaxed threshold of 10 prices, Itaquera appears in two exploratory comparisons. Two-guest entire homes have a median of 196 BRL (15 prices), or 188 BRL after excluding near-boundary points (14 prices). Two-guest private rooms have a median of 121 BRL (13 prices), with only eight prices in the interior. Capão Redondo still has no supported stratum. Although Itaim Bibi meets 20 for seven-guest entire homes, no other district does in that stratum.

## Coverage and interpretation

The December snapshot spans two scrape days and includes 1,553 previous-scrape rows whose carried-forward provenance limits recency. Price missingness differs sharply by source (896/45,068 from the city scrape and 1,233/1,553 from previous scrapes). The observed listings are Airbnb inventory visible to this collection process, with hosts contributing multiple listings and districts represented unevenly. Source labels covering all 96 districts establish geographic presence, while district and room-capacity cells range from empty to thousands of listings. The snapshot cannot establish seasonality, trend, representativeness of a district's accommodation stock, or an effect of district on price. Exact capacity and room type leave differences in property quality, location within districts, amenities, booking terms and host mix. Local preservation of IDs and scrape fields enables later host-grouped and temporal checks if additional verified snapshots are acquired.
