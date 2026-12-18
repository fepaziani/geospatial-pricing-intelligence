# How well did June estimates transfer to December?

**Tuning did not lower overall December error.** On the same 8,575 São Paulo
listings, the June winner cost R$0.80 more in mean absolute error (MAE)
than the original boosted B specification. Its nominal 90% interval covered
88.24% of listings, with a mean width of R$416.56. Keep the June selection
fixed for this comparison. A switch or recalibration using these outcomes
would need another future test.

## December 2, 2026 holdout

Prices are advertised BRL per night. Coverage counts endpoints, and width
averages upper minus lower. RMSE is root mean squared error. All eligible
extremes remain, so large misses weigh heavily in RMSE.

| B model | ID history | n | MAE | RMSE | Coverage | Width |
|---|---|---:|---:|---:|---:|---:|
| Original | All | 8,575 | 137.08 | 577.72 | 87.85% | 414.14 |
| Selected | All | 8,575 | 137.89 | 581.71 | 88.24% | 416.56 |
| Original | Repeat | 7,465 | 128.76 | 390.98 | 87.53% | 413.91 |
| Selected | Repeat | 7,465 | 130.12 | 398.34 | 87.89% | 416.36 |
| Original | New | 1,110 | 193.06 | 1,245.12 | 90.00% | 415.65 |
| Selected | New | 1,110 | 190.14 | 1,243.79 | 90.63% | 417.92 |

Repeat means the ID appeared anywhere in June or September, even without
a usable price. New means absent in those two exports. Neither group
contributed any listing ID to fitting or calibration. Hosts and locations
can overlap. These groups measure observed inventory turnover only.

The [district comparison](forward-districts.csv) shows both models for the
35 districts with at least 30 holdout listings, with coverage as a fraction.
Selected coverage ranged from 66.23% in Morumbi (77) to 97.50% in Bom Retiro
(40). Even Itaim Bibi (897) reached only 84.06%. The private report includes
all 93 represented districts, including singletons, and their nonempty
history groups. The other three have no test estimate. Small samples and
multiple comparisons make district rankings unstable.

## Which shift does each comparison measure?

* **June 14 spatial development.** The [tuning code](../../analysis/sp_model.py)
  divides 25,278 June listings into three easting strips. Six fixed tree
  settings compete on pooled out-of-fold MAE. Original B (80 iterations,
  15 leaves) scored 147.55 and selected B (160, 7) scored 146.99. West,
  center and east respectively scored 184.03, 133.78 and 124.83 for original
  versus 181.81, 132.49 and 126.68 for selected. The east lost ground.
  Selection reused those folds, so these are development diagnostics.
* **June to December transfer.** SHA-256 of `20261202:` plus text listing
  ID, interpreted as an integer modulo five, reserves bucket 0 for December,
  1 for June calibration and 2–4 for June development. Discard other
  occurrences. Both pipelines fit all development rows. Both use same-export
  neighbourhood_cleansed and projected coordinates alongside property fields.
  December attributes are observed at prediction time. This tests an older
  model on later inventory within the city. It cannot isolate seasonality,
  mix changes or geographic effects. September has zero eligible outcomes
  under the [snapshot rules](snapshots.md). December is the only independent
  scoring date for this run.
* **Published Sprint 3 context.** [December spatial folds](modeling.md#spatial)
  across 44,172 rows yielded boosted B MAE/RMSE 163.51/1,056.67 and boosted
  C 163.32/1,057.27. That exercise trained within December with enriched
  geography. The samples and training dates differ from this paired test.
  It informed the choice of B, so December had prior exposure even though
  this tuning run held out final IDs. C has no forward score here.

## Frozen uncertainty and local evidence

For each fixed model separately, sort absolute BRL errors on the 8,310 June
calibration listings only. Take one-based rank ceil(0.90 × 8,311) = 7,480.
The radii are R$209.84 original and R$211.13 selected. Use point ± radius,
flooring the lower endpoint at zero for nonnegative prices. This explains
variation in width. A common radius cannot adapt to expensive listings.
Split conformal targets marginal coverage under exchangeability. Time shift
and dependence can break that assumption, and no district or individual
guarantee follows. This is uncertainty about advertised prices, with no
inference about bookings, revenue or an optimal price.

The [inference module](../../analysis/sp_validation.py) clones the selected
pipeline within each June spatial fold and checks pooled MAE against the
lock. It reports district development count (`support`) and mean absolute
held-out error (`oof_mae_brl`). Use the district mean at 30 or more examples
(`source=district`, 56 districts). Below that descriptive threshold use
pooled R$146.99 (`sparse`, 40 districts, 200 final rows) and do the same
for zero support (`unseen`). This indicator never changes the interval.

Each `delta_<field>` is a signed BRL change from replacing one reference
value with the listing value, in PROPERTY order then district, x_m and y_m.
Start with June development numeric medians and categorical modes after
feature preparation. The reference prediction (`base_brl`, R$490.39) plus
all changes equals `point_brl` before rounding. Positive values raise the
estimate. Interactions depend on order, intermediate combinations can be
unrealistic and the changes have no causal interpretation.

## Reproduce privately

Use Linux CPython 3.13.5, requirements-model.txt and the verified
[dated inputs](snapshots.md). Keep caches, joblib files, assignments and
detailed reports outside Git. Load only trusted local joblib files.

```sh
umask 077
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
cache="$HOME/.local/share/service-pricing-portfolio/sp-2026-12-02"
run=$(mktemp -d "$cache/forward.XXXXXXXX")
python -m analysis.sp_snapshots "$cache"
python -m analysis.sp_model --tune "$cache" "$run/locked"
python -m analysis.sp_validation "$cache" "$run/frozen" --freeze "$run/locked"
python -m analysis.sp_validation "$cache" "$run/frozen" > "$run/validation.csv"
python -m unittest tests.test_sp_validation tests.test_sp_model
```

Freeze reads June rows only and saves bundle.joblib plus split.parquet.
Scoring rechecks assignments and emits 516 aggregate rows. Filter
`history=all` for pooled history and `district=ALL` for city totals. To
regenerate the district extract, retain history all, exclude district ALL,
filter n ≥ 30, sort by district then model and write CSV with four decimals.
Baseline means original B and winner means June selection.

For inference use normalized snapshot columns in `sp_model.PROPERTY` plus
`neighbourhood_cleansed`, `x_m` and `y_m` (EPSG:31983). No labels required.
The module applies forward_features, including log1p stay limits, then the
saved pipelines apply fitted imputation, scaling and categorical encoding.

```python
import joblib
from analysis.sp_validation import predict

bundle = joblib.load(run / "frozen" / "bundle.joblib")  # run is a pathlib.Path
estimates = predict(bundle, rows)  # pandas DataFrame, preserves input index
```
