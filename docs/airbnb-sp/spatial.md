# São Paulo · Where advertised prices cluster

On 2 December 2026, neighboring districts tended to have similar median
nightly prices (Global Moran’s I **0.359**, permutation p **0.0001**).
The citywide pattern survives a change of geography and a boundary exclusion.
**No individual district passes the 5% multiple-testing screen** across all 96.
Local conclusions change when small samples are excluded.

## Prices and supply

The [current sample](properties.md) has 45,068 city scrape listings. The
price map uses 44,172 positive advertised nightly prices in BRL. Density
includes the 896 unpriced current listings and divides district counts by
full projected district area in km², including undeveloped land. Neither
measure establishes availability, bookings or realized revenue.


The maps can be regenerated locally using the reproduction instructions. The original SVG files are not included in this distribution. Districts
have 3–4,732 prices (median 67), and 26 have fewer than 30. District medians
span R$119–1,000. Large colored areas can represent very little inventory.

Itaim Bibi leads in count (4,791 current, 4,732 priced, R$454 median).
República has the highest concentration (3,851 current in 2.40 km²,
1,607/km²), yet its 3,784 prices center on R$286.45. In the far south,
Marsilac has just 24 listings in 208.15 km² and a median of R$982.50.
Property mix and unequal sample sizes complicate these comparisons.

## Local indicators of spatial association (LISA)


H and L compare each district and then its neighbor average with the
unweighted mean of district medians (R$314.39). HH and LL indicate similar
neighbors, HL and LH indicate spatial outliers. These are all five raw
signals at p ≤ 0.05. The smallest adjusted p is 0.4608.

| District | Priced / current | BRL | Neighbors | Pattern | Local I | Raw p | BH q |
|---|---:|---:|---:|---|---:|---:|---:|
| Parelheiros | 52 / 52 | 850 | 4 | HH | 5.567 | .0048 | .4608 |
| Cidade Dutra | 269 / 272 | 455 | 7 | HH | .854 | .0128 | .5248 |
| Grajaú | 46 / 46 | 818 | 3 | HH | 4.499 | .0164 | .5248 |
| Marsilac | 24 / 24 | 982.50 | 1 | HH | 12.629 | .0322 | .6509 |
| José Bonifácio | 28 / 29 | 262.50 | 6 | LH | −.259 | .0339 | .6509 |

## Sensitivity

| Price aggregation | Areas | Global I | Raw local p ≤ .05 | BH q ≤ .05 |
|---|---:|---:|---|---|
| District | 96 | .359 | 4 HH, 1 LH | 0 |
| District interior | 96 | .355 | 4 HH, 1 LH | 0 |
| Occupied 4 km squares | 103 | .455 | 15 HH, 2 LH | 0 |
| District with ≥30 prices | 70 | .517 | 7 HH | 3 HH |

All four global p values reached the simulation floor of .0001. No islands
occurred. Removing 10,552 current listings within 150 m of any district edge
(including the city limit) leaves 34,516 listings and 33,871 prices. The
median absolute shift across district medians is R$4.92, the maximum R$68.
The same five raw signals remain. This tests exposure to [approximate
locations](base.md) while changing composition. It cannot recover true points.

The grid groups all priced points by flooring projected coordinates to
multiples of 4,000 m from the CRS origin. Its 16 km² cells approximate the
mean district area (15.86 km²). Use full boxes with at least one price,
including partial city coverage. The stronger statistic depends on grouping,
cell alignment and the new neighbor graph.

A separate exploratory threshold of 30 prices reduces the influence of
sparse medians but also changes the mean, adjacency and reference population.
Only within that subset do Cidade Dutra (q .0070), Grajaú (.0385) and
Parelheiros (.0420) pass as HH. Parelheiros has two remaining neighbors
instead of four. The screen offers no guarantee of precision.

## What tracks the price ranking?

