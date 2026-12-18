# What the São Paulo snapshot can support

**Use citywide comparisons with explicit coverage checks.** The median
advertised price is stable at BRL 350/night when we remove either boundary
or carried-forward records, but the supply around the remaining listings
changes. These are asking prices, with no evidence of bookings, fees paid,
revenue or occupancy. This single snapshot cannot measure a trend.

## Sample and missingness

[District samples](district-samples.csv) counts listings, distinct hosts
within each district, positive prices, near-boundary rows, previous-scrape
rows and blanks in each incomplete field. All other fields have zero
blanks in every district. Compare [city totals](coverage.csv) and the
[dictionary](dictionary.md). Hosts can appear in several districts.

* Counts range from 3 in Iguatemi to 4,921 in Itaim Bibi. Fourteen
  districts have fewer than 20 listings before any filtering. The five
  largest (also República, Jardim Paulista, Pinheiros and Vila Mariana)
  account for 19,176 listings. District medians can reflect mix and small
  samples. [Earlier exact strata](analysis.md) show why even well-covered
  districts can lack comparable room and capacity cells.
* Entire homes/apartments account for 40,536 rows, private rooms 5,735,
  shared rooms 274 and hotel rooms 76. Of 16,640 hosts, 1,966 span
  districts. A total of 34,711 listings share a host with another row.
  A geographic split alone permits host overlap.
* Only 320 of 1,553 carried rows have a price versus 44,172 of 45,068
  city-scrape rows. Report the current subset separately. All positive
  prices count once. [Price reconciliation](analysis.md) gives Q1/Q3
  of BRL 260/459.42 and the same median after a 1st–99th percentile trim.
  Never use that full-sample trim to set training thresholds.
* All four access distances and both district census densities are present.
  One point misses the tract mesh. Income blanks comprise 553 absent
  records, 471 missing counts, five missing means and the unmatched row.
  Only 96 matched points clear the tract edge by more than 150 m.
  Prefer district densities. [Tract audit](ibge.md) shows 5,597 listings
  in crossing sectors and 243 parent mismatches. Removing every exposed
  tract would select a very different sample.

## Sensitivity

Medians weight each retained listing equally, using only positive prices
for BRL. Near means ≤150 m from any municipal district edge. Here the
center sample changes and the comparison inventory stays fixed. Density
is the 2022 district population per km² at the listing.

| Centers | Rows | Priced | BRL | Income blanks | 500 m peers | Station m | Hospital m | Density |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All |46,621|44,492|350|1,030|481|469|1,137|11,616|
| Near |10,877|10,362|350|260|557|442|1,192|13,093|
| Interior |35,744|34,130|350|770|456|477|1,118|10,929|
| Previous |1,553|320|270|29|483|473|1,039|13,093|
| City |45,068|44,172|350|1,001|481|469|1,140|11,616|
| City interior |34,516|33,871|350|752|457|477|1,122|10,929|

Next fix the same 45,068 city-scrape centers and remove previous-scrape
listings from the peer pool, keeping unpriced current supply. Most centers
lose at least one neighbor. Small median changes hide larger local losses.

| Radius m | Median before → after | Centers losing peers | Maximum loss | No peers before → after |
|---:|---:|---:|---:|---:|
|250|155 → 150|36,085|62|626 → 643|
|500|481 → 466|40,438|103|193 → 197|
|1000|1,550 → 1,501|43,231|238|52 → 52|

Citywide Spearman correlations are −0.419 between 500 m peer count and
station distance, and −0.500 between district population density and
hospital distance. Dense, accessible areas differ on several dimensions.
These associations do not identify a transport premium. The
[municipal edge check](base.md) finds only five median peers within
500 m near the city limit, where outside supply is omitted. Separately,
[16,484 locations](urban.md) fall within 150 m of the 500 m station
threshold. Prefer continuous distances and compare radii. Hospital coverage
depends on the municipal inventory, and six Line 6 assisted stations use
project coordinates.

Reproduce from the repository root with the [offline setup](README.md).

