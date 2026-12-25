"""Project configuration, raw dataset discovery, and business-rule constants.

Note: Business *costs* (gross margin %, packaging cost, night store cost,
hourly rider costs) are NEVER hardcoded here — they are always loaded from
`cost_sheet.json` and `cost_rider_by_hour.csv` via `src.ingestion`.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
PROCESSED_DATA_DIR: Path = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR: Path = PROJECT_ROOT / "reports"
SQL_DIR: Path = PROJECT_ROOT / "sql"

IST = timezone(timedelta(hours=5, minutes=30), name="IST")
IST_OFFSET_MINUTES: int = 330

# Operational & study definitions from questions.md
LAUNCH_IST: datetime = datetime(2026, 9, 28, 0, 0, 0, tzinfo=IST)
LAUNCH_IST_STR: str = "2026-09-28 00:00:00"
NIGHT_START_HOUR: int = 0   # inclusive (00:00 IST)
NIGHT_END_HOUR: int = 4     # exclusive (03:59:59 IST)
# Hour bands (IST): label and exclusive end hour. Must match sql/analysis/ue_by_hour_band.sql
HOUR_BANDS: tuple[tuple[str, int], ...] = (
    ("00:00–03:59", 4),
    ("04:00–05:59", 6),
    ("06:00–11:59", 12),
    ("12:00–16:59", 17),
    ("17:00–21:59", 22),
    ("22:00–23:59", 24),
)
CLOSED_START_HOUR: int = 4  # inclusive (04:00 IST)
CLOSED_END_HOUR: int = 6    # exclusive (05:59:59 IST)

# City normalization mapping (case-insensitive after strip)
CITY_CANONICAL_MAP: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "mum": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "ggn": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

EXPECTED_RAW_FILES: tuple[str, ...] = (
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_sheet.json",
    "cost_rider_by_hour.csv",
)


def hour_band_sql(column: str = "order_hour_ist") -> str:
    """SQL expression that maps an IST hour to its band label."""
    cases = " ".join(f"WHEN {column} < {end} THEN '{label}'" for label, end in HOUR_BANDS)
    return f"CASE {cases} END"


def use_utf8_output() -> None:
    """Let `₹` print on Windows even when output is redirected to a file or pipe."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def _read_dotenv(dotenv_path: Path) -> dict[str, str]:
    """Minimal dependency-free .env parser."""
    values: dict[str, str] = {}
    if not dotenv_path.is_file():
        return values
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        values[key.strip()] = val.strip().strip('"').strip("'")
    return values


def resolve_raw_data_dir(override: str | Path | None = None) -> Path:
    """Resolve the raw dataset directory without duplicating or mutating it.

    Priority:
    1. Explicit `override` argument
    2. `ZIPPTO_RAW_DATA_DIR` environment variable
    3. `.env` file in the project root
    4. Parent directory of the project root (if raw files live there)
    """
    candidates: list[Path] = []
    if override is not None:
        candidates.append(Path(override))
    if env_val := os.environ.get("ZIPPTO_RAW_DATA_DIR"):
        candidates.append(Path(env_val))
    dotenv_vals = _read_dotenv(PROJECT_ROOT / ".env")
    if dotenv_val := dotenv_vals.get("ZIPPTO_RAW_DATA_DIR"):
        candidates.append(Path(dotenv_val))
    candidates.append(PROJECT_ROOT.parent)

    for candidate in candidates:
        if candidate.is_dir() and all((candidate / f).is_file() for f in EXPECTED_RAW_FILES):
            return candidate.resolve()

    searched = ", ".join(str(c) for c in candidates)
    raise FileNotFoundError(
        f"Could not locate all required raw dataset files ({EXPECTED_RAW_FILES}). "
        f"Searched: {searched}"
    )


@dataclass(frozen=True)
class ProjectPaths:
    """Resolved filesystem paths for a pipeline run."""

    raw_dir: Path
    processed_dir: Path
    reports_dir: Path
    duckdb_path: Path

    @classmethod
    def default(cls, raw_dir_override: str | Path | None = None) -> "ProjectPaths":
        raw_dir = resolve_raw_data_dir(raw_dir_override)
        return cls(
            raw_dir=raw_dir,
            processed_dir=PROCESSED_DATA_DIR,
            reports_dir=REPORTS_DIR,
            duckdb_path=PROCESSED_DATA_DIR / "zippto_night_owl.duckdb",
        )
