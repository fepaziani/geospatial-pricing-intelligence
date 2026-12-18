# Does geography improve São Paulo nightly price estimates?

**Carry boosted B forward as the reference for new areas.** Adding district
and coordinates to property details saves R$10.49 per listing (6.0% of
A's MAE) across the three geographic holdouts. It improves every block.
Adding context and competition in C saves only another R$0.19 overall
and loses in two blocks. C deserves a separate test for district coverage,
where it does better. These are estimates of advertised BRL per night
on December 2, 2026. They do not measure bookings, willingness to pay
or the effect of changing a price.

## Comparison design

The [property sample](properties.md) starts with 46,621 IDs. Exclude
1,553 previous-scrape listings including 320 priced ones. Of 45,068
current listings, 896 unpriced ones contribute only to supply and fold
assignment. Score all 44,172 positive prices, including extremes, once
per scheme. No complete-case filter. The report regenerates assignments
and matches saved eligibility and folds, then checks each scheme's IDs,
targets, districts, room types and folds before comparing predictions
on the same rows (132,516 rows across schemes).

* **Spatial** is primary. Hold out each west-to-east third of current
  inventory by projected easting. These contiguous strips can cut through
  districts. There is no buffer, so neighbors across edges and hosts with
  properties elsewhere can overlap training. The center tests interpolation
  while the outer strips require extrapolation.
* **Host** holds out whole host IDs with GroupKFold. Nearby competitors
  can remain in training. **Random** shuffles listings with KFold and
  allows both host and neighborhood overlap. Each uses three folds.
* **A** uses property and room type, capacity, beds, baths, bedrooms,
  stay limits and amenities. **B** adds district and projected x/y.
  **C** adds population and private-unit densities, head income,
  transport and hospital distances, nearest peer distance and total
  and same-room-type/same-capacity counts within 250, 500 and 1,000 m.
  Only training supply contributes peers, excluding the listing itself.
  In a held-out strip, empty local counts can reflect the split itself.
  Host, review and snapshot peer fields stay out.
* Compare the training median with OLS, ridge (α = 10) and histogram
  gradient boosting (80 iterations, up to 15 leaves). Regress log price
  and exponentiate directly. Training folds determine numeric medians,
  scaling and one-hot categories (pool below 10, ignore unseen levels).
  Stay limits, distances and counts of peers use log1p. See the
  [model code](../../analysis/sp_model.py) for the fixed specifications.

## Pooled out-of-fold scores

Lower MAE, RMSE (both BRL) and MdAPE (median of 100 × absolute error /
actual price) are better. R² uses the full scored sample mean as reference.
District MAE averages the 96 within-district MAEs equally. I and p refer
to signed district residuals [below](#residual-geography).

### Spatial

| Model | MAE | RMSE | R² | MdAPE % | District MAE | I | p |
|---|---:|---:|---:|---:|---:|---:|---:|
| median | 209.58 | 1086.76 | -0.0109 | 29.02 | 301.77 | 0.384 | 0.0001 |
| ols_A | 193.14 | 2399.25 | -3.9272 | 26.01 | 256.10 | 0.180 | 0.0040 |
| ols_B | 186.28 | 1282.74 | -0.4084 | 25.93 | 279.63 | 0.317 | 0.0001 |
| ols_C | 1864.29 | 13514.80 | -155.3388 | 36.83 | 1423.31 | 0.012 | 0.0166 |
| ridge_A | 192.20 | 2227.24 | -3.2460 | 25.97 | 254.99 | 0.178 | 0.0041 |
| ridge_B | 180.71 | 1271.34 | -0.3835 | 24.13 | 271.42 | 0.254 | 0.0001 |
| ridge_C | 192.40 | 1226.28 | -0.2871 | 28.28 | 317.00 | 0.366 | 0.0001 |
| boost_A | 174.00 | 1057.27 | 0.0432 | 24.12 | 262.77 | 0.014 | 0.5709 |
| boost_B | 163.51 | 1056.67 | 0.0443 | 21.33 | 249.24 | 0.008 | 0.6486 |
| boost_C | 163.32 | 1057.27 | 0.0432 | 21.08 | 233.65 | -0.057 | 0.3185 |

### Host

| Model | MAE | RMSE | R² | MdAPE % | District MAE | I | p |
|---|---:|---:|---:|---:|---:|---:|---:|
| median | 204.24 | 1085.61 | -0.0088 | 27.60 | 296.57 | 0.359 | 0.0001 |
| ols_A | 198.42 | 4869.83 | -19.2990 | 24.69 | 244.84 | 0.062 | 0.2196 |
| ols_B | 175.48 | 2006.18 | -2.4450 | 22.52 | 229.11 | 0.017 | 0.4727 |
| ols_C | 173.59 | 1760.06 | -1.6516 | 22.45 | 233.18 | -0.001 | 0.8166 |
| ridge_A | 195.25 | 4241.28 | -14.3972 | 24.66 | 243.61 | 0.063 | 0.2132 |
| ridge_B | 174.95 | 1925.55 | -2.1737 | 22.50 | 226.14 | -0.042 | 0.3997 |
| ridge_C | 173.46 | 1746.56 | -1.6110 | 22.51 | 226.71 | -0.100 | 0.0691 |
| boost_A | 167.57 | 1051.73 | 0.0532 | 23.43 | 246.13 | -0.069 | 0.1401 |
| boost_B | 154.69 | 1046.07 | 0.0634 | 20.19 | 221.87 | -0.171 | 0.0090 |
| boost_C | 153.84 | 1045.46 | 0.0645 | 19.99 | 219.05 | -0.199 | 0.0062 |

### Random

| Model | MAE | RMSE | R² | MdAPE % | District MAE | I | p |
|---|---:|---:|---:|---:|---:|---:|---:|
| median | 204.14 | 1085.56 | -0.0087 | 27.54 | 296.70 | 0.359 | 0.0001 |
| ols_A | 183.14 | 1961.14 | -2.2920 | 24.50 | 242.28 | 0.060 | 0.2322 |
| ols_B | 168.35 | 1184.31 | -0.2006 | 22.19 | 223.79 | -0.083 | 0.0677 |
| ols_C | 166.94 | 1146.73 | -0.1256 | 21.98 | 225.36 | -0.068 | 0.1036 |
| ridge_A | 182.64 | 1865.36 | -1.9783 | 24.48 | 241.17 | 0.059 | 0.2379 |
| ridge_B | 168.57 | 1184.25 | -0.2004 | 22.27 | 222.02 | -0.053 | 0.2225 |
| ridge_C | 167.25 | 1152.45 | -0.1368 | 22.11 | 221.42 | -0.104 | 0.0346 |
| boost_A | 164.27 | 1051.01 | 0.0545 | 22.37 | 239.55 | -0.082 | 0.1028 |
| boost_B | 151.47 | 1045.90 | 0.0637 | 19.50 | 211.16 | -0.204 | 0.0088 |
| boost_C | 150.59 | 1045.19 | 0.0649 | 19.16 | 212.47 | -0.200 | 0.0099 |

## Paired changes in MAE

Average the difference in absolute BRL error for each held-out listing
before rounding. Negative values favor the added features.

| Split | Family | B−A | C−B | C−A |
|---|---|---:|---:|---:|
| spatial | ols | -6.86 | +1678.01 | +1671.16 |
| spatial | ridge | -11.50 | +11.70 | +0.20 |
| spatial | boost | -10.49 | -0.19 | -10.68 |
| host | ols | -22.94 | -1.89 | -24.83 |
| host | ridge | -20.30 | -1.48 | -21.78 |
| host | boost | -12.88 | -0.84 | -13.73 |
| random | ols | -14.79 | -1.41 | -16.21 |
| random | ridge | -14.08 | -1.32 | -15.39 |
| random | boost | -12.79 | -0.88 | -13.67 |

For boosted B, random MAE understates host transfer error by R$3.21
and spatial transfer error by R$12.04. The corresponding gaps for C
are R$3.25 and R$12.72. These differences reflect distinct prediction
settings. They cannot isolate the impact of shared hosts or proximity.

Even boosted B explains only 4.4% of spatial price variance. Large misses
matter for squared loss. The median asking price is R$350, the 99th
percentile R$2,122.94 and the maximum R$130,151.67. Log-scale fitting
compresses this tail and direct exponentiation can understate conditional
means. In the opposite direction, spatial OLS C reaches R$615,100
in the east against an observed maximum of R$90,210 there, with eastern
MAE R$5,120.19. Keep this extrapolation failure in the comparison.
Ridge limits the damage but also loses from B to C.

## Where blocked errors change

Listing counts and BRL MAE. A through C here are boosted. District rows
show the five largest samples and the three highest B errors among
districts with at least 30 prices. The report prints all districts,
room types and folds for every model and scheme.

| Group | n | Median baseline | A | B | C |
|---|---:|---:|---:|---:|---:|
| West | 14,807 | 256.20 | 205.41 | 198.95 | 199.24 |
| Center | 14,601 | 198.25 | 164.38 | 160.10 | 162.11 |
| East | 14,764 | 174.04 | 152.02 | 131.35 | 128.48 |
| Entire home/apt | 38,439 | 205.14 | 176.61 | 165.35 | 165.19 |
| Private room | 5,390 | 237.78 | 157.47 | 151.88 | 151.64 |
| Shared room | 267 | 245.24 | 111.58 | 101.66 | 93.73 |
| Hotel room | 76 | 330.67 | 249.32 | 276.92 | 288.22 |
| Itaim Bibi | 4,732 | 244.78 | 199.93 | 173.22 | 177.25 |
| República | 3,784 | 177.57 | 167.09 | 135.58 | 136.82 |
| Jardim Paulista | 3,656 | 234.31 | 192.27 | 189.80 | 191.53 |
| Pinheiros | 3,079 | 205.01 | 154.78 | 152.61 | 151.08 |
| Vila Mariana | 3,054 | 148.57 | 121.16 | 113.90 | 116.41 |
| Cidade Ademar | 73 | 2123.23 | 1993.88 | 2006.07 | 2013.78 |
| Morumbi | 468 | 878.49 | 722.53 | 705.06 | 701.49 |
| Artur Alvim | 39 | 531.63 | 483.81 | 472.38 | 458.71 |

Entire homes dominate the listing average. Hotel rooms get worse at
each step, with just 76 examples. B beats A in 64 districts and C beats
B in 68. Giving each district one vote reduces MAE from R$249.24 for B
to R$233.65 for C. The 26 smallest districts contribute only 427 listings
but over a quarter of that weight. As a sensitivity check, restricting
the district table to n ≥ 30 leaves 70 districts and 43,745 listings.
Mean district MAE is then R$240.21 / 227.32 / 220.10 for A / B / C,
with C beating B in 49 districts. Sparse groups and individual extreme
prices can move these means substantially.

## Held-out importance

The [training run](../../analysis/sp_model.py) shuffled each feature
once on the same seeded 1,024 validation listings per fold. Numbers are
increases in MAE in BRL, averaged equally across three spatial folds.
Ranges show the smallest and largest fold increases.

| Model | Feature | Mean | Range |
|---|---|---:|---:|
| Boost B | Capacity | 22.75 | 18.16 to 26.92 |
| Boost B | Bathrooms | 14.71 | 7.54 to 22.91 |
| Boost B | Room type | 11.99 | 7.35 to 18.56 |
| Boost B | Northing | 6.59 | 2.57 to 10.86 |
| Boost B | District | 1.69 | 0.04 to 3.48 |
| Boost B | Easting | 0.00 | 0.00 to 0.00 |
| Boost C | Capacity | 20.22 | 13.50 to 25.77 |
| Boost C | Head income | 3.12 | −0.09 to 4.87 |
| Boost C | Metro distance | 1.34 | 1.11 to 1.75 |
| Boost C | Similar peers within 250 m | 0.33 | 0.29 to 0.37 |

Easting defines the holdouts. Permuting within a strip can keep points
on the same side of learned splits. Correlated predictors can substitute
for each other, and shuffling can create unrealistic combinations. One
draw per fold is noisy. Use paired refits above to judge feature sets.

## Residual geography

For each scheme and model take actual minus predicted BRL on each
holdout, then the median signed residual in each district. Positive
means typical underprediction. Apply [global Moran's I](spatial.md)
to all 96 district medians with row-standardized queen neighbors
(1 m tolerance), no islands, 9,999 two-sided permutations and seed
20261202. The score tables give exploratory p values without adjustment
across models. Fold dependence and unequal district precision limit
the permutation interpretation.

On spatial holdouts the baseline shows clustering (I = 0.384).
Already with boosted A there is little evidence of global clustering
(I = 0.014, p = 0.5709). B and C have similarly weak evidence. Large
absolute misses can persist without a common sign across neighbors.
Host and random B/C instead have negative I near −0.2, suggesting
contrasting neighboring residuals under those splits. Aggregation can
hide finer patterns.

## Next experiment

Keep B as the simpler listing-level benchmark and compare C under
alternative block orientations and buffers. Separate census, access
and peer additions to see which retain district gains when nearby
training supply disappears. Track hotel and high-error district samples
and audit tail prices before considering operational use. Three blocks
from one snapshot give limited evidence for small differences. Selection
and evaluation used the same folds. Approximate coordinates, census
vintage and selective price availability also limit transfer. Defer
temporal validation until historical snapshots are available.

## Reproduce privately

Start at the checkout root with the verified [offline inputs](README.md#rebuild-offline).
Keep the existing cache read-only for these commands. If starting from
raw inputs, follow the linked build in a separate private cache first.
Use Linux CPython 3.13.5 with the [model pins](../../requirements-model.txt),
which include the analysis packages. Use a separate environment from
the dashboard.

```sh
umask 077
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-model.txt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export SP_CACHE="$HOME/.local/share/service-pricing-portfolio/sp-2026-12-02"
RUN=$(mktemp -d "$HOME/.local/share/service-pricing-portfolio/sp-report.XXXXXXXX")
python -m analysis.sp_properties "$SP_CACHE"
python -m analysis.sp_spatial "$SP_CACHE" --maps "$RUN"
python -m analysis.sp_model "$SP_CACHE" "$RUN/models"
python -m analysis.sp_report "$SP_CACHE" "$RUN/models" > "$RUN/report.txt"
python -m unittest tests.test_sp_report
```

For a saved run, pass its model directory directly to
[sp_report](../../analysis/sp_report.py). Keep folds.parquet, oof.parquet
and importance.csv together from one run. No pipeline loading is needed.
The report prints labeled CSV sections. Use the spatial district section
for the support check above, averaging model columns after filtering on n.
The residual columns contain signed medians. Keep all run files outside
Git. See [source credits and terms](README.md#provenance-and-use).
