# São Paulo citywide analytical snapshot

**46,621 distinct listings × 53 fields**, December 2, 2026. All 96 municipal
districts are represented, but the median district has only 78 listings.
There are 44,492 positive advertised nightly prices and 2,129 blanks.
Keep all rows for coverage analysis. This file supports descriptive work
only. [Exploration and future validation](eda.md) explains why its peer
features need rebuilding before prediction.

[Input manifest](manifest.csv) · [Field dictionary](dictionary.md) ·
[Completeness](coverage.csv) · [District samples](district-samples.csv)

[Current property sample](properties.md) · [Spatial analysis](spatial.md) ·
[Held-out price models and recommendation](modeling.md)

## Rebuild offline

Run from the checkout root. The durable local copy on the build host is
`~/.local/share/service-pricing-portfolio/sp-2026-12-02/enriched.csv.gz`.
Its directory also holds the nine verified inputs, enriched.manifest.json
and both coverage tables. No temporary directory is needed to recover it.
Keep everything in that directory private and outside Git. Use one writer
at a time. The build replaces generated layers and summaries in the cache.

Use an isolated analysis environment. The verified Linux run used CPython
3.13.5 and the [analysis pins](../../requirements-analysis.txt).
Dashboard requirements are separate.

```sh
umask 077
export SP_CACHE="$HOME/.local/share/service-pricing-portfolio/sp-2026-12-02"
# One-time environment setup if needed
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-analysis.txt

# Offline after setup and acquisition
python -m analysis.sp_enrich "$SP_CACHE"
(cd "$SP_CACHE" && sha256sum enriched.csv.gz coverage.csv district-samples.csv > first.sha256)
python -m analysis.sp_enrich "$SP_CACHE"
(cd "$SP_CACHE" && sha256sum -c first.sha256)
diff -u docs/airbnb-sp/coverage.csv "$SP_CACHE/coverage.csv"
diff -u docs/airbnb-sp/district-samples.csv "$SP_CACHE/district-samples.csv"
SP_IBGE_CACHE="$SP_CACHE" SP_ENRICH_CACHE="$SP_CACHE" \
  python -m unittest discover -s tests -p 'test_sp_*.py' -v
```

Two cached runs (47 and 36 seconds) matched on all three files. The
10,471,176-byte gzip SHA-256 was
`83a780a25ecd3198bda4862b0a74774ed7d360a5c3dbb7be8030205b9bab8a11`.
The JSON includes a varying UTC build time. Compression and floating-point
serialization can vary across environments. Investigate mismatches before
use. On another machine, stage the nine files in a mode 700 directory at
the same path. Prefer existing authorized copies. Only for missing files
run these before the offline steps, in order.

```sh
python -m analysis.sp_base "$SP_CACHE" --fetch
python -m analysis.sp_ibge "$SP_CACHE" --fetch
python -m analysis.sp_urban "$SP_CACHE" --fetch
```

Each build regenerates the component layers from pinned raw inputs, checks
their hashes and schemas, then joins on decimal text id with one-to-one
validation and exact set equality. Missing measurements stay blank.
The snapshot test compares ordered IDs and raw prices to a separate CSV
read. The base checks counts including **10,877** within 150 m of a district
boundary. The census and urban steps require the optional analysis packages.
Missing sources or changed pins stop the run. Avoid using earlier outputs
after a failed build. The reader checks the sidecar and expected universe
but does not compare current inputs against recorded hashes. A stale
layer can still pass. Rebuild peer supply from training rows inside
each validation fold before predictive use.

CI runs the two synthetic spatial cases separately on Python 3.13 with
the pinned pandas, NumPy and Shapely. Private snapshot tests require
local inputs. Set `SP_CACHE` for base and urban, `SP_IBGE_CACHE` for
census and `SP_ENRICH_CACHE` for enrichment as above. Test builds copy
only required inputs to temporary directories outside the checkout.
The urban sidecar records listings, districts and all four facility
layers with actual input hashes and license URLs.

```python
import os
from pathlib import Path
from analysis.sp_base import load_base, read_features

cache = Path(os.environ["SP_CACHE"])
rows = read_features(cache, "enriched", load_base(cache).id)
```

## Provenance and use

[Manifest](manifest.csv) gives each exact URL or WFS query, raw SHA-256,
UTC acquisition date, vintage, CRS, credit and terms reference. The pins
were checked against the local bytes. GeoSampa exports are live. Validators
also recognize canonical content, allowing response timing and ordering
differences as described in the component manifests. A later release
requires separate review. Do not automatically refresh pins.

* [Inside Airbnb](source.md). Inside Airbnb. (2026). *São Paulo, Brazil,
  detailed Airbnb listings, 2 December 2026* [Data set]. Housing Justice
  Data Lab. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  Respect the [download and republication guidance](https://insideairbnb.com/data-policies/).
  We parsed BRL, projected approximate points and counted other listings.
* [Municipal boundaries and assignment](analysis.md) and
  [supply](base.md). Prefeitura de São Paulo / SMUL / Geoinfo, GeoSampa.
  [Urban layers](urban-sources.md) credit STM / Metrô, STM / CPTM and
  SMS / SES. We grouped interchanges, measured distances and aggregated by
  district. Municipal adaptations including the GeoSampa access summary use
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
  See the [city notice](https://prefeitura.sp.gov.br/web/licenciamento/w/licen%C3%A7a-para-uso-de-dados-do-geosampa).
* The network map and © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
  data via HOT / HDX ([ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/))
  were used only for checks. [Regenerate district counts privately](urban-sources.md#reproduce-the-district-counts-locally).
  A normal branch push still distributes the historical audit.
  [Resolve redistribution obligations](urban-sources.md#redistribution-and-history)
  for both OSM and GeoSampa before sharing history.
* [Census sources](ibge-sources.md). IBGE Censo Demográfico 2022 via
  GeoSampa and Ipea censobr v1.0.0 (September 16, 2026 assets).
  Definitive sectors, geometry repairs, spatial joins, ratios and district
  sums. Municipal terms apply to GeoSampa adaptations. The federal link
  identifies the open data basis for use, without assuming a separate CC
  license for the conversions. The auxiliary Setor Censitário 2022 check
  in that manifest used SHA-256
  `678e02bfc105ca933d73cda9bd00e966273128fc4b2e5745c53477425c177fa8`.
  Only Densidade enters this build. The mirrors agree on basic counts.
  Original IBGE archive byte equivalence remains unverified.
