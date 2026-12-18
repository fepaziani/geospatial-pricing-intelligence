# Geospatial Pricing Intelligence | São Paulo

**How much should location influence a price benchmark?** A host can compare advertised nightly rates with similar listings. A housing analyst can compare declared sale amounts across districts. The harder question is whether those patterns travel to new places.

In São Paulo, adding geography cut the average absolute error on later sale declarations by **R$54,826**. In districts held out of training, it raised error by **R$16,996**. The dashboard therefore offers historical comparisons and keeps individual sale estimates disabled.

[Recruiter walkthrough](#a-90-second-walkthrough) · [Evidence](#what-the-tests-show) · [Run locally](#run-locally) · [Data and rights](docs/tour/README.md)

## A 90-second walkthrough

**1 · Read the denominator.** In the Airbnb overview, **45,068** listings were current on 2 December 2026. Only **44,172** had a positive asking price. The median was **R$350 per night** and the middle half ranged from R$261.50 to R$460. The ranking starts with the most priced listings. Use the sorting control to rank by median instead. [Source table](docs/airbnb-sp/analysis.md)

![Airbnb overview with current supply, priced listings, nightly median, district map and ranking by priced listing count](docs/tour/airbnb.png)

**2 · Compare like with like.** Choose a district under **Distrito**, then set accommodation type, minimum guests and bedrooms. The municipal comparison includes that district and uses the same profile. Orange outlines show the selection. The map scale stays fixed as you move between districts. Groups with 1–29 prices get a small-sample warning.

**3 · Change the question.** In **Mercado**, choose **ITBI**, the municipal property transfer tax. The [matched sample](docs/itbi-sp/README.md) covers 213,901 paid residential declarations from January 2024 through October 2026. The citywide median was **R$469,000 per declaration**. Select **ITAIM BIBI** with other filters unchanged to see [8,545 declarations and a R$900,000 median](docs/tour/README.md#itbi-district-comparison). Compare by payment month, residential use and built area before interpreting the gap.

**4 · Decide what to quote.** Open **Estimador de venda** to inspect historical quartiles and validation errors. The middle half of observed prices describes market spread. A prediction interval has a different purpose, and the Airbnb test below shows how often it covered a future asking price.

[Full-size screenshot, credits and demo feasibility](docs/tour/README.md) · [Portuguese controls and recovery guide](sp_dashboard/README.md)

## What the tests show

### Sale declarations · Does geography generalize?

Both boosted tree models used the same test rows within each comparison. Mean absolute error (MAE) is the average size of a miss in nominal reais. Lower is better.

| ITBI test | Declarations | Property features | With geography | Change in MAE |
|---|---:|---:|---:|---:|
| Later instruments, March–August 2026 | 41,739 | R$267,221 | R$212,395 | −R$54,826 |
| Three held-out district bands, pooled | 213,901 | R$284,300 | R$301,296 | +R$16,996 |

The forward test trained through December 2025. Even there, **25.68%** of geographic model errors exceeded 30% of the declared amount. The spatial test can use later transactions and overlaps the forward sample. Each test excludes connected property groups from its training set. Cadastral features may postdate a sale and there is no calibrated sale interval. [Validation design](docs/itbi-sp/model.md)

### Nightly rates · How much uncertainty remains?

- **Local patterns.** Neighboring districts had similar median rates (global Moran’s I = 0.359). Five local signals appeared before correction. **None of 96** survived the Benjamini–Hochberg adjustment at 5%. The [spatial analysis](docs/airbnb-sp/spatial.md) uses the full city sample even when districts are selected.
- **Future prices.** The boosted model selected in June had **R$137.89 MAE** on 8,575 December listings held out by listing ID. Its nominal 90% interval covered **88.24%**, with mean width R$416.56. Hosts and locations could overlap. These [published results](docs/airbnb-sp/forward.md) describe that frozen experiment. A local model file needs independent provenance.

## How the dashboard works

```text
Inside Airbnb + GeoSampa ──► current supply with price flags ──────────┐
                                                                       │
Fazenda ITBI workbooks ──► residential screen ──► district matches ─────┤
                                                    ▲                  │
GeoSampa districts and fiscal blocks ────────────────┘                  ▼
                                                        Private market snapshots
                                                                   │
Published validation tables ────────────────────────────► dashboard.py
Trusted Airbnb bundle (optional) ───────────────────────► sp_dashboard
                                                                   │
                                                         Local Streamlit UI
```

[Offline analysis](analysis/) verifies source files, applies eligibility rules and builds separate snapshots. The [dashboard](dashboard.py) loads each market locally. It reuses [simplified district geometry](sp_dashboard/maps.py) and recalculates summaries as filters change. Published model tests stay fixed.

- **Supply.** The [Airbnb loader](docs/airbnb-sp/properties.md) removes 1,553 previous listings from 46,621 records. The 896 current listings without prices still count toward supply. Approximate coordinates can change district assignment near boundaries.
- **Sales.** [Fiscal block matching](docs/itbi-sp/spatial.md) resolved 98.03% of 218,192 screened declarations. The excluded 4,291 had a lower median of R$300,000, so selection may bias district comparisons. Repeat sales count separately. The rate per m² uses each declaration’s IPTU built area, which includes common areas. The dashboard hides prices below 30 declarations and district errors below 30 distinct test properties.
- **Interpretation.** Asking prices reveal neither bookings nor revenue. Paid declarations omit exempt and unpaid transfers, and payment months can differ from sale dates. Combining these markets cannot establish rental yield or a causal neighborhood premium.

## Run locally

Use Linux and Python 3.12 from the checkout root. In a fresh checkout, create an isolated environment once. Skip this block if you already have a compatible environment.

```sh
umask 077
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dashboard.txt
```

In the active environment, run the following command. The launcher binds to 127.0.0.1, limits numerical libraries to one thread and prints the URL. Open it locally. Stop with Ctrl+C.

```sh
python -m sp_dashboard
```

**Without local datasets**, use the walkthrough above and the Airbnb model-performance view. The full market filters, maps, comparables, and ITBI diagnostics require locally rebuilt inputs; the app never silently substitutes synthetic observations. The app checks local inputs and does no downloading or training. With only one snapshot, switch to its market.

### Prepare the market views

Keep private directories outside Git with mode 700. The launcher resolves these defaults under `$HOME/.local/share/service-pricing-portfolio/`. To use a different verified copy, export the variable as an absolute directory path before startup.

| Variable | Default directory | Files needed for the full overview |
|---|---|---|
| `SP_CACHE` | `sp-2026-12-02` | `listings.csv.gz`, `enriched.csv.gz`, `enriched.manifest.json`, `distritos.geojson` |
| `ITBI_DASHBOARD_CACHE` | `itbi-7b0ec8c2` | `itbi_geo.parquet`, `itbi_geo.manifest.json`, `distritos.geojson` |

Prefer verified copies. If inputs are missing, review the [source terms](docs/tour/README.md) and work in fresh private directories with one writer. Use the analysis environment specified by each recipe.

1. **Airbnb.** Match the [nine pinned inputs](docs/airbnb-sp/manifest.csv) from Inside Airbnb / Housing Justice Data Lab, GeoSampa and IBGE via Ipea censobr. Follow the [acquisition and offline build](docs/airbnb-sp/README.md#rebuild-offline) in order, fetching missing files only. Check the [current sample](docs/airbnb-sp/properties.md) before launching.
2. **ITBI.** Save the [Fazenda workbooks](docs/itbi-sp/README.md#source-and-scope) as `2024.xlsx`, `2025.xlsx` and `2026.xlsx`. Follow the [screening recipe](docs/itbi-sp/README.md#rebuild-and-handoff), then the [geographic build and checksums](docs/itbi-sp/spatial.md#private-handoff-and-reproduction) for the shared layers and three fiscal block pages. Use your private build directory for `ITBI_CACHE` throughout and point `ITBI_DASHBOARD_CACHE` at the verified result.
3. **Stop on drift.** Live layers can change. If a hash, schema or completeness check fails, recover the verified inputs before continuing. Never silently replace pins. Allow at most two retries for transient failures. Restart after changing paths or files.

<a id="pacote-do-estimador"></a>
### Optional Airbnb estimator

When `SP_BUNDLE` is unset, the dashboard checks the known local frozen bundle at `~/.local/share/service-pricing-portfolio/models/sp-aca03/frozen/bundle.joblib` against its pinned SHA-256 before deserialization. **Loading joblib can execute code.** Explicit overrides must be trusted by the user; set `SP_BUNDLE=""` to disable inference. The estimator uses a representative observed location for the chosen district, not an exact address. See the [dated inventories](docs/airbnb-sp/snapshots.md) and [freeze protocol](docs/airbnb-sp/forward.md). The estimator defaults to a strict property profile. The historical fixed-coordinate [Bela Vista example](docs/airbnb-sp/prediction.md) requires clearing that restriction.

### Verify the setup

Stop the server first. Use disk-backed temporary storage outside Git. Run the suites sequentially. Private checks skip when their inputs are unset. The [integration guide](sp_dashboard/README.md#testes-locais) covers the optional snapshot tests.

```sh
export TMPDIR=/var/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m unittest tests.test_sp_startup tests.test_sp_map_cache tests.test_sp_dashboard
python -m unittest tests.test_sp_itbi_dashboard
```

## Distribution boundary

This is a clean portfolio snapshot of the independently developed application,
not a mirror of the private research repository. No raw listings, individual
ITBI declarations, property/host IDs, historical Git objects, trained bundle,
or individual train/test assignments are distributed in this initial snapshot.
The Airbnb screenshot is an aggregate demonstration credited in
[the tour](docs/tour/README.md). The ITBI citywide figures in this README are
independently computed research summaries, not workbook extracts. Detailed ITBI
district tables and maps are not distributed; generate the diagnostics locally:

```sh
python -m analysis.sp_itbi_model "$ITBI_DASHBOARD_CACHE" "$ITBI_DASHBOARD_CACHE/diagnostics"
```

See [asset rights and release scope](docs/release-scope.md). No software
reuse license has been selected; source is provided for portfolio review,
with third-party material subject to its own terms.

## Original service pricing demo

The independent [Service Pricing Lab](app.py) uses **72 synthetic quotes** across six service-region segments. In the active dashboard environment run `python pricing.py --cost 100` for one shared cost or `python -m streamlit run app.py --server.address 127.0.0.1` for segment costs, fee and margin sensitivity, and CSV export. The standalone service demo also supports Python 3.10+ with [requirements.txt](requirements.txt).

It rejects duplicate providers within a segment, filters interquartile-range outliers and requires at least three retained quotes. Aggressive, balanced and premium strategies use the 25th, 50th and 75th percentiles, apply the floor `cost / (1 - target margin - revenue-based fees)` and round up to R$5. Mixed scopes can distort the filter. Evidence labels are descriptive and the floor guarantees neither demand nor profit.

This portfolio reconstruction contains no original client deliverables or evidence of realized savings. The original private research history is not included in this snapshot. The code is made available for review; no license granting third-party software reuse has been selected.
