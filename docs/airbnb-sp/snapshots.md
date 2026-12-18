# Dated São Paulo inventories

Inside Airbnb / Housing Justice Data Lab, São Paulo detailed listings, 2026,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Checked 2026-12-15 UTC
against [main](https://insideairbnb.com/page-data/sq/d/2069616387.json)
and [beta](https://beta.insideairbnb.com/page-data/sq/d/2069616387.json)
catalog records. Dates below link to the actual compressed files.
HTTP Last-Modified (UTC) is a file timestamp. Exact public release times are unknown.

| Catalog | last_scraped range | Last-Modified | Unique IDs | Price present | Eligible |
|---|---|---|---:|---:|---:|
| [2026-06-14](https://data.insideairbnb.com/brazil/sp/s%C3%A3o-paulo/2026-06-14/data/listings.csv.gz) | Jun 14–16 | Jun 21 | 42,354 | 41,832 | 41,832 |
| [2026-09-14](https://data.insideairbnb.com/brazil/sp/s%C3%A3o-paulo/2026-09-14/data/listings.csv.gz) | Sep 16–19 | Sep 19 | 44,080 | 42,541 | 0 |
| [2026-12-02](https://data.insideairbnb.com/brazil/sp/s%C3%A3o-paulo/2026-12-02/data/listings.csv.gz) | Dec 2–3 | Dec 3 | 46,621 | 44,492 | 44,172 |

All three share the same 90-field header (SHA-256 including newline
`4b62ab432538a7c4868be066e5c1d6f4347502a44042627e1e952255920d3673`).
[SNAPSHOTS](../../analysis/sp_snapshots.py) pins compressed SHA-256, scrape ID and
collection bounds, rechecked on every load. December reuses Sprint 3's
[manifest](manifest.csv) checksum. Historical hashes fingerprint the retrieved bytes.

## Regenerate locally

Use requirements-analysis.txt and a private directory outside Git.
Reuse the existing December cache when available. Omit --fetch for offline runs.

```sh
cache="$HOME/.local/share/service-pricing-portfolio/sp-2026-12-02"
python -m analysis.sp_snapshots "$cache" --fetch
SP_SNAPSHOT_CACHE="$cache" python -m unittest discover -s tests -p test_sp_snapshots.py
```

Keep 2026-06-14.gz, 2026-09-14.gz, listings.csv.gz and snapshots.parquet private.
The output has 133,055 rows and 49 columns. Read with pandas.read_parquet or use
`load_snapshot(Path(cache), snapshot)` for one catalog date. Key by ISO text
snapshot and decimal text id. Repeat listings across dates are intentional.
Fields combine airbnb_sp.FIELDS (including text host_id and original coordinates),
snapshot, EPSG:31983 x_m/y_m and [Sprint 3 property transformations](properties.md)
from sp_properties.assemble. No split is applied.

Use eligible rows and target_brl only for supervised outcomes. Following the
[dictionary and Banco Central evidence](source.md), interpret formatted dollar
amounts as local daily BRL, with no explicit currency field. Preserve missing
prices and audit price/cents separately. Require positive cents and explicit
city scrape. September has 42,803 blank sources (42,098 priced) and 1,277
previous scrape rows. Neither proves current status. December excludes 1,553
previous scrape rows, including 320 priced. June sources are all city scrape.

## As-of limits

Treat attributes as observed during collection, potentially days after the
catalog date. Use completed earlier exports for historical information.
Exclude identifiers, dates, source, eligibility flags and all price fields
from predictors. Only same-export property, host, review and location attributes
are carried forward in the schema. No quote, availability, revenue, occupancy,
later inventory, competition or enriched joins are imported.

The [Ipea v1.0.0 release](https://api.github.com/repos/ipea/censobr_prep_data/releases/tags/v1.0.0)
was published 2026-09-16 UTC, after June and September's catalog starts,
despite the 2022 census reference year. [GeoSampa vintages](manifest.csv)
are 2026-01-15 for rail, 2026-11-16 for districts, 2026-11-19 for hospitals,
2026-12-02 for metro layers and 2022 for density. Exact publication dates for
these versions are unverified. All were retrieved December 15. Exclude these
layers uniformly because historical availability across dates is unproven.
