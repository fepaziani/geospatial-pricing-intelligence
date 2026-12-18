# Census source manifest for São Paulo

Retrieved 2026-12-15 UTC. Use IBGE Censo Demográfico 2022, **definitive
sectors**, territorial reference 31 July 2022. See the [IBGE mesh and
documentation](https://www.ibge.gov.br/estatisticas/sociais/populacao/22827-censo-demografico-2022.html?edicao=41851&t=resultados)
and [second release of universe aggregates](https://www.ibge.gov.br/estatisticas/sociais/trabalho/22827-censo-demografico-2022.html?edicao=41852&t=resultados).
The direct IBGE FTP hosts timed out over HTTPS. We used the city's projected
IBGE mesh and Ipea's public conversion of the universe tables. Verification
is by exact keys and counts across publishers, plus area and geometry checks.
We have no byte comparison with IBGE's own GeoPackage or CSV archives.

## Downloads and pins

The build requires the two [base inputs](base.md) and three more files.
All downloads stay in the private cache. The generated ibge.manifest.json
records raw hashes, URLs and credits for all five. Analysis code checks
the Parquet bytes and canonical WFS features on every read.

* [GeoSampa Densidade Demográfica 2022](https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=geoportal:densidade_demografica&srsName=EPSG:31983&outputFormat=application%2Fjson)
  as `densidade.geojson`, EPSG:31983. Raw SHA-256
  `049e5495eec25afd2e6850d32a008257ece136dcda060c1fc4d323955fbdd449`.
  Sort features by cd_original_setor_censitario and hash UTF-8 Python
  json.dumps with sort_keys=True, excluding the response envelope and its
  changing timestamp. Pin `b9785a31587ae5738e39afd11a54fe77dc078b4bf3bdb272506bc93953485fb5`.
* [Ipea censobr Basico](https://github.com/ipea/censobr_prep_data/releases/download/v1.0.0/2022_tracts_basico_v1.0.0.parquet)
  as `2022_tracts_basico_v1.0.0.parquet`, SHA-256
  `98b42c2816d1b4be05e6c91c0b9745ec46c9f1b2d27140d8284ba6d283f89c29`.
* [Ipea censobr ResponsavelRenda](https://github.com/ipea/censobr_prep_data/releases/download/v1.0.0/2022_tracts_responsavelrenda_v1.0.0.parquet)
  as `2022_tracts_responsavelrenda_v1.0.0.parquet`, SHA-256
  `7e358e021f905c3ed4755934febe71585a8d64d1ae2926ef6d82a4775cc48f4e`.

Both Parquets come from the 16 September 2026 v1.0.0 assets. The
[IBGE download list](https://www.ibge.gov.br/estatisticas/sociais/populacao/22827-censo-demografico-2022.html?edicao=41852&t=downloads)
shows the responsible-person update of 8 May and a subsequent general
archive update on 21 October 2026. These pins identify a reproducible
edition. Reconcile revisions before switching editions. For code meanings
we checked the Basico and ResponsavelRenda sheets in
[Ipea's dictionary](https://github.com/ipea/censobr_prep_data/releases/download/censo_docs/2022_dictionary_tracts.xlsx)
(SHA-256 `59feb169f142189af91d3afbbe279c51aa8fa3d54f2828c0fc186f46c6373d10`).
Only documented variables were used. The separate Preliminares and sample
products are excluded.

## Identity checks

* [GeoSampa Setor Censitário 2022](https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=geoportal:setor_censitario_2022&srsName=EPSG:31983&outputFormat=application%2Fjson)
  served as an independent layer check at retrieval. All 27,301 keyed
  polygons are topologically equal to those in Densidade after make_valid
  on both sides. Only Densidade is needed for rebuilds. Three rings
  self-intersected in Densidade (355030842000772, 355030857000168,
  355030858000491). Shapely make_valid yielded valid polygons for all,
  with projected areas within 0.1% of the supplied m².
* Filter both national tables to code_muni 3550308. CD_SETOR comes stored
  as a double. Require exact conversion to integer and then 15-digit text
  with the city prefix. All codes lie below 2⁵³. Both WFS count keys equal
  the original sector key. The basic table and mesh have identical unique
  keys. All 27,301 V0001 and V0002 values match qt_populacao and qt_domicilio
  respectively. Published areas agree within 0.051 m² after unit conversion.
  All 26,889 income keys are unique and correspond exactly to populated
  tracts. A missing income row never removes a polygon.

## Rights and attribution

Credit IBGE, Censo Demográfico 2022, via [Ipea censobr](https://github.com/ipea/censobr)
and Prefeitura do Município de São Paulo / SMUL / Geoinfo, GeoSampa.
[IBGE open data policy](https://www.ibge.gov.br/acesso-informacao/dados-abertos.html)
and [Law 14.129/2021, article 29](https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/lei/l14129.htm#art29)
support use of these public aggregates subject to data protection. The federal
link in the manifest identifies that basis for use. No separate CC grant
is assumed for Ipea's files. The [municipal notice](https://prefeitura.sp.gov.br/web/licenciamento/w/licen%C3%A7a-para-uso-de-dados-do-geosampa)
specifies [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Identify geometry repair, spatial joins, ratios and aggregation as changes
and keep share-alike for shared municipal adaptations, including the
[district audit](ibge-districts.csv). Observe the [base credits and
Inside Airbnb restrictions](base.md). Keep raw and listing-level data
private. These statistical boundaries confer no legal boundary evidence.
