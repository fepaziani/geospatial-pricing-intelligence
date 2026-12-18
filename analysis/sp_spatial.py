"""Projected area summaries and permutation diagnostics."""

import argparse
import json
from dataclasses import dataclass
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh

from analysis import airbnb_sp, sp_properties


@dataclass
class Moran:
    global_i: float
    p: float
    local: pd.DataFrame
    islands: list


def moran(values, polygons, *, permutations=9999, seed=20261202):
    """Test an area-indexed Series against matching projected polygon Series.

    Omit missing values and then islands. Return Global I, two-sided p,
    local diagnostics and island keys. See docs/airbnb-sp/spatial.md.
    """
    if not values.index.is_unique or not polygons.index.is_unique:
        raise ValueError("Expected unique area keys")
    values = values.dropna().sort_index()
    shapes = polygons.loc[values.index].to_numpy()
    adjacency = sh.dwithin(shapes[:, None], shapes, 1)
    np.fill_diagonal(adjacency, False)
    used = adjacency.any(axis=1)
    islands = values.index[~used].tolist()
    values = values[used]
    adjacency = adjacency[used][:, used]
    w = adjacency / adjacency.sum(axis=1, keepdims=True)
    x = values.to_numpy(dtype=float)
    if len(x) < 3 or not np.isfinite(x).all() or x.std() == 0:
        raise ValueError(
            "Need at least three non-isolated areas and varying finite values"
        )
    z = (x - x.mean()) / x.std()
    lag = w @ z
    local = pd.DataFrame(index=values.index)
    local["I"] = z * lag
    local["quadrant"] = [
        "tie" if a * b == 0 else ("H" if a > 0 else "L") + ("H" if b > 0 else "L")
        for a, b in zip(z, lag, strict=True)
    ]
    if permutations < 1:
        raise ValueError("Need positive permutation count")
    rng = np.random.default_rng(seed)
    n = len(z)

    def draws(pool):
        return rng.permuted(np.broadcast_to(pool, (permutations, len(pool))), axis=1)

    def probability(observed, simulated, expected):
        threshold = abs(observed - expected)
        deviations = abs(simulated - expected)
        extreme = (deviations >= threshold) | np.isclose(
            deviations, threshold, rtol=1e-12, atol=1e-14
        )
        return (1 + extreme.sum()) / (permutations + 1)

    global_i = local.I.mean()
    shuffled = draws(z)
    simulated = (shuffled * (shuffled @ w.T)).mean(axis=1)
    p = probability(global_i, simulated, -1 / (n - 1))
    local["neighbors"] = adjacency.sum(axis=1)
    probabilities = []
    for i, k in enumerate(local.neighbors):
        neighbors = draws(np.delete(z, i))[:, :k]
        simulated = z[i] * neighbors.mean(axis=1)
        probabilities.append(
            probability(z[i] * lag[i], simulated, -(z[i] ** 2) / (n - 1))
        )
    local["p"] = probabilities
    ranked = local.p.sort_values()
    adjusted = ranked * n / np.arange(1, n + 1)
    local["q"] = adjusted.iloc[::-1].cummin().clip(upper=1)
    return Moran(global_i, p, local, islands)


def summarize(rows, polygons, *, interior=False):
    """Current supply and price denominators, by district."""
    mask = rows.is_current
    if interior:
        mask = mask & rows.near.eq("False")
    data = rows.loc[mask].copy()
    points = sh.points(data.x_m.astype(float), data.y_m.astype(float))
    tree = sh.STRtree(points)
    counts = []
    for start in range(0, len(points), 512):
        chunk = points[start : start + 512]
        centers, _ = tree.query(chunk, predicate="dwithin", distance=500)
        counts.extend(np.bincount(centers, minlength=len(chunk)) - 1)
    data["peers"] = counts
    data["station"] = pd.to_numeric(data.station_m)
    data["income"] = pd.to_numeric(data.head_income_brl)
    result = data.groupby("district_code").agg(
        supply=("id", "size"),
        priced=("target_brl", "count"),
        brl=("target_brl", "median"),
        station=("station", "median"),
        income=("income", "median"),
        peers=("peers", "median"),
        reported=("income", "count"),
    )
    result["km2"] = sh.area(polygons.loc[result.index].to_numpy()) / 1e6
    result["per_km2"] = result.supply / result.km2
    return result


