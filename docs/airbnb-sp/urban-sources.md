# Urban source manifest and selection

Companion to [the access measures](urban.md) and [base attribution](base.md).
All downloads on 2026-12-15 UTC. Use the private copies for reproducibility.
No raw files or listing-level derivatives are distributed here.

## GeoSampa

Prefeitura de São Paulo / SMUL / Geoinfo distributes the following layers.
The [municipal notice](https://prefeitura.sp.gov.br/web/licenciamento/w/licen%C3%A7a-para-uso-de-dados-do-geosampa)
specifies [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Credit the city and named authors, retain the license link, identify changes
(selection, merging, distances and district aggregation) and share adaptations
under the same terms. The GeoSampa district summary here follows those terms.
Check upstream rights separately before republishing third-party inputs.
Inside Airbnb / Housing Justice Data Lab supplied the listing locations
under CC BY 4.0 with a request against republication.

WFS 2.0 GetFeature, GeoJSON in EPSG:31983. Substitute each type below
for `estacao_metro` in the [exact request](https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=geoportal:estacao_metro&srsName=EPSG:31983&outputFormat=application%2Fjson).
Matched and returned totals agreed. Dates are latest catalog revisions
except parks, where only the catalog change date is given. The service is
live and cannot certify the file was identical on the listing date.
The local manifest records URLs and raw hashes. `sp_urban.LAYERS` pins
content after dropping the export timestamp and sorting features by ID.

| Type and catalog | Author | Date | Records | Raw SHA-256 |
|---|---|---|---:|---|
|[estacao_metro](https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/2ddfddf7-f9e1-4c61-bd1a-f9ed78ae948a)|STM / Metrô|2026-12-02|103|4060e7c6e5163a1c0269b0185a34e40ca7878089ff8023dffb4e5e45e01cb8c4|
|[estacao_metro_projetada](https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/3253d15c-6aff-443f-8925-31e311fcd23e)|STM / Metrô|2026-12-02|132|5fcd1c52db41d81bac40756c6316991e23dddf1aadd5908443f67b1ee5df516e|
|[estacao_trem](https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/6ee9af1d-d343-4fd2-b2ab-18d4a6556aba)|STM / CPTM|2026-01-15|109|2e7b3b0d1c79ffde9c5b904a13c1391d04b2221b6766704c3ce1b17f46a373fa|
|[equipamento_saude_hospital](https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/e3e341c9-d9f1-44ca-8ade-a0892024a292)|SMS / SES|2026-11-19|104|805be2a715dfc63ff188a0f34c8599d759419c18cd3c71216efb1c4520f6bb48|
|[equipamento_shopping_center](https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/247ecb5a-c6ba-4fa4-9eeb-9c1429776b05)|Abrasce|2026-05-29|56|f39ebb3fc9605d4537bc475f485f6bde270c228aadb2b9d096599455a6e8fd31|
|[GEOSAMPA_cadparcs_parque_unidade_conservacao](https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/48f702b4-f2ea-42f4-bacd-5682ae1731e2)|SVMA / DPA|2026-10-27|376|8c0390129e0cb547b587e5aecae852d82f020b7ac6ca8bce7cc3b501f5ae1ef7|

The last two layers were inspected only. Shopping polygons describe selected
mall lots, with no reliable public entrance or general retail coverage.
Of the park and conservation polygons, 213 have proposed status and five
are under implementation. Even among the 116 marked Parque - SVMA,
a nearby perimeter may be fenced. Both would need entrance validation.

The [official network PDF](https://www.metro.sp.gov.br/wp-content/uploads/2026/07/mapa-da-rede.pdf)
is dated July 2026, SHA-256
`28e76520e822523e4ec4455c70b84da4e5811f557f7f911beceafb1e7c9d0bc2`.
Used for comparison only. No map reproduction.

## OpenStreetMap audit

OpenStreetMap (© [contributors](https://www.openstreetmap.org/copyright),
[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)) was explored
separately but is not an input to the released feature pipeline or the
frozen nightly-price model. The experimental database and combined
district tabulations are not distributed in this portfolio snapshot.
