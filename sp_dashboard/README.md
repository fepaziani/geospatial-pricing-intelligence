# Mercados de São Paulo · Airbnb e ITBI

Na raiz do projeto, use um ambiente separado (integração testada com
Python 3.12, painel Airbnb também documentado com 3.13). Escolha o
mercado na barra lateral. `dashboard.py` começa no Airbnb e `app.py`
na demonstração original de serviços. Os dois dão acesso ao ITBI.
A troca abre a visão geral e recupera os filtros de cada mercado na sessão.
Use **Limpar filtros** na barra lateral para restaurar só o mercado ativo.
Em telas pequenas, abra a barra pela seta no canto superior esquerdo.

Os mapas mantêm o município inteiro e destacam a seleção em laranja.
A escala se mantém ao trocar distritos e é recalculada ao mudar o perfil
ou o indicador. O estimador dispensa coordenadas manuais e usa um ponto observado representativo da oferta atual do distrito selecionado. Não é uma estimativa para endereço exato; o intervalo não incorpora a variação adicional dentro do distrito. Os tipos de imóvel têm rótulos em português, preservando as categorias originais do modelo.
No Airbnb, a análise espacial compartilha a seleção de
distritos, mas sempre usa a amostra municipal completa e reabre com LISA
ajustado. O distrito do estimador segue o Inside Airbnb, separadamente.
No ITBI, a visão geral e o histórico compartilham uso, mês, área válida
e distrito único. Uma seleção múltipla fica reservada à visão geral.

## Iniciar os dois mercados

Na raiz, com Python 3.12 e as dependências de `requirements-dashboard.txt`
no ambiente ativo, execute um único comando:

```sh
python -m sp_dashboard
```

Para preparar um ambiente novo, use `python -m pip install -r requirements-dashboard.txt`.
O iniciador `python -m sp_dashboard` abre `dashboard.py` via Streamlit somente em `127.0.0.1`, sem
telemetria de uso ou abertura automática do navegador. Abra a URL indicada
no terminal. O processo limita OpenBLAS, OMP e MKL a uma thread cada.
Encerre com Ctrl+C. Se o espaço temporário estiver esgotado, configure
`TMPDIR` com um diretório gravável em disco fora do Git antes de iniciar.

Os caminhos persistentes abaixo partem de
`$HOME/.local/share/service-pricing-portfolio`, fora do Git.

| Variável | Subcaminho | Arquivos |
| --- | --- | --- |
| `SP_CACHE` | `sp-2026-12-02` (padrão) | `listings.csv.gz`, `enriched.csv.gz`, `enriched.manifest.json`, `distritos.geojson` |
| `ITBI_DASHBOARD_CACHE` | `itbi-7b0ec8c2` (padrão do iniciador) | `itbi_geo.manifest.json`, `itbi_geo.parquet`, `distritos.geojson` |
| `SP_BUNDLE` | `models/sp-aca03/frozen/bundle.joblib` (padrão com SHA-256 fixado) | Pacote do estimador Airbnb |

Use diretórios privados (modo 700). Para usar outras cópias verificadas,
exporte caminhos absolutos antes de iniciar. Remova as variáveis com
`unset SP_CACHE ITBI_DASHBOARD_CACHE` para voltar aos padrões.
**Joblib pode executar código.** Sem configuração explícita, o painel carrega apenas o pacote conhecido quando seu SHA-256 coincide com o valor fixado. Use `SP_BUNDLE=""` para desabilitar a inferência. Para outro pacote, configure `SP_BUNDLE` explicitamente somente se confiar na procedência.

Confira os avisos no terminal e restaure apenas os arquivos indicados
a partir da cópia verificada. Reinicie depois de corrigir a configuração.
A verificação inicial de presença e acesso não substitui a validação
pelos carregadores ao abrir a seção. Sem uma base, selecione o outro
mercado ou consulte os diagnósticos disponíveis. Sem o pacote, só o
estimador de diária fica indisponível.

## Airbnb

Siga o [preparo da base](../docs/airbnb-sp/README.md) e a
[verificação da amostra](../docs/airbnb-sp/properties.md). O painel só lê
arquivos locais. A oferta usa a coleta atual e mantém os anúncios sem
preço. A distribuição usa apenas diárias positivas em reais. Os preços
não comprovam reservas ou pagamentos.

## ITBI · execução local