def grid(rows):
    """4 km occupied price cells aligned to the projected origin."""
    priced = rows.dropna(subset="target_brl")
    xy = priced[["x_m", "y_m"]].astype(float) // 4000 * 4000
    prices = priced.groupby([xy.x_m, xy.y_m]).target_brl.median()
    x, y = prices.index.to_frame(index=False).to_numpy().T
    return prices, pd.Series(sh.box(x, y, x + 4000, y + 4000), index=prices.index)


def districts(cache):
    """Verified EPSG:31983 polygons indexed by text municipal code."""
    path = cache / "distritos.geojson"
    airbnb_sp.load_districts(path)
    return pd.Series(
        {
            f["properties"]["cd_distrito_municipal"]: sh.geometry.shape(f["geometry"])
            for f in json.loads(path.read_bytes())["features"]
        }
    ).sort_index()


def describe(label, prices, shapes):
    stats = moran(prices, shapes)
    local = stats.local
    print(
        label,
        len(local),
        "islands",
        stats.islands,
        "degree",
        local.neighbors.min(),
        local.neighbors.max(),
        "I",
        stats.global_i,
        "p",
        stats.p,
    )
    print(
        "raw",
        local[local.p <= 0.05].quadrant.value_counts().to_dict(),
        "BH",
        local[local.q <= 0.05].quadrant.value_counts().to_dict(),
    )
    return local


def run(cache):
    rows = sp_properties.load_properties(cache)
    shapes = districts(cache)
    summary = summarize(rows, shapes)
    summary["name"] = rows.groupby("district_code").district.first()
    local = describe("Districts", summary.brl, shapes)
    summary = summary.join(local)
    print(summary.describe().round(3).T.to_string())
    print(summary.loc[summary.p <= 0.05].sort_values("p").round(5).to_string())
    print(summary.nlargest(6, "supply")[["name", "supply", "per_km2", "brl", "priced"]])
    print(
        summary.nlargest(5, "per_km2")[["name", "supply", "per_km2", "brl", "priced"]]
    )
    print("income coverage", summary.reported.sum())
    print("small", (summary.priced < 30).sum())
    print("rank correlations")
    for field in ["station", "peers", "income", "per_km2"]:
        for minimum in [1, 30]:
            pair = (
                summary.loc[summary.priced >= minimum, ["brl", field]].dropna().rank()
            )
            print(field, minimum, len(pair), pair.corr().iloc[0, 1])
    interior = summarize(rows, shapes, interior=True)
    print(
        "interior",
        interior.supply.sum(),
        interior.priced.sum(),
        (interior.brl - summary.brl).abs().describe(),
    )
    inner = describe("Interior", interior.brl, shapes)
    print("Interior raw", inner.loc[inner.p <= 0.05, "quadrant"].to_dict())
    supported = describe(
        "At least 30 prices", summary.loc[summary.priced >= 30, "brl"], shapes
    )
    print(
        summary[["name", "priced", "brl"]]
        .join(supported.loc[supported.q <= 0.05], how="inner")
        .to_string()
    )
    describe("Grid", *grid(rows))
    return summary, shapes


