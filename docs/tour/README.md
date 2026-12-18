# São Paulo dashboard tour

[Return to the portfolio](../../README.md) · [Open the full-size Airbnb screenshot](airbnb.png)

## Airbnb · What does a typical night cost?

![São Paulo Airbnb dashboard showing 45,068 current listings, 44,172 with prices, a median of R$350 and 96 districts](airbnb.png)

Read the four cards from left to right. The first two distinguish supply
from the sample used to calculate the median. The map shows median asking
prices while the bars rank districts by priced listings. A long bar means
more observations. To compare rates, switch the ranking to median price.

This is an unedited 1340 × 1000 capture from isolated headless Chrome on
15 December 2026. The local [Streamlit entry point](../../dashboard.py)
at revision `5599e91` used the verified snapshot, default filters and no
model bundle. See the [city scrape row](../airbnb-sp/analysis.md) for
the underlying distribution.

## ITBI district comparison

**Text walkthrough.** The browser timed out before the initial overview
was ready to switch markets, so there is no verified ITBI screenshot.
The results below come from the [linked sample](../itbi-sp/README.md)
and [dashboard integration test](../../tests/test_sp_itbi_dashboard.py).

Choose **ITBI** in **Mercado**. Keep the full payment period, residential
uses and area range. In **Distrito**, select **ITAIM BIBI**.

| Overview card | São Paulo | Itaim Bibi |
|---|---:|---:|
| Paid declarations | 213,901 | 8,545 |
| Distinct properties | 205,783 | 8,153 |
| Median declared amount | R$469,000 | R$900,000 |

Switch the map to **R$ por m² construído (IPTU)**. The district median
is R$8,247.09 per built m². Each sale contributes its own rate. Common
areas count toward built area. Changing the mix of houses and apartments
can change the result, so compare the same residential use before
drawing conclusions. **Limpar filtros** restores the active market.

## Permissions checked 15 December 2026

- **Airbnb** — Inside Airbnb / Housing Justice Data Lab, São Paulo,
  2 December 2026. The [publisher’s policy](https://insideairbnb.com/data-policies/)
  identifies [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
  for public downloads and requests one-time acquisition and no mirroring.
  We filtered to current supply and aggregated positive asking prices.
  Only statistical results appear here. See the [source manifest](../airbnb-sp/manifest.csv).
- **District outlines in the Airbnb image** — Prefeitura de São Paulo /
  SMUL / Geoinfo, GeoSampa, 16 November 2026. We simplified boundaries
  and shaded districts by the displayed statistic. Under the
  [municipal notice](https://prefeitura.sp.gov.br/web/licenciamento/w/licen%C3%A7a-para-uso-de-dados-do-geosampa),
  the adapted map in the Airbnb image carries
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
  Retain attribution, link the license, describe changes and share
  adaptations on the same terms. This grant covers the map work only.
- **ITBI** — Prefeitura de São Paulo / Secretaria Municipal da Fazenda,
  [paid declarations](https://prefeitura.sp.gov.br/web/fazenda/w/acesso_a_informacao/31501),
  January 2024 through October 2026. The download page explains coverage.
  We found no explicit redistribution grant for the workbooks there.
  The ITBI walkthrough uses independently computed summaries of screened,
  district-matched declarations. No workbook extracts or keys are included.

**Demo decision** — Prefer static screenshots. A hosted copy would require
clearance for serving derived data, review of the other enrichment inputs
and any model artifacts, and a host with verified memory and privacy controls.
A public download or a map license alone cannot settle those questions.
No hosting or redistribution of input files is proposed.
