"""Map paid residential ITBI declarations and test district association."""

import argparse
import itertools
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh

from analysis import sp_itbi_geo, sp_spatial

METRICS = {
    "volume": (
        "Paid declarations",
        "Matched residential DTIs",
        [500, 1000, 2000, 3500, 5000],
    ),
    "value": (
        "Median declared value",
        "Nominal R$ per declaration",
        [200000, 300000, 400000, 500000, 750000],
    ),
    "rate": (
        "Median individual rate",
        "Nominal R$ per built m²",
        [3000, 3500, 4000, 5000, 6500],
    ),
}
COLORS = ["#d4efea", "#9bdbd5", "#54bcb9", "#208f9c", "#16617f", "#172c54", "#cdcdd2"]


def _paths(shapes):
    xmin, ymin, _, ymax = sh.total_bounds(shapes.to_numpy())
    scale = 540 / (ymax - ymin)
    paths = {}
    for code, polygon in shapes.items():
        rings = sh.get_rings(polygon.simplify(35))
        paths[code] = "".join(
            "M"
            + " ".join(
                f"{20 + (x - xmin) * scale:.1f},{22 + (ymax - y) * scale:.1f}"
                for x, y in ring.coords[:-1]
            )
            + "Z"
            for ring in rings
        )
    return paths


def _map(data, paths, metric, output):
    title, unit, edges = METRICS[metric]
    labels = (
        [f"Below {edges[0]:,}"]
        + [f"{a:,} to &lt;{b:,}" for a, b in itertools.pairwise(edges)]
        + [f"{edges[-1]:,} or more"]
    )
    if metric != "volume":
        labels.append("Under 30 DTIs")
    svg = [
        (
            '<svg xmlns="http://www.w3.org/2000/svg" width="760" height="600" '
            'viewBox="0 0 760 600" fill="#122b48" font-family="sans-serif">'
        ),
        f"<title>São Paulo · {title} · January 2024 – October 2026</title>",
        '<rect width="760" height="600" fill="#f8fafc"/>',
        '<g stroke="white" stroke-width=".85" fill-rule="evenodd">',
    ]
    counts = [0] * len(labels)
    for code, row in data.iterrows():
        value = row[metric]
        group = -1 if pd.isna(value) else np.searchsorted(edges, value, side="right")
        counts[group] += 1
        amount = "Suppressed" if group == -1 else f"R$ {value:,.2f}"
        caption = f"{escape(row.district)} · {row.volume:,} DTIs"
        if metric != "volume":
            caption += " · " + amount
        svg.append(
            f'<path d="{paths[code]}" fill="{COLORS[group]}"><title>{caption}</title></path>'
        )
    svg.extend(
        [
            '</g><g transform="translate(412 62)">',
            '<text font-size="14" letter-spacing="2">SÃO PAULO  /  ITBI</text>',
            '<text y="27" font-size="15">Jan 2024 – Oct 2026 payments</text>',
            f'<text y="90" font-size="25" font-weight="bold">{title}</text>',
            f'<text y="117">{unit}</text>',
            '<text y="163" x="290" text-anchor="end" font-size="13">Districts</text>',
        ]
    )
    for i, (label, n) in enumerate(zip(labels, counts, strict=True)):
        svg.append(
            f'<rect y="{176 + i * 34}" width="25" height="24" rx="3" fill="{COLORS[i]}"/>'
            f'<text x="39" y="{194 + i * 34}">{label}</text>'
            f'<text x="290" y="{194 + i * 34}" text-anchor="end">{n}</text>'
        )
    svg.extend(
        [
            f'<text y="456" font-size="15">{data.volume.sum():,} matched declarations</text>',
            '<text y="481" font-size="14">North up · Hover for district details</text></g>',
            '<text x="20" y="584" font-size="12">Prefeitura de São Paulo · Fazenda / ITBI · GeoSampa / SMUL / Geoinfo · Adapted boundaries CC BY-SA 4.0</text></svg>',
        ]
    )
    (output / f"{metric}.svg").write_text("\n".join(svg) + "\n", encoding="utf8")


def run(cache: Path, output: Path):
    data = sp_itbi_geo.load(
        cache,
        columns=[
            "district_code",
            "district",
            "sql",
            "declared_brl",
            "brl_per_built_m2",
        ],
    )
    shapes = sp_spatial.districts(cache)
    names = data.dropna(subset="district_code")[
        ["district_code", "district"]
    ].drop_duplicates()
    if set(names.district_code) != set(shapes.index) or len(names) != 96:
        raise ValueError("District coverage changed")
    summary = sp_itbi_geo.summarize(data, shapes.index).join(
        names.set_index("district_code")
    )
    summary.loc[summary.volume.lt(30), ["value", "rate"]] = np.nan
    paths = _paths(shapes)
    diagnostics = []
    for metric in METRICS:
        test = sp_spatial.moran(summary[metric], shapes)
        diagnostics.append(
            {
                "metric": metric,
                "districts": len(test.local),
                "global_i": test.global_i,
                "p": test.p,
                "islands": " ".join(test.islands),
                "q_le_05": int(test.local.q.le(0.05).sum()),
            }
        )
        summary = summary.join(test.local.add_prefix(metric + "_"))
    output.mkdir(exist_ok=True, parents=True)
    for metric in METRICS:
        _map(summary, paths, metric, output)
    summary.to_csv(output / "districts.csv", float_format="%.8f")
    pd.DataFrame(diagnostics).to_csv(
        output / "moran.csv", index=False, float_format="%.8f"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.cache, args.output)