Confira os [SHA-256 e créditos](../docs/itbi-sp/spatial.md#private-handoff-and-reproduction)
e as [restrições de uso](../docs/itbi-sp/README.md#source-and-scope).
Mantenha as linhas e chaves em ambiente privado.

Em ITBI, confira 213.901 declarações com distrito. Selecione ITAIM BIBI
e confira 8.545 declarações e mediana de R$ 900.000. O mapa permite
alternar volume, valor declarado e mediana das taxas individuais por m²
construído do IPTU (inclui áreas comuns). Os filtros usam mês de
pagamento, uso, distrito e área. Abaixo de 30 declarações, os preços
ficam ocultos. Volte ao Airbnb para consultar diárias anunciadas.

`itbi_data.py` verifica `itbi_geo.manifest.json` e usa o carregador
validado de `itbi_geo.parquet` com oito colunas. O mapa usa
`distritos.geojson` do mesmo diretório. Sem a geometria, a tabela
continua disponível. Sem as vendas, ainda é possível consultar
`diagnósticos locais verificados em `ITBI_DASHBOARD_CACHE/diagnostics/`. Gere-os com `python -m analysis.sp_itbi_model "$ITBI_DASHBOARD_CACHE" "$ITBI_DASHBOARD_CACHE/diagnostics"`. Sem esses arquivos, o painel informa a indisponibilidade.
O estimador exibe o [diagnóstico retrospectivo](../docs/itbi-sp/model.md)
e quartis históricos por distrito e faixa de área entre 10 e 1.500 m².
Os testes são fixos. Os erros distritais exigem 30 SQLs distintos no
teste. A estimativa individual está desativada em todos os distritos.
Somente o Airbnb lê `SP_BUNDLE`.

### Testes locais

Encerre o servidor antes dos testes. Execute cada comando separadamente.
Para o teste Airbnb com dados reais, use os caminhos acima e
`SP_BUNDLE` com o [pacote local confiável](../README.md#pacote-do-estimador).
Um arquivo joblib pode executar código. Deixe as demais variáveis de
testes de snapshots desativadas.

```sh
# Os testes criam diretórios privados temporários fora do checkout.
export TMPDIR=/var/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m unittest tests.test_sp_startup tests.test_sp_map_cache tests.test_sp_dashboard -v
base="$HOME/.local/share/service-pricing-portfolio"
ITBI_DASHBOARD_CACHE="$base/itbi-7b0ec8c2" python -m unittest tests.test_sp_itbi_dashboard -v
unset ITBI_DASHBOARD_CACHE
SP_CACHE="$base/sp-2026-12-02" SP_SMOKE=1 python -m unittest tests.test_sp_dashboard_integration -v
python -m unittest discover -s tests
```

Em caso de falha de integridade, pare e recupere a cópia verificada.
O painel não baixa nem reconstrói dados. Para falhas transitórias, faça
no máximo duas novas tentativas.

## Contrato de integração

- Cada arquivo `estimator.py`, `spatial.py` e `performance.py` deste pacote
  expõe `render() -> None`. O painel importa só a seção selecionada e
  fornece navegação, título, data e estilo. Prefixe as chaves dos widgets
  e gráficos com o nome do módulo. Trate entradas ausentes na própria seção.
- `from sp_dashboard import data, ui`. Use `data.cache_dir()` para resolver
  SP_CACHE. `data.load_listings()` retorna uma cópia do inventário completo
  de `analysis.sp_properties.load_properties` a partir de `listings.csv.gz`,
  `enriched.csv.gz` e `enriched.manifest.json`. Use `rows.is_current` para
  oferta e `rows.eligible` com `target_brl` para preços.
  `data.load_districts()` lê `distritos.geojson` com `analysis.sp_spatial.districts`
  e retorna uma série de polígonos em EPSG:31983. Os caches são separados
  por diretório e datas de modificação. Capture `data.INPUT_ERRORS` na leitura.
- `ui.brl(valor)` e `ui.count(n)` formatam números. Use `ui.TEAL`, `ui.BLUE`
  e `ui.chart(plot, key=..., alt=...)` com Altair. Envie só agregados.
  `sp_dashboard.maps.district_map(shapes, table, value=..., title=..., tooltips=...)`
  devolve um gráfico Altair. Indexe a tabela pelo código textual
  `district_code`, inclua `Distrito`, indique em `value` a coluna numérica
  e passe, por exemplo, `["Distrito:N", "Preços:Q"]` em `tooltips`.
  A simplificação de 15 m é só visual. Para calcular áreas, use os originais.
- Nos testes, herde de `tests.sp_dashboard_fixtures.DashboardCase`.
  O método `render()` roda o AppTest com SP_CACHE temporário e verifica
  exceções. Use `self.use_listings()`, `self.use_districts()` e
  `self.observe_charts()` antes da primeira renderização. As funções
  `listings()` e `districts()` fornecem casos sintéticos reduzidos.
  Selecione a seção com `self.app.radio[0].set_value("Análise espacial")`
  e chame `self.render()` de novo.
