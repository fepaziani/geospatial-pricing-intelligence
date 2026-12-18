"""Start only the local São Paulo dashboard."""

import os
import sys
from pathlib import Path


def local_path(variable: str) -> Path | None:
    hint = "use um caminho absoluto"
    try:
        path = Path(os.environ[variable]).expanduser()
        if path.is_absolute():
            hint = "confira as permissões (diretório privado, modo 700)"
            if (
                variable == "SP_BUNDLE"
                or not path.exists()
                or not path.stat().st_mode & 0o077
            ):
                return path
    except (RuntimeError, OSError):
        pass
    print(f"{variable} · {hint}.", file=sys.stderr)
    if variable in ("SP_CACHE", "SP_BUNDLE"):
        os.environ[variable] = ""  # Explicitly disabled, even when the default exists.
    else:
        del os.environ[variable]
    return None


def available(path: Path) -> bool:
    try:
        return path.is_file() and os.access(path, os.R_OK)
    except OSError:
        return False


def check_files(variable: str, names: tuple[str, ...]) -> None:
    directory = local_path(variable)
    if directory is None:
        return
    missing = [name for name in names if not available(directory / name)]
    if missing:
        print(
            f"{variable} · restaure os arquivos verificados ou confira o caminho "
            f"e as permissões ({', '.join(missing)}).",
            file=sys.stderr,
        )


def main() -> None:
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "1"
    base = Path.home() / ".local/share/service-pricing-portfolio"
    os.environ.setdefault("SP_CACHE", str(base / "sp-2026-12-02"))
    os.environ.setdefault("ITBI_DASHBOARD_CACHE", str(base / "itbi-7b0ec8c2"))
    check_files(
        "SP_CACHE",
        (
            "listings.csv.gz",
            "enriched.csv.gz",
            "enriched.manifest.json",
            "distritos.geojson",
        ),
    )
    check_files(
        "ITBI_DASHBOARD_CACHE",
        ("itbi_geo.manifest.json", "itbi_geo.parquet", "distritos.geojson"),
    )
    default = base / "models/sp-aca03/frozen/bundle.joblib"
    if "SP_BUNDLE" not in os.environ and available(default):
        os.environ["SP_BUNDLE"] = str(default)
    bundle = local_path("SP_BUNDLE") if "SP_BUNDLE" in os.environ else None
    if not bundle or not available(bundle):
        print(
            "Estimador Airbnb · configure SP_BUNDLE com um bundle.joblib confiável.",
            file=sys.stderr,
        )
    entry = Path(__file__).resolve().parents[1] / "dashboard.py"
    os.execv(
        sys.executable,
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(entry),
            "--server.address=127.0.0.1",
            "--server.headless=true",
            "--browser.gatherUsageStats=false",
        ],
    )


if __name__ == "__main__":
    main()
