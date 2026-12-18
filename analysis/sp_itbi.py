"""Private paid-DTI snapshot for São Paulo. Only parse the pinned XLSX files."""

import argparse
import json
import tempfile
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from analysis import sp_base

ROOT = "https://prefeitura.sp.gov.br/cidade/secretarias/upload/fazenda/arquivos/itbi/"
BOOKS = {
    2024: (
        "GUIAS-DE-ITBI-PAGAS-2024.xlsx",
        "7c584b3e0e47d9c66121b395ea60d3d17830fa25a08e9e2162316cb23c7e3784",
    ),
    2025: (
        "GUIAS%20DE%20ITBI%20PAGAS%20%2828012026%29%20XLS.xlsx",
        "2735033e018d44c4280b22d24a69f774221fd0e441534dd4d77810f80b7a31b5",
    ),
    2026: (
        "GUIAS%20DE%20ITBI%20PAGAS%20%2826112026%29.xlsx",
        "50c62f751d6fba65e0d49633a8f6237a01b4138c79fc87a601eabbf6f7b4b95f",
    ),
}
FIELDS = [
    "sql",
    "street",
    "number",
    "complement",
    "bairro",
    "reference",
    "cep",
    "nature",
    "declared_brl",
    "date_serial",
    "vvr_brl",
    "share_pct",
    "proportional_vvr_brl",
    "tax_base_brl",
    "financing",
    "financed_brl",
    "registry",
    "registration",
    "status",
    "land_m2",
    "frontage_m",
    "ideal_fraction",
    "built_m2",
    "use_code",
    "use_description",
    "standard_code",
    "standard_description",
    "acc",
    "extra_ac",
]
NUMERIC = [
    "sql",
    "number",
    "cep",
    "declared_brl",
    "date_serial",
    "vvr_brl",
    "share_pct",
    "proportional_vvr_brl",
    "tax_base_brl",
    "financed_brl",
    "registration",
    "land_m2",
    "frontage_m",
    "ideal_fraction",
    "built_m2",
    "use_code",
    "standard_code",
    "acc",
    "extra_ac",
]
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
COLUMNS = {letter: i for i, letter in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}
COLUMNS.update(AA=26, AB=27, AC=28)


def _rows(stream, strings):
    # Resolve sparse cells by address. Some sheets have formatting beyond AB.
    for _, row in ET.iterparse(stream):
        if row.tag != NS + "row":
            continue
        values = [None] * len(FIELDS)
        for cell in row:
            value = cell.findtext(NS + "v")
            if not value:
                continue
            if cell.get("t") == "s":
                value = strings[int(value)].strip()
            column = cell.attrib["r"].rstrip("0123456789")
            values[COLUMNS[column]] = value or None
        if any(values) and values[1] != "Nome do Logradouro":
            yield int(row.attrib["r"]), *values
        row.clear()


def _month(stream, strings, period):
    frame = pd.DataFrame(_rows(stream, strings), columns=["source_row", *FIELDS])
    frame["payment_month"] = period
    for field in NUMERIC:
        frame[field] = pd.to_numeric(frame[field], errors="coerce")
    for field, width in (("sql", 11), ("cep", 8)):
        frame[field] = frame[field].astype("Int64").astype("string").str.zfill(width)
    frame["transaction_date"] = pd.to_datetime(
        frame.date_serial.astype(float), unit="D", origin="1899-12-30", errors="coerce"
    )
    return frame


def _verify(path: Path) -> Path:
    if sp_base.sha256(path) != BOOKS[int(path.stem)][1]:
        raise ValueError(f"ITBI hash mismatch for {path.name}")
    return path


def months(cache: Path, *, fetch=False):
    """Yield normalized paid declarations in payment month and source row order."""
    for year, (filename, _) in BOOKS.items():
        path = sp_base.acquire(
            cache, f"{year}.xlsx", ROOT + filename, _verify, fetch=fetch
        )
        with ZipFile(path) as book:
            strings = [
                "".join(si.itertext())
                for si in ET.fromstring(book.read("xl/sharedStrings.xml"))
            ]
            for month in range(1, 11 if year == 2026 else 13):
                with book.open(f"xl/worksheets/sheet{month}.xml") as sheet:
                    yield _month(sheet, strings, f"{year}-{month:02d}")


def build(cache: Path, *, fetch=False):
    """Assemble the unclassified declarations from every pinned payment month."""
    return pd.concat(months(cache, fetch=fetch), ignore_index=True)


