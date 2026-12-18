# Portfolio distribution scope

This separate repository contains a clean source snapshot, not the original
research history. It contains no original input workbooks, Airbnb row
exports, enriched row-level datasets, individual identifiers, train/test
assignments, or serialized estimators in its initial distribution.

## Sources and rights

- Inside Airbnb / Housing Justice Data Lab — São Paulo listings, June,
  September and December 2026. [Source and attribution](https://insideairbnb.com/get-the-data/),
  [data policies](https://insideairbnb.com/data-policies/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  Download the original files from the provider for local analysis only.
  This repository shares independently calculated aggregated results and
  does not mirror the listing data.
- Prefeitura de São Paulo / SMUL / Geoinfo — GeoSampa, district boundaries
  and municipal layers. [Municipal license notice](https://prefeitura.sp.gov.br/web/licenciamento/w/licen%C3%A7a-para-uso-de-dados-do-geosampa),
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
  The adapted district map in the Airbnb screenshot is shared under CC BY-SA
  4.0, with the city credited. Changes: filtering, district matching,
  aggregation, simplification and color shading. Other software and assets
  are not automatically subject to this map license.
- IBGE — 2022 census context via Ipea censobr; [source-specific credits](airbnb-sp/ibge-sources.md).
  Use the source manifests to acquire the required input layers yourself.
- Prefeitura de São Paulo / Secretaria Municipal da Fazenda — [paid ITBI declarations](https://prefeitura.sp.gov.br/web/fazenda/w/acesso_a_informacao/31501).
  Raw redistribution permission has not been established. No workbooks,
  declaration rows, detailed district diagnostic tables, or ITBI maps are
  distributed. The case study discusses independently calculated citywide
  research statistics, not individual records. ITBI diagnostic tables are
  rebuilt locally, verified by the dashboard and kept outside Git.
- OpenStreetMap contributors — [ODbL 1.0](https://www.openstreetmap.org/copyright).
  Historical exploratory OSM combined data and tables are not included in
  the release, and OSM features are not an input to the frozen estimator.

No source license is implied for unrelated assets. No software reuse license
has been granted by this document. Confirm ownership and relevant obligations
before making the repository public. This is not a legal clearance.

## Model distribution

The approved local model can be audited without sending the private file.
Run `python -m tools.audit_bundle` in the pinned dashboard environment.
The script verifies the known SHA-256 before deserialization and returns
structure-only results. It does not upload, rewrite, or retrain the model.
It cannot prove the absence of memorization or by itself establish legal
redistribution rights. Keep the file private until its contents and applicable
permissions are reviewed. Never execute an unverified Joblib file.

A full local dashboard requires the verified data caches; the static
walkthrough and Airbnb performance view remain available without them.
