# ITBI retrospective model validation

Individual sale prediction is disabled. The public portfolio describes the method; detailed diagnostics are generated locally.

## Design and inference contract

* At the December 2026 analysis date assume independent knowledge of
  cadastral built area including common space (`area_m2`), terrain
  (`land_m2`), unit quota (`ideal_fraction`), residential construction
  type and grade (`standard_code`) and corrected completion year (`acc`).
  Log the first three positive measures. Treat years beyond 2026 as
  missing (one anomalous 2888 in the full sample). The geographic design
  adds fiscal-block bounding-box midpoint `x_m,y_m` (EPSG:31983) and
  IBGE 2022 `district_population_km2,district_private_units_km2`.
  Exclude tract fields with limited coverage and later site inventories.
  See [field definitions and dates](spatial.md#fields-and-availability).
* The fixed allowlist excludes identifiers, district labels, dates,
  assessments, financing, tax information, transaction features, rates,
  local sales statistics and all price derivatives. The inherited
  eligibility screens themselves condition on amounts and rates. A
  prospective user cannot certify membership before knowing the price.
  Bundled parking, reporting behavior and unmeasured condition persist.
* Use the training median in BRL and two log-price hedonic models.
  Reuse Sprint 5's `sp_model._pipeline` with only standard code categorical.
  Learn numeric medians, scaling and one-hot categories on training
  rows only. Pool categories below ten and ignore unknown levels.
  Use ridge (alpha 10) and histogram boosting (80 rounds, 15 leaves,
  no early stopping, seed 20261202). Exponentiate log predictions without
  mean correction. This can understate expensive sales. No tuning.
* Build connected components linking SQL and (registry, registration)
  across all eligible rows, including unresolved links. Remove every
  component seen in test from training. Historical key changes may evade
  linkage and reused keys can over-purge. Different units in one building
  can still share features and errors.
* Hold out whole districts by west, center and east bands. Assign each
  sale its district's median block easting over matched declarations and
  split at sale-weighted tertiles, keeping ties together. These are
  approximate bands with no boundary buffer. Training can include later
  sales elsewhere. The bands test spatial transfer alone.
* For the forward comparison, train on 146,350 remaining declarations
  with both payment and instrument through December 2025. Test 41,739
  instruments March through August 2026. Leave two months for reporting
  before testing and at least two payment months after August through
  October. Delays can exceed either allowance. The files are later
  releases and full-window eligibility and purging use hindsight.
  IPTU exercise attributes may postdate instruments. Districts were
  updated 16 November and fiscal blocks 14 December 2026. This tests
  later labels conditional on retrospective property and location
  proxies. It cannot establish live forecast accuracy.
* **Downstream interface** — consume the two aggregate CSVs only.
  No supported point estimate, interval, model bundle or fallback for
  any property. The Sprint 5 `sp_validation` and `sp_predict` interfaces
  require listing snapshots and nightly-price calibration. Do not route
  sales through them. Reconsider only with independently available
  as-of features and eligibility, fresh forward validation, local error
  checks and separate uncertainty calibration.

## Reproduce offline

Use Python 3.12 with requirements-model.txt and the private
[verified cache and SHA-256 pins](spatial.md#private-handoff-and-reproduction).
Change the path after private storage migration. The command verifies
the enriched manifest and Parquet, reads 16 columns and fits sequentially.
Only aggregate diagnostics are written. Preserve the [source restrictions](README.md#source-and-scope)
and [geography attribution](spatial.md#private-handoff-and-reproduction).
Stop on missing or changed inputs, failed checks or invalid outputs.
Recover verified copies, with at most two retries for transient issues.
No ingestion, automatic retries or repinning.

```sh
export TMPDIR=/var/tmp
export ITBI_MODEL_CACHE=/var/tmp/itbi-7b0ec8c2
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
unset ITBI_CACHE ITBI_GEO_CACHE
out="$ITBI_MODEL_CACHE/diagnostics"
python -m analysis.sp_itbi_model "$ITBI_MODEL_CACHE" "$out"
python -m unittest discover -s tests -p test_sp_itbi_model.py
unset ITBI_MODEL_CACHE
python -m unittest discover -s tests
```