def classify(rows):
    """Flag the full population before filtering. First failing rule wins."""
    out = rows.copy(deep=False)
    end = pd.to_datetime(rows.payment_month, format="%Y-%m") + pd.offsets.MonthEnd(0)
    residential = (
        rows.use_code.eq(10) & rows.standard_description.eq("RESIDENCIAL HORIZONTAL")
    ) | (rows.use_code.eq(20) & rows.standard_description.eq("RESIDENCIAL VERTICAL"))
    # Confirm equality on candidate rows to limit peak memory.
    key = pd.util.hash_pandas_object(rows[FIELDS], index=False)
    candidates = rows.loc[key.duplicated(False), FIELDS]
    exact = candidates.duplicated(keep=False).reindex(rows.index, fill_value=False)
    title = ["registry", "registration", "transaction_date"]
    several = rows.groupby(title, sort=False).sql.transform("nunique").gt(1)
    rate = rows.declared_brl / rows.built_m2.where(rows.built_m2.gt(0))
    sql = rows.sql.fillna("")
    valid_sql = (
        sql.str.fullmatch(r"[0-9]{11}")
        & sql.str[:3].between("001", "310")
        & sql.str[:3].ne("092")
        & sql.str[3:6].ne("000")
        & sql.str[6:10].ne("0000")
    )
    flags = {
        "other_nature": ~rows.nature.eq("1.Compra e venda"),
        "not_full": ~rows.share_pct.eq(100),
        "inactive": ~rows.status.eq("Ativo Predial"),
        "other_use": ~residential,
        "bad_key": ~valid_sql
        | rows.registry.isna()
        | ~rows.registration.between(1, 9999999),
        "extra_cell": rows.extra_ac.notna(),
        "date_outside": ~rows.transaction_date.between("2024-01-01", end),
        "bad_price": ~rows.declared_brl.between(0.01, 999999999.99),
        "bad_area": ~rows.built_m2.between(1, 951000),
        "exact_repeat": exact,
        "sql_day_repeat": rows.sql.notna()
        & rows.duplicated(["sql", "transaction_date"], False),
        "multiple_sql": several,
        "area_tail": rows.built_m2.gt(0) & ~rows.built_m2.between(10, 1500),
        "price_tail": rows.declared_brl.gt(0)
        & ~rows.declared_brl.between(20000, 50000000),
        "rate_tail": rate.gt(0) & ~rate.between(500, 100000),
    }
    out["decision"] = "eligible"
    for name, mask in reversed(flags.items()):
        out[name] = mask.fillna(True)
        out.loc[out[name], "decision"] = name
    eligible = out.decision.eq("eligible")
    out["price_cents"] = (
        (rows.declared_brl.where(eligible) * 100).round().astype("Int64")
    )
    out["area_m2"] = rows.built_m2.where(eligible)
    out["brl_per_built_m2"] = rows.declared_brl / out.area_m2
    return out


def _check_snapshot(rows):
    annual = rows.groupby(rows.payment_month.str[:4]).size().to_dict()
    eligible = rows.decision.eq("eligible")
    if (
        annual != {"2024": 217744, "2025": 230525, "2026": 195294}
        or rows.payment_month.nunique() != 34
        or rows.duplicated(["payment_month", "source_row"]).any()
        or eligible.sum() != 218192
        or any(
            not rows[field].notna().equals(eligible)
            for field in ("price_cents", "area_m2", "brl_per_built_m2")
        )
    ):
        raise ValueError("Unexpected ITBI snapshot")


def load(cache: Path):
    """Read the local snapshot, validating pins, cohort and target availability."""
    sp_base._private(cache)
    meta = json.loads((cache / "itbi.manifest.json").read_bytes())
    path = cache / "itbi.parquet"
    if sp_base.sha256(path) != meta["sha256"]:
        raise ValueError("ITBI output hash mismatch")
    if meta["rows"] != 643563:
        raise ValueError("ITBI snapshot incomplete")
    frame = pd.read_parquet(path, engine="pyarrow", use_threads=False)
    if (
        meta["sources"] != _sources()
        or len(frame) != meta["rows"]
        or list(frame) != meta["columns"]
    ):
        raise ValueError("ITBI manifest mismatch")
    _check_snapshot(frame)
    return frame


def _sources():
    return [
        {"url": ROOT + filename, "sha256": digest, "file": f"{year}.xlsx"}
        for year, (filename, digest) in BOOKS.items()
    ]


def publish(cache: Path, *, fetch=False):
    """Stage the private Parquet and manifest only after checking the cohort."""
    rows = classify(build(cache, fetch=fetch))
    _check_snapshot(rows)
    flags = rows.select_dtypes(include="bool")
    with tempfile.TemporaryDirectory(dir=cache) as directory:
        data = Path(directory) / "itbi.parquet"
        rows.to_parquet(data, index=False, engine="pyarrow", row_group_size=25000)
        meta = {
            "sources": _sources(),
            "built_utc": datetime.now(UTC).isoformat(),
            "sha256": sp_base.sha256(data),
            "rows": len(rows),
            "columns": list(rows),
            "missing": rows[FIELDS].isna().sum().to_dict(),
            "flags": flags.sum().to_dict(),
            "decisions": rows.decision.value_counts().to_dict(),
            "coverage": pd.crosstab(rows.payment_month, rows.decision).to_dict("index"),
        }
        manifest = Path(directory) / "itbi.manifest.json"
        manifest.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
        data.replace(cache / data.name)
        manifest.replace(cache / manifest.name)
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    print(json.dumps(publish(args.cache, fetch=args.fetch)["decisions"], indent=2))
