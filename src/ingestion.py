"""Read-only ingestion of all Zippto Night Owl CSV and JSON source files."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from src.config import EXPECTED_RAW_FILES


@dataclass(frozen=True)
class CostSheet:
    """Typed view of `cost_sheet.json` (never hardcoded in logic)."""

    gross_margin_on_goods: float
    packaging_cost_per_order: float
    night_store_cost_per_store_per_night_inr: float
    notes: str

    @classmethod
    def from_json(cls, path: Path) -> "CostSheet":
        payload = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            gross_margin_on_goods=float(payload["gross_margin_on_goods"]),
            packaging_cost_per_order=float(payload["packaging_cost_per_order"]),
            night_store_cost_per_store_per_night_inr=float(
                payload["night_store_cost_per_store_per_night_inr"]
            ),
            notes=str(payload.get("notes", "")),
        )


@dataclass
class RawDatasetBundle:
    """In-memory read-only snapshot of every source dataset."""

    orders: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    riders: pd.DataFrame
    experiment_assignment: pd.DataFrame
    cost_rider_by_hour: pd.DataFrame
    cost_sheet: CostSheet


def compute_file_checksums(raw_dir: Path) -> dict[str, str]:
    """Compute SHA-256 checksums for raw dataset files to guarantee immutability."""
    checksums: dict[str, str] = {}
    for filename in EXPECTED_RAW_FILES:
        file_path = raw_dir / filename
        digest = hashlib.sha256()
        with file_path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                digest.update(chunk)
        checksums[filename] = digest.hexdigest()
    return checksums


def load_raw_data(raw_dir: Path) -> RawDatasetBundle:
    """Load all raw CSV and JSON datasets from `raw_dir` strictly read-only."""
    missing = [f for f in EXPECTED_RAW_FILES if not (raw_dir / f).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing required raw files in {raw_dir}: {missing}")

    orders = pd.read_csv(
        raw_dir / "orders.csv",
        dtype={
            "order_id": "string",
            "customer_id": "string",
            "store_id": "string",
            "rider_id": "string",
            "city": "string",
            "created_at": "string",
            "source_system": "string",
            "status": "string",
            "promo_code": "string",
            "is_test": "bool",
        },
        keep_default_na=True,
    )
    customers = pd.read_csv(
        raw_dir / "customers.csv",
        dtype={"customer_id": "string", "city": "string", "signup_date": "string"},
    )
    stores = pd.read_csv(
        raw_dir / "stores.csv",
        dtype={"store_id": "string", "city": "string", "night_enabled": "bool"},
    )
    riders = pd.read_csv(
        raw_dir / "riders.csv",
        dtype={"rider_id": "string", "city": "string"},
    )
    experiment_assignment = pd.read_csv(
        raw_dir / "experiment_assignment.csv",
        dtype={
            "customer_id": "string",
            "experiment_group": "string",
            "assigned_at": "string",
        },
    )
    cost_rider_by_hour = pd.read_csv(
        raw_dir / "cost_rider_by_hour.csv",
        dtype={"hour": "int64", "rider_cost_per_order": "float64"},
    )
    cost_sheet = CostSheet.from_json(raw_dir / "cost_sheet.json")

    return RawDatasetBundle(
        orders=orders,
        customers=customers,
        stores=stores,
        riders=riders,
        experiment_assignment=experiment_assignment,
        cost_rider_by_hour=cost_rider_by_hour,
        cost_sheet=cost_sheet,
    )


def _sql_quote(path: Path) -> str:
    return path.resolve().as_posix().replace("'", "''")


def register_raw_tables_duckdb(
    con: duckdb.DuckDBPyConnection, raw_dir: Path
) -> dict[str, Any]:
    """Create read-only raw tables inside DuckDB directly from source CSV/JSON files.

    Preserves raw `created_at`, `city`, `source_system`, `is_test`, and duplicates
    verbatim for complete auditability.
    """
    raw_dir = raw_dir.resolve()
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_orders AS
        SELECT
            order_id::VARCHAR AS order_id,
            customer_id::VARCHAR AS customer_id,
            store_id::VARCHAR AS store_id,
            rider_id::VARCHAR AS rider_id,
            city::VARCHAR AS city,
            created_at::VARCHAR AS created_at,
            source_system::VARCHAR AS source_system,
            status::VARCHAR AS status,
            gmv::DOUBLE AS gmv,
            discount::DOUBLE AS discount,
            delivery_fee::DOUBLE AS delivery_fee,
            promo_code::VARCHAR AS promo_code,
            NULLIF(trim(promised_minutes), '')::INTEGER AS promised_minutes,
            NULLIF(trim(delivered_minutes), '')::DOUBLE AS delivered_minutes,
            is_test::BOOLEAN AS is_test
        FROM read_csv('{_sql_quote(raw_dir / "orders.csv")}',
            header=true,
            all_varchar=true,
            nullstr=''
        );
        """
    )
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_customers AS
        SELECT
            customer_id::VARCHAR AS customer_id,
            city::VARCHAR AS city,
            signup_date::DATE AS signup_date
        FROM read_csv('{_sql_quote(raw_dir / "customers.csv")}', header=true, auto_detect=true);
        """
    )
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_stores AS
        SELECT
            store_id::VARCHAR AS store_id,
            city::VARCHAR AS city,
            night_enabled::BOOLEAN AS night_enabled
        FROM read_csv('{_sql_quote(raw_dir / "stores.csv")}', header=true, auto_detect=true);
        """
    )
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_riders AS
        SELECT
            rider_id::VARCHAR AS rider_id,
            city::VARCHAR AS city
        FROM read_csv('{_sql_quote(raw_dir / "riders.csv")}', header=true, auto_detect=true);
        """
    )
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_experiment_assignment AS
        SELECT
            customer_id::VARCHAR AS customer_id,
            experiment_group::VARCHAR AS experiment_group,
            assigned_at::DATE AS assigned_at
        FROM read_csv('{_sql_quote(raw_dir / "experiment_assignment.csv")}', header=true, auto_detect=true);
        """
    )
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_cost_rider_by_hour AS
        SELECT
            hour::INTEGER AS hour,
            rider_cost_per_order::DOUBLE AS rider_cost_per_order
        FROM read_csv('{_sql_quote(raw_dir / "cost_rider_by_hour.csv")}', header=true, auto_detect=true);
        """
    )
    cost_sheet = CostSheet.from_json(raw_dir / "cost_sheet.json")
    con.execute(
        """
        CREATE OR REPLACE TABLE raw_cost_sheet AS
        SELECT
            ?::DOUBLE AS gross_margin_on_goods,
            ?::DOUBLE AS packaging_cost_per_order,
            ?::DOUBLE AS night_store_cost_per_store_per_night_inr,
            ?::VARCHAR AS notes;
        """,
        [
            cost_sheet.gross_margin_on_goods,
            cost_sheet.packaging_cost_per_order,
            cost_sheet.night_store_cost_per_store_per_night_inr,
            cost_sheet.notes,
        ],
    )

    counts = {}
    for tbl in (
        "raw_orders",
        "raw_customers",
        "raw_stores",
        "raw_riders",
        "raw_experiment_assignment",
        "raw_cost_rider_by_hour",
    ):
        counts[tbl] = int(con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
    return {"table_counts": counts, "cost_sheet": cost_sheet.__dict__}
