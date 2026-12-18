# São Paulo citywide supply, 2 December 2026

## Local build

Run from a checkout root with the project requirements (NumPy comes with pandas).
Use one private directory **outside every checkout** and pass its absolute path
unchanged in each worktree. The current temporary cache is
`/tmp/sp-8c8a9041`. Reuse it while available. For a new cache only, set
`export SP_CACHE="$(mktemp -d)"` and either copy the two verified files there
or run `python -m analysis.sp_base "$SP_CACHE" --fetch` once.

```sh
umask 077
export SP_CACHE=/tmp/sp-8c8a9041
python -m analysis.sp_base "$SP_CACHE"
python -m unittest discover -s tests -p test_sp_base.py
ruff check analysis/sp_base.py tests/test_sp_base.py
```

The default is offline. The two snapshot tests require SP_CACHE and use no
network. Without it the small fixtures run alone. The build takes about 11 s
here (Python 3.13.5, pandas 3.1.2). Only one writer per layer at a time.
Never commit or publish cache contents, including row-level features.

Both HTTPS URLs in `analysis/sp_base.py` returned HTTP 200 on HEAD on
2026-12-15 UTC (14 December local). The existing files matched both original
raw SHA-256 pins. Reuse [the source manifest and field definitions](source.md)
and [the WFS request, content pin and projection checks](analysis.md).
The loaders enforce the pinned gzip, strict CSV layout and required fields,
and the municipal hash, CRS and code checks. The WFS content hash tolerates
response timestamp and ordering changes. A changed live vintage, invalid
schema or corrupt cache must stop the run. Recover the pinned bytes or
review a new snapshot separately. Never replace a pin just to pass a check.