def maps(summary, shapes, output):
    """Write aggregate SVGs. Geometry simplification is only for display."""
    xmin, ymin, xmax, ymax = sh.total_bounds(shapes.to_numpy())
    scale = min(350 / (xmax - xmin), 540 / (ymax - ymin))

    def path(polygon):
        parts = []
        for ring in sh.get_rings(polygon.simplify(35)):
            parts.append(
                "M"
                + " ".join(
                    f"{18 + (x - xmin) * scale:.1f},{25 + (ymax - y) * scale:.1f}"
                    for x, y in ring.coords[:-1]
                )
                + "Z"
            )
        return "".join(parts)

    def render(file, title, subtitle, colors, labels, classes, footer):
        svg = [
            (
                '<svg xmlns="http://www.w3.org/2000/svg" width="672" height="600" '
                'viewBox="0 0 672 600" font-family="sans-serif" fill="#162e42">'
            ),
            f"<title>São Paulo · {title} · December 2026</title>",
            '<rect width="672" height="600" fill="#f8fafc"/>',
            '<g stroke="white" stroke-width=".85" fill-rule="evenodd">',
        ]
        for code, row in summary.iterrows():
            caption = (
                f"{escape(row['name'])} · {row.priced} priced / {row.supply} current · "
                f"R$ {row.brl:.2f} · {row.per_km2:.2f}/km² · "
                f"{row.quadrant} p={row.p:.4f} q={row.q:.4f}"
            )
            svg.append(
                f'<path d="{path(shapes[code])}" fill="{colors[classes[code]]}">'
                f"<title>{caption}</title></path>"
            )
        svg.extend(
            [
                "</g>",
                '<g transform="translate(390 98)">',
                '<text font-size="13" letter-spacing="1">SÃO PAULO · 02 DEC 2026</text>',
                f'<text y="48" font-size="26" font-weight="bold">{title}</text>',
                f'<text y="76" font-size="15">{subtitle}</text>',
            ]
        )
        for i, (color, label) in enumerate(zip(colors, labels, strict=True)):
            n = int((classes == i).sum())
            svg.append(
                f'<rect y="{106 + i * 34}" width="24" height="24" rx="4" fill="{color}"/>'
                f'<text x="38" y="{124 + i * 34}">{label}</text>'
                f'<text x="245" y="{124 + i * 34}" text-anchor="end">{n}</text>'
            )
        svg.append('<text y="339" font-size="14">Counts show districts</text>')
        for i, line in enumerate(footer):
            svg.append(f'<text y="{388 + 22 * i}" font-size="14">{line}</text>')
        svg.append(
            '</g><text x="18" y="588" font-size="11">Inside Airbnb · GeoSampa / SMUL / Geoinfo · CC BY-SA 4.0</text></svg>'
        )
        (output / f"{file}.svg").write_text("\n".join(svg) + "\n", encoding="utf-8")

    def bins(series, edges):
        return pd.Series(
            np.searchsorted(edges, series, side="right"), index=series.index
        )

    totals = [
        f"{summary.priced.sum():,} priced listings",
        f"{summary.supply.sum():,} current listings",
    ]
    render(
        "price",
        "Median nightly price",
        "Advertised BRL",
        ["#fee8c8", "#fdbb84", "#fc8d59", "#e34a33", "#b30000", "#570321"],
        [
            "Below 200",
            "200 – &lt;250",
            "250 – &lt;300",
            "300 – &lt;400",
            "400 – &lt;600",
            "600 or more",
        ],
        bins(summary.brl, [200, 250, 300, 400, 600]),
        totals,
    )
    render(
        "supply",
        "Listing density",
        "Current listings per km²",
        ["#daeefa", "#a3d8dc", "#66c2a4", "#29968d", "#116070", "#10324f"],
        [
            "Below 1",
            "1 – &lt;5",
            "5 – &lt;20",
            "20 – &lt;100",
            "100 – &lt;500",
            "500 or more",
        ],
        bins(summary.per_km2, [1, 5, 20, 100, 500]),
        totals,
    )
    classes = (
        summary.quadrant.where(summary.p <= 0.05)
        .map({"HH": 1, "LL": 2, "HL": 3, "LH": 4})
        .fillna(0)
        .astype(int)
    )
    render(
        "lisa",
        "Local Moran’s I",
        "Price · raw p ≤ 0.05",
        ["#d9e1e7", "#b41a42", "#204694", "#f49a66", "#62bdd5"],
        ["No signal", "High – high", "Low – low", "High – low", "Low – high"],
        classes,
        [f"{(summary.q <= 0.05).sum()} pass BH at 5%", *totals],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument(
        "--maps", type=Path, help="Existing directory for aggregate SVGs"
    )
    args = parser.parse_args()
    summary, shapes = run(args.cache)
    if args.maps:
        maps(summary, shapes, args.maps)