```python
import os
from pathlib import Path
import pandas as pd
from analysis.sp_enrich import current_supply

cache = Path(os.environ["SP_CACHE"])
df = pd.read_csv(cache / "enriched.csv.gz", dtype="string", keep_default_na=False)
city = df.source.eq("city scrape")
inner = df.near.eq("False")
for mask in [df.id.ne(""), ~inner, inner, ~city, city, city & inner]:
    s = df[mask]
    prices = pd.to_numeric(s.cents).dropna()
    print(len(s), len(prices), prices.median()/100, s.head_income_brl.eq("").sum(),
          *[pd.to_numeric(s[c]).median() for c in ("count_500", "station_m", "hospital_m", "district_population_km2")])

samples = df.groupby("district").size()
print(samples.describe(), samples.nlargest(5), samples.nsmallest(5), (samples < 20).sum())
print(df.groupby("host_id").size().describe(), df.host_id.duplicated(keep=False).sum())
print(df.groupby("host_id").district.nunique().gt(1).sum())
print(df.groupby("room_type").size())
print(df.income_status.value_counts())
print(df[["count_500", "station_m", "hospital_m", "district_population_km2", "head_income_brl"]].apply(pd.to_numeric).rank().corr().to_string())
new = current_supply(df).set_index("id")
for r in (250, 500, 1000):
    field = f"count_{r}"
    before = pd.to_numeric(df.set_index("id").loc[new.index, field])
    loss = before - new[field]
    print(r, before.median(), new[field].median(), loss.gt(0).sum(), loss.max(),
          before.eq(0).sum(), new[field].eq(0).sum())
```

## Design for later validation

The [Bristol competition study](https://doi.org/10.1177/1354816619898075)
motivates comparing product-specific peers against total supply. The
[open spatial regression example](https://geographicdata.science/book/notebooks/11_regression)
motivates controlling for room and capacity before interpreting geography.
[Lisbon rail research](https://repositorio.ulisboa.pt/entities/publication/45cb16bb-a57f-4080-89c4-159487ca134a)
and [Ipea's network examples](https://github.com/ipeaGIT/intro_access_book/blob/main/6_cenarios_transporte.qmd)
suggest testing proximity separately from travel accessibility.
[Small-area estimation concerns](ibge.md) also apply to coarse income
proxies. Compare incremental contributions of supply, district context,
tract context and access under the same held-out samples.

[Apartment rent validation research](https://doi.org/10.1007/s11146-022-09915-y)
explains how nearby observations can inflate apparent accuracy in both
selection and assessment. [Roberts et al.](https://doi.org/10.1111/ecog.02881)
also warn that blocking can force extrapolation. Define each deployment
question first. No model or price-based neighborhood feature was built.

1. **New area.** Freeze contiguous projected blocks or groups of adjacent
   districts using location and sample counts only. Keep colocated rows
   together. Compare block widths above the largest disk diameter with a
   district holdout. Test a 1 km training exclusion buffer and a wider
   buffer allowing for displacement at both endpoints. Check train-only
   dependence ranges, retained counts, nearest training distance and
   covariate overlap. The [blockCV implementation](https://github.com/rvalavi/blockCV)
   illustrates spatial blocks and buffering. A buffer can leave a query
   with no local peers, which is part of the transfer problem.
2. **New host.** Use [GroupKFold](https://scikit-learn.org/stable/modules/cross_validation.html#group-k-fold)
   by host_id across all districts. Also purge validation hosts from
   spatial training folds to quantify the joint challenge. Check zero host
   overlap in these tests and show counts lost to purging.
3. **Future snapshot.** Acquire separately verified releases. Use expanding
   whole-snapshot windows, reserving the latest for final evaluation.
   December 2 and 3 belong to one batch. Exclude carried records in the
   primary temporal test. Track repeated IDs, report returning listings
   separately and purge prior listing or host histories for cold starts.
   Freeze all external inputs to vintages actually available at cutoff.
4. **Within each outer and inner split**, build reference inventory only
   from permitted training records known at scoring time, including
   eligible unpriced supply. Exclude each training center from its own
   peers. Query held-out centers against that same training pool, never
   each other. Recompute nearest distances, counts, densities, comparables
   and concentration. Fit imputations, scaling, category mappings and
   tuning only on training data. Any future target aggregate would require
   cross-fitting within training, then a frozen training lookup for the
   holdout. Keep raw price, cents, price availability and IDs out of X.
   Report fold sizes, missingness, error by district and room type and
   both listing-weighted and equal-district errors. Random splits can
   serve as an optimism diagnostic only.