* Inside Airbnb / Housing Justice Data Lab, São Paulo detailed listings,
  2026-12-02, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  [Publisher guidance](https://insideairbnb.com/data-policies/) asks for
  attribution, one download and no republication. Changes include parsing
  BRL centavos, projecting approximate locations and counting peers.
* Prefeitura do Município de São Paulo / SMUL / Geoinfo, GeoSampa Distrito,
  2026-11-16 update, [municipal notice](https://prefeitura.sp.gov.br/web/licenciamento/w/licen%C3%A7a-para-uso-de-dados-do-geosampa),
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
  Credit the city and observe share-alike for shared adaptations. See
  [layer metadata](layers.md). We assigned points and estimated outer-edge exposure.

## Shared layer contract

Import from `analysis.sp_base`. Pass a pathlib.Path for cache.
`acquire(cache, filename, url, validate, fetch=False)` returns the result of
`validate(path)` on a hit or after staging an explicitly requested download.
Validators must raise on hash or schema drift. Use distinct raw names.
`load_base(cache)` verifies both inputs and returns the typed DataFrame.
`build(cache)` also writes base and competition, returning the typed base.
Each layer has a UTF-8 `<name>.csv.gz` and `<name>.manifest.json`.
The manifest carries snapshot, CRS, UTC build time, columns in order, row
count, compressed SHA-256, source records (file, url, sha256, credit, license,
vintage) and a dictionary keyed by every column. Use a unique Python identifier
for each layer. Reserve base, competition and listings.

```python
from analysis.sp_base import load_base, read_features, write_features

rows = load_base(cache)
peers = read_features(cache, "competition", rows.id)
joined = rows.merge(peers, on="id", validate="one_to_one")
# For another layer with complete ID coverage, including missing measurements
# write_features(cache, name, frame, rows.id, dictionary, sources)
```

Keys are decimal **text**. Never join by position or floating-point ID.
Readers check the file against its local manifest and the supplied ID universe,
returning all strings with empty fields preserved. Cast measures explicitly.
These sidecars check consistency in a trusted private cache. Source pins live
in code. Use `points(*records)` from test_sp_base in unittest discovery for
small projected fixtures and TemporaryDirectory for offline file tests.

* **base** retains the 13 original text fields in `airbnb_sp.FIELDS`, including
  host ID, source, scrape ID, both row dates and coordinate text. Full host
  metadata remains in the pinned gzip. Adds nullable integer cents, x_m and
  y_m (EPSG:31983), assignment, district_code (text), district and near
  (boolean within 150 m of any district edge). All 46,621 unique IDs matched
  across 96 districts, with 16,640 hosts, 10,877 near, 44,492 positive prices
  and 2,129 blanks. Keep price and cents out of neighborhood features.
* **competition** contains id, nearest_m (unbounded nearest other, blank
  for a singleton) and five columns per suffix 250, 500, 1000 in metres.
  count_R includes every other listing within the inclusive Euclidean disk,
  including same-host, previous-scrape, unpriced and colocated peers.
  comparable_count_R requires exact room type and accommodates. density_R
  and comparable_density_R divide those counts by full disk area in km².
  host_hhi_R sums squared host shares of all peers, 1 for one host and
  blank for no peers. Host IDs need not represent distinct owners.
  A 500 m grid limits candidate pairs. Only isolates beyond 1 km require
  a full nearest scan. Tests compare 24 systematically spaced rows to
  exhaustive distances, peer counts, comparables and host shares.

## Interpretation and edge sensitivity

[Voltes-Dorta and Inchausti-Sintes](https://doi.org/10.1177/1354816619898075)
study how spatial competition varies with product differentiation in Bristol.
The [open Python spatial regression chapter](https://geographicdata.science/book/notebooks/11_regression)
uses capacity, room categories and geography in a hedonic rental analysis.
These motivate testing several distances and holding type and capacity fixed.
The radii are exploratory. Local density can also reflect visitor demand,
and observed listings do not establish availability or independent competitors.

| m | zero peers | median / P95 / max peers | zero comparable | median comparable | median HHI | edge rows | median peers edge / interior |
|---:|---:|---:|---:|---:|---:|---:|---:|
|250|639|155 / 673 / 990|3,411|40|0.0369|94|1 / 156|
|500|196|481 / 1,726 / 2,233|1,980|108|0.0182|168|5 / 483|
|1000|53|1,551 / 4,049 / 5,203|979|293|0.0075|364|12 / 1,561|

Presence alone saturates even at 250 m (98.6%). Counts retain variation.
Nearest distance has a median of 8.11 m and **19,038 exact zeros**.
[Location displacement](https://insideairbnb.com/data-assumptions/) of about
150 m per endpoint can change close rankings and disk membership. Retain
zeros and compare scales before interpreting fine differences.

District borders never truncate counts. City limits can omit competitors and
depress full-disk density, especially in already sparse areas. The table
flags centers within R of the estimated outer edge. It cannot isolate how
much of the gap is due to missing cross-border supply. Narrow seams split the
raw district union into ten pieces. For this diagnostic alone, close seams
by expanding and shrinking 1 m and ignore interior holes. Repeating at 5 m
gave the same edge counts. Original polygons remain unchanged for assignment.
Reproduce after building with optional Shapely 2.2.0 in an analysis environment.

```python
import json, os
from pathlib import Path
import pandas as pd
import shapely as sh

cache = Path(os.environ["SP_CACHE"])
def read(name):
    return pd.read_csv(cache / f"{name}.csv.gz", dtype={"id": str}).set_index("id")

df = read("base").join(read("competition"), validate="1:1")
layer = json.loads((cache / "distritos.geojson").read_bytes())
city = sh.union_all([sh.geometry.shape(f["geometry"]) for f in layer["features"]])
city = city.buffer(1).buffer(-1)
lines = sh.get_exterior_ring(sh.get_parts(city))
segments = []
for ring in lines:
    xy = sh.get_coordinates(ring)
    segments.extend(sh.linestrings(list(zip(xy[:-1], xy[1:]))))
tree = sh.STRtree(segments)
p = sh.points(df.x_m, df.y_m)
edge = sh.distance(p, tree.geometries[tree.nearest(p)])
print(len(lines), df.nearest_m.median(), (df.nearest_m == 0).sum())
for r in (250, 500, 1000):
    n, c = df[f"count_{r}"], df[f"comparable_count_{r}"]
    print(r, (n == 0).sum(), n.median(), n.quantile(.95), n.max(),
          (c == 0).sum(), c.median(), df[f"host_hhi_{r}"].median(),
          (edge <= r).sum(), n[edge <= r].median(), n[edge > r].median())
```