Spearman correlations use equal district weights, average ranks for ties
and pairwise complete data. Compute medians over current listing locations
for the first three indicators. The price side always uses priced rows.

| Indicator | All 96 | ≥30 prices, 70 districts |
|---|---:|---:|
| Straight-line distance to nearest station, m | −.220 | −.279 |
| Other current listings within 500 m | .391 | .465 |
| Tract mean income of earning household heads, BRL/month | .370 | .498 |
| Current listings per district km² | .353 | .437 |

Higher medians tend to coincide with more nearby supply, higher area
income and shorter station distances. The 500 m count uses projected
distances across borders, includes same-host and colocated peers and
excludes self. It omits unobserved supply outside the city. It measures
potential competition and can also track demand. [Station sites](urban.md)
include assisted project points. Distance is a proxy for access.
[2022 census income](ibge.md) covers 44,067 of 45,068 current locations,
with repeated tracts weighted by listing presence. These area associations
can reflect centrality, property mix and selection into observed prices.
Spatial dependence makes independent-observation uncertainty estimates
inappropriate. The two estimates show sensitivity to support. Neither provides a
confidence interval.

## Inference and reuse

Use the original [GeoSampa polygons](base.md) in SIRGAS 2000 / UTM 23S
(EPSG:31983). Link distinct polygons within 1 m, including corner contacts,
to tolerate narrow seams. District degree ranges from 1 to 8. Remove missing
values, then omit and report isolated areas before standardization. Require
at least three remaining areas with finite variation. Each neighbor gets
weight 1/degree. With population-standardized medians z, Local I is
zᵢ × (Wz)ᵢ and Global I is its mean. Zero on either axis is a tie.

For each scenario restart NumPy default_rng at 20261202. Permute values
over the fixed graph 9,999 times globally, then in sorted key order hold
each focal value fixed and draw its neighbors without replacement from all
others 9,999 times. Compare absolute deviations from the permutation mean
(−1/(n−1) globally, −zᵢ²/(n−1) locally). Count ties and add one to both
extreme count and draw count. These two-sided probabilities test random
labeling. Uneven precision can undermine exchangeability. Benjamini–Hochberg
q values adjust within each local map separately at 5%. Treat this as an
exploratory screen given overlapping neighborhoods and multiple scenarios.

For residuals, join honest held-out predictions to eligible rows by unique
text ID. Use one error per listing on a common scale, and retain district
counts alongside results. For example, given a scored DataFrame in BRL
and cache as a Path, positive errors mean underprediction.

```python
from analysis.sp_spatial import districts, moran

errors = scored.target_brl - scored.predicted_brl
by_area = errors.groupby(scored.district_code).agg(["median", "count"])
result = moran(by_area["median"], districts(cache))
print(result.global_i, result.p, result.islands)
diagnostics = by_area.join(result.local)  # I, quadrant, neighbors, p, q
```

Use matching text codes. Check coverage and compare models on identical
support. Keep row data private and rebuild competition within training
folds. The current-snapshot summaries here are descriptive only.

## Reproduce offline

Use the [pinned analysis environment and private cache](README.md).
The CLI prints aggregates. Omit `--maps` to avoid writing files.

```sh
export SP_CACHE="$HOME/.local/share/service-pricing-portfolio/sp-2026-12-02"
export OPENBLAS_NUM_THREADS=1
SP_PROPERTIES_CACHE="$SP_CACHE" python -m unittest discover -s tests -p test_sp_spatial.py
python -m analysis.sp_spatial "$SP_CACHE" --maps docs/airbnb-sp
ruff check analysis/sp_spatial.py tests/test_sp_spatial.py
```

Maps aggregate Inside Airbnb / Housing Justice Data Lab (CC BY 4.0) on
Prefeitura de São Paulo / SMUL / Geoinfo boundaries simplified by 35 m
for display only. Maps under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
See [source credits and changes](base.md) and the [input manifest](manifest.csv).
