# São Paulo paid ITBI declarations · Sprint 6

[District maps, match quality and enriched data](spatial.md)

[Declared price validation and limits on estimation](model.md)

## Reading the Sprint 7 comparisons

**The panel describes paid residential declarations. Individual sale
estimates stay disabled in every district.** The amounts are nominal BRL
per declaration. Airbnb measures [advertised BRL per night](../airbnb-sp/spatial.md).
These samples cannot establish a rental yield, a causal location effect
or an appropriate price for a particular property.

### Which sales enter the benchmark?

[District assignment](spatial.md#geography-and-selection) retained 213,901
of 218,192 screened declarations (98.03%, 205,783 distinct properties by
SQL). All fiscal block parts must pass the status checks and fall in one
district. Of the 4,291 exclusions, 21 lacked a key match, 699 failed the
status screen and 3,571 lacked a unique covering district. Coverage measures
successful linkage. Parcel accuracy and the district mix of exclusions
remain unknown. The excluded median was R$300,000 against R$469,000 for
matches, so extending district results to the missing group risks bias.

Both ITBI views pool matched declarations across the municipality using
the same payment months, residential use and IPTU built area range as the
local selection. This reference includes the selected district and gives
each declaration one vote, including repeat sales. It can still differ in
age, condition, building mix and timing. The rate is the median of individual
amounts per built m² including common space. The district table starts with
the largest declaration counts. Below 30 declarations, keep counts visible
and hide prices for stability and disclosure. Shared buildings and repeat
sales limit precision even above that threshold.

### What do the errors mean?

[Validation](model.md) scores the same five models within each test.
Read MAE in the locally generated diagnostics from lowest to highest within a protocol.
Training excludes connected property groups represented in the test.

| Test of declared amounts | Property boost MAE | Geographic boost MAE | Geographic boost errors over 30% |
|---|---:|---:|---:|
| 41,739 March–August 2026 instruments after 146,350 training declarations through December 2025 | R$267,221 | R$212,395 | 25.68% |
| 213,901 pooled predictions across three held-out district bands | R$284,300 | R$301,296 | 41.54% |

The temporal gain reverses on spatial MAE. The spatial test can train on
later sales and overlaps the temporal test. Locally generated district diagnostics
follow geographic boosting in both, with errors hidden below 30 distinct
test properties by SQL. Changing market filters leaves validation fixed.
Eligibility depends on price, location and cadastral inputs can postdate
sales, and there is no calibrated sale interval or deployed sale model.

Historical quartiles show the middle half of observed amounts. They
cannot quantify error for a new sale or sampling uncertainty in a median.
The [Airbnb interval](../airbnb-sp/forward.md) applies only to advertised
nightly prices. The published June selection covered 88.24% of 8,575
December holdout listings against 90% nominal coverage. Neither that
result nor the radius transfers to ITBI.

## Source and scope

Prefeitura de São Paulo, Secretaria Municipal da Fazenda,
[paid ITBI-IV transactions](https://prefeitura.sp.gov.br/web/fazenda/w/acesso_a_informacao/31501),
26 November 2026 release, accessed 15 December 2026. The municipal index
offers annual XLSX and ODS from 2006, updated monthly for the current year.
The city specifically corrected 2019–21 transaction descriptions. Use the
latest two complete payment years and the current partial year for recent
history with comparable layouts. Earlier files were not ingested.

Downloaded XLSX directly from the index over HTTPS. The links below and
SHA-256 pins in `analysis/sp_itbi.py` identify the inputs.

* [2024](https://prefeitura.sp.gov.br/cidade/secretarias/upload/fazenda/arquivos/itbi/GUIAS-DE-ITBI-PAGAS-2024.xlsx)
  `7c584b3e0e47d9c66121b395ea60d3d17830fa25a08e9e2162316cb23c7e3784`
* [2025](https://prefeitura.sp.gov.br/cidade/secretarias/upload/fazenda/arquivos/itbi/GUIAS%20DE%20ITBI%20PAGAS%20%2828012026%29%20XLS.xlsx)
  `2735033e018d44c4280b22d24a69f774221fd0e441534dd4d77810f80b7a31b5`
* [2026 through October](https://prefeitura.sp.gov.br/cidade/secretarias/upload/fazenda/arquivos/itbi/GUIAS%20DE%20ITBI%20PAGAS%20%2826112026%29.xlsx)
  `50c62f751d6fba65e0d49633a8f6237a01b4138c79fc87a601eabbf6f7b4b95f`

The index has a city copyright notice. No explicit dataset redistribution
license was identified there or in workbook notes. Treat permissions as
unresolved. Keep workbooks, addresses, group keys and all derived rows
private. Share only non-identifying summaries with attribution and verify
rights before any redistribution. Other layers' licenses do not carry over.

Each row represents one paid DTI. Rural transactions and PPI installment
payments are excluded by the publisher. Unpaid or exempt transfers cannot
be inferred. A sheet identifies the payment month, with no day of payment.
The reported instrument date can precede or follow it. Recent transaction
months are right-censored and the earliest payment month misses earlier
payments. Never interpret these counts as complete market turnover.

## Rebuild and handoff

Use the same absolute private directory from every worktree. Python 3.12,
pandas and PyArrow from `requirements-analysis.txt`. One writer at a time.

```sh
umask 077
export ITBI_CACHE=/var/tmp/itbi-7b0ec8c2
# Only for a fresh directory instead of the existing cache
# export ITBI_CACHE="$(mktemp -d /var/tmp/itbi.XXXXXXXX)"
# python -m analysis.sp_itbi "$ITBI_CACHE" --fetch
python -m analysis.sp_itbi "$ITBI_CACHE"
TMPDIR=/var/tmp python -m unittest discover -s tests -p test_sp_itbi.py
ruff check analysis/sp_itbi.py tests/test_sp_itbi.py
```

For manual acquisition save the three links as `2024.xlsx`, `2025.xlsx`,
`2026.xlsx` in that directory. The actual downloads used
`curl --proto '=https' -fsSL -A 'Mozilla/5.0' --max-time 120`.
Default build is offline. No automatic retries. Allow at most two retries
for transient problems. On missing or changed inputs, schema failures or
invalid outputs stop, recover verified copies and rebuild. Never silently
repin, skip a month or fall back to stale output. The current-year file may
rotate. Temporary storage has no retention guarantee.

```python
import os
from pathlib import Path
from analysis import sp_itbi

rows = sp_itbi.load(Path(os.environ["ITBI_CACHE"]))
sales = rows.loc[rows.decision.eq("eligible")]
```

`itbi.parquet` retains every declaration. `itbi.manifest.json` records
sources, build time UTC, output digest, schema, missingness, overlapping
flags and first exclusion by month. Use `load` to check the output against
its manifest and source pins. Only the full build compares groups across
all months. Tests with ITBI_CACHE read the real files and stage an isolated
rebuild. Without it only integrity failures are exercised.

## Field guide

Read the workbooks' LEGENDA, EXPLICAÇÕES, Tabela de USOS and Tabela de
PADRÕES alongside [Fazenda FAQ 17–19](https://prefeitura.sp.gov.br/web/fazenda/w/servicos/itbi/6278).
`FIELDS` follows Excel A–AB plus unexpected AC. Text is trimmed, blanks
and unparseable numeric values become null, monetary fields are nominal
BRL. Keep original bytes to inspect anomalies.

* `payment_month` (YYYY-MM) and one-based `source_row` jointly locate a
  declaration in these pins. `date_serial` is the Excel day number,
  `transaction_date` the reported private instrument or deed date
  (calendar day, Excel origin 1899-12-30). It need not be registration,
  financing, down payment or filing date.
* `sql` is the IPTU identifier as 11 digits, preserving sector (3), block
  (3), lot (4) and check digit. `street, number, complement, bairro,
  reference, cep` are address fields including editable details, cadastral
  reference and eight-digit postal code. Bairro is free text. Keep these
  local. Group repeated properties by SQL and check `registry` (office)
  plus `registration` (matrícula or transcription number) for links
  across SQL changes. Registration alone is local to an office. Neither
  identifier guarantees a stable dwelling through splits or mergers.
* `nature` is the declared legal act. `declared_brl` is the taxpayer's
  economic consideration for the acquisition. It is self-reported.
  `vvr_brl` is a municipal reference valuation, `proportional_vvr_brl`
  applies `share_pct / 100` to that reference. `tax_base_brl` is the
  adopted calculation base (workbook describes the higher of declared
  and proportional reference values). Never reconstruct consideration
  from this rule. ITBI paid is absent. `financing, financed_brl` give
  optional financing type and principal.
* `share_pct` concerns the transmitted interest in the registered property.
  Full is 100. Before individualization even a whole apartment may appear
  as a fraction of the parent. Do not gross up a partial declaration.
  Separate IPTU entries for apartment and garage require separate DTIs.
  With one IPTU entry the declared amount combines both, even for two
  titles. No common deed ID or reliable allocation across registrations
  is supplied. Never sum, split or count DTIs as unique deeds. The target
  can include bundled parking. Same-title/day checks miss bundles across
  titles and can flag legitimate simultaneous purchases.
* IPTU attributes reflect the workbook exercise and may postdate the
  instrument. `status` describes SQL activity and building/land status.
  `land_m2` is terrain area (fractions rounded up), `frontage_m` street
  frontage in metres, `ideal_fraction` the condo land quota (unit fraction,
  typically 1 outside condos). `built_m2` covers built floors including
  allocated common areas for condos. Private floor area is unavailable.
  Do not scale built area by the land quota or substitute lot area.
  `use_code, use_description` give predominant use,
  `standard_code, standard_description` construction type/grade and
  `acc` corrected completion year, potentially changed by renovation.
* Only eligible rows have `price_cents` (nullable integer centavos of
  declared BRL), `area_m2` (cadastral built m²) and `brl_per_built_m2`
  (declared BRL divided by that area). No inference of arm's-length
  dealing, occupancy, condition, appraisal or private-area unit value.


Detailed district and declaration-level diagnostics remain in the private analysis.
