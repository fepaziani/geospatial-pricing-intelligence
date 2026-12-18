# São Paulo station and hospital proximity

Use **station_m** for a broad measure of rail proximity. The median is 469 m.
A hard 500 m cutoff is sensitive to displacement for 35% of listings.
**hospital_m** measures proximity to a site in the municipal Hospital inventory.
Neither distance describes walking routes, opening hours, capacity or service quality.

## Rebuild and join

Follow [the base setup](base.md) first. Reuse the private cache containing
the verified exports. See [sources, versions and exclusions](urban-sources.md).

```sh
umask 077
export SP_CACHE=/tmp/sp-8c8a9041
python -m analysis.sp_urban "$SP_CACHE"
python -m unittest discover -s tests -p test_sp_urban.py
ruff check analysis/sp_urban.py tests/test_sp_urban.py
```

The default build is offline. Add `--fetch` to acquire missing urban WFS
files only. Changed content fails verification. Recover the pinned version or
review the new vintage and the interchange and service decisions before use.
The snapshot test rebuilds the layer when SP_CACHE is set. Run one writer
at a time. No optional audit packages are needed to build or test.

```python
import os
from pathlib import Path
import pandas as pd
from analysis import sp_base

cache = Path(os.environ["SP_CACHE"])
rows = sp_base.load_base(cache)
urban = sp_base.read_features(cache, "urban", rows.id)
for col in urban.columns.drop("id"):
    urban[col] = pd.to_numeric(urban[col].replace("", pd.NA))
joined = rows.merge(urban, on="id", validate="1:1")
```

`urban.csv.gz` and `urban.manifest.json` stay outside Git. Listing IDs are
decimal text. All 46,621 listings on 2026-12-02 have all four measures.
Distances are Euclidean metres in EPSG:31983. A missing measurement is
blank, zero means coincidence. Missing required files stop the build.
No prices enter these measures.

## Inventory and network checks

* **metro_m** includes monorails. The [July 2026 Metrô map](https://www.metro.sp.gov.br/wp-content/uploads/2026/07/mapa-da-rede.pdf)
  shows lines 1/2/3/4/5/6/15/17 with 23/14/18/11/17/6/11/8 stops.
  GeoSampa lists 103 operating records, including an exact duplicate
  Vila Mariana (IDs 33 and 50) and zero Line 6 records.
  The [state announcement](https://www.casacivil.sp.gov.br/sec_casa_civil/noticias/linha6estacoes)
  confirms assisted service at six stations. Use project points 1514–1519
  only, from Perdizes to João Paulo I, as location proxies. This gives
  108 distinct line stops matching the map and 98 metro complexes.
  [Line 17](https://www.metro.sp.gov.br/sua-viagem/linhas-estacoes/linha-17-ouro/)
  also illustrates why a mapped station need not imply full service.
* **rail_m** includes the entire GeoSampa metropolitan train extract.
  Lines 7/8/9/10/11/12/13 have 17/23/21/15/17/13/3 records, or 109
  line stops and 98 complexes. Counting named stops on the same map,
  including shared stops and the Amador Bueno extension, gives 110.
  Luiz Bortolosso (km 21, Line 8) is absent. Keep this gap explicit.
  Match short and sponsored names by line and location. The map is a
  reference for coverage, with no guarantee of December schedules.
* **station_m** combines 218 records into 186 complexes before measuring
  distance. Ignore spaces in names, group Santo Amaro across modes,
  combine Paulista with Consolação, keep the two Lapa stations separate.
  Use the arithmetic center of distinct coordinates per complex to avoid
  weighting repeated points. Brás spans about 439 m. The combined measure
  can differ from the smaller mode-specific distance. Compared with just
  operating records, the Line 6 supplement shortens 2,332 combined distances
  and lengthens 88 through the shifted Água Branca center (changes over
  1 mm). It changes 1,763 classifications at 500 m.
* **hospital_m** covers 104 records at 100 positions. The administrative
  split is 41 state, 39 municipal, 22 private and two federal. Four pairs
  share coordinates, including differently named CIES units. Repeated
  positions cannot change a minimum. The inventory includes day hospitals.
  Avoid interpreting it as a census of inpatient or emergency facilities.

[District counts](urban-districts.csv) reproduce the cache's
`urban_districts.csv`. Columns show listing totals, complete rows, nonblank
station and hospital measurements, raw records and distinct sites assigned
by point containment to the base districts. Centers are assigned separately
from input points, so local differences can reflect boundary shifts as well
as duplicates. In-city totals are 166 station records at 137 complexes and
104 hospital records at 100 positions. Forty districts have no station
center and 39 have no hospital point. Every district has complete distances
because searches cross district borders.

Retain all 49 external train complexes. Dropping outside candidates would
increase 232 rail distances by up to 7,147 m and 42 combined distances by
up to 2,512 m. Hospitals are city-only. Using the [base exterior estimate](base.md),
835 listings have hospital distance at least as large as distance to the
city edge. An omitted outside site could be closer. Reproduce by comparing
`joined.hospital_m >= edge` in the same listing order.

## Displacement and verification

| metres | median | P95 | maximum | ≤500 | sensitive at 500 | ≤1000 | sensitive at 1000 |
|---|---:|---:|---:|---:|---:|---:|---:|
|metro_m|477|2,389|32,554|24,631|15,458|36,317|3,061|
|rail_m|2,113|4,745|21,252|2,344|2,777|8,094|4,024|
|station_m|469|1,857|21,252|25,224|16,484|38,038|3,825|
|hospital_m|1,137|2,822|15,176|7,741|7,594|20,038|7,165|

For fixed sites, moving the listing by 150 m can change the nearest
distance by at most 150 m even if the nearest site changes. Count
`abs(distance - cutoff) <= 150` as potentially sensitive given
[Inside Airbnb's approximate displacement](https://insideairbnb.com/data-assumptions/).
These counts are conservative exposure estimates. Site errors are additional.

Independent check on every 499th listing from position zero (94 rows).
Transform original longitude and latitude using pyproj 3.8.0
`Transformer.from_crs(4326, 31983, always_xy=True)`. For each mode and
the union, collect unique raw positions including the six reference IDs.
For each position average all distinct positions within 440 m, then take
unique centers. This alternate spatial grouping recovers the reviewed
complexes on this snapshot only. Use unique raw hospital positions.
Exhaustively minimize Python `math.dist` for each row. Maximum absolute
difference across 376 comparisons was under 0.000007 m. The offline test
keeps only sample sums with a 1 cm tolerance and separate synthetic cases.

[Lisbon research](https://repositorio.ulisboa.pt/entities/publication/45cb16bb-a57f-4080-89c4-159487ca134a)
motivates examining proximity to rail in short-term rentals.
[Ipea's Acesso a Oportunidades](https://www.ipea.gov.br/acessooportunidades/dados/)
measures access to services including health by transport mode.
The [Ipea scenario examples](https://github.com/ipeaGIT/intro_access_book/blob/main/6_cenarios_transporte.qmd)
and [Pandana nearest POIs](https://udst.github.io/pandana/network.html)
illustrate network-based alternatives requiring travel costs. These
straight-line measures do not establish causal effects or travel times.
