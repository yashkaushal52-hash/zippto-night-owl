"""End-to-end Phase 2 data cleaning, reconciliation, and DuckDB export pipeline.

Usage:
    python -m src.pipeline
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb

from src.cleaning import clean_orders_pipeline
from src.config import ProjectPaths
from src.economics import enrich_orders_with_economics
from src.ingestion import (
    compute_file_checksums,
    load_raw_data,
    register_raw_tables_duckdb,
)
from src.refunds import attach_refunds_to_delivered, reconcile_refunds
from src.validation import run_all_validations


def run_pipeline(raw_dir_override: str | Path | None = None) -> dict[str, Any]:
    """Execute the full read-only Phase 2 cleaning & validation pipeline."""
    paths = ProjectPaths.default(raw_dir_override)
    paths.processed_dir.mkdir(parents=True, exist_ok=True)
    paths.reports_dir.mkdir(parents=True, exist_ok=True)

    # Record raw file SHA-256 checksums before reading
    checksums_before = compute_file_checksums(paths.raw_dir)

    # 1. Load all raw CSV and JSON sources read-only
    raw = load_raw_data(paths.raw_dir)
    valid_cities = (
        set(raw.stores["city"].dropna().unique())
        | set(raw.customers["city"].dropna().unique())
        | set(raw.riders["city"].dropna().unique())
    )

    # 2. Clean orders (city standardization, UTC->IST, canonical dedup, test removal)
    cleaned_sets, cleaning_audit = clean_orders_pipeline(
        raw_orders=raw.orders,
        valid_cities=valid_cities,
    )

    # 3. Reconcile refunds (`-R` -> parent_order_id) without losing or double-counting
    window_end_date = cleaned_sets["delivered_orders"]["order_date_ist"].max().strftime("%Y-%m-%d")
    refunds_linked, refunds_by_order, refund_audit = reconcile_refunds(
        refund_rows=cleaned_sets["refund_transactions_raw_clean"],
        delivered_orders=cleaned_sets["delivered_orders"],
        window_end_date_ist=window_end_date,
    )
    delivered_with_refunds = attach_refunds_to_delivered(
        delivered_orders=cleaned_sets["delivered_orders"],
        refunds_by_order=refunds_by_order,
    )

    # 4. Join dimensions, costs, store-night spine, and compute contribution margins
    delivered_final, night_spine = enrich_orders_with_economics(
        delivered_with_refunds=delivered_with_refunds,
        stores=raw.stores,
        experiment_assignment=raw.experiment_assignment,
        cost_rider_by_hour=raw.cost_rider_by_hour,
        cost_sheet=raw.cost_sheet,
    )

    # 5. Run programmatic validation checks
    checks = run_all_validations(
        raw_orders=raw.orders,
        deduped_all=cleaned_sets["deduped_all"],
        removed_duplicates=cleaned_sets["removed_duplicates"],
        delivered_orders=delivered_final,
        refunds_linked=refunds_linked,
        refunds_by_order=refunds_by_order,
        night_spine=night_spine,
        customers=raw.customers,
        stores=raw.stores,
        riders=raw.riders,
        experiment_assignment=raw.experiment_assignment,
        cost_sheet=raw.cost_sheet,
    )

    # 6. Persist analytical outputs to DuckDB + Parquet (never modifying raw files)
    if paths.duckdb_path.exists():
        paths.duckdb_path.unlink()

    con = duckdb.connect(str(paths.duckdb_path))
    try:
        raw_meta = register_raw_tables_duckdb(con, paths.raw_dir)

        table_map = {
            "clean_delivered_orders": delivered_final,
            "clean_refunds_linked": refunds_linked,
            "clean_refunds_by_order": refunds_by_order,
            "clean_cancelled_orders": cleaned_sets["cancelled_orders"],
            "clean_test_orders": cleaned_sets["test_orders"],
            "audit_removed_duplicates": cleaned_sets["removed_duplicates"],
            "clean_night_store_spine": night_spine,
            "dim_customers": raw.customers,
            "dim_stores": raw.stores,
            "dim_riders": raw.riders,
            "dim_experiment_assignment": raw.experiment_assignment,
            "dim_cost_rider_by_hour": raw.cost_rider_by_hour,
        }

        for table_name, df in table_map.items():
            con.register("_tmp_df", df)
            con.execute(f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM _tmp_df")
            con.unregister("_tmp_df")

        # Export key processed analytical datasets as Parquet
        parquet_targets = (
            "clean_delivered_orders",
            "clean_refunds_linked",
            "clean_refunds_by_order",
            "clean_night_store_spine",
            "clean_cancelled_orders",
            "clean_test_orders",
            "audit_removed_duplicates",
        )
        for tbl in parquet_targets:
            out_pq = (paths.processed_dir / f"{tbl}.parquet").resolve().as_posix().replace("'", "''")
            con.execute(f"COPY {tbl} TO '{out_pq}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    finally:
        con.close()

    # 7. Verify raw file integrity via SHA-256 checksum comparison
    checksums_after = compute_file_checksums(paths.raw_dir)
    raw_files_unchanged = checksums_before == checksums_after

    summary: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_data_dir": str(paths.raw_dir),
        "raw_files_unchanged": raw_files_unchanged,
        "raw_checksums_sha256": checksums_after,
        "raw_table_counts": raw_meta["table_counts"],
        "cost_sheet": raw_meta["cost_sheet"],
        "cleaning_audit": cleaning_audit.to_dict(),
        "refund_audit": refund_audit.to_dict(),
        "date_coverage": {
            "delivered_min_ist": str(delivered_final["created_at_ist"].min()),
            "delivered_max_ist": str(delivered_final["created_at_ist"].max()),
            "post_launch_min_date": str(night_spine["night_date_ist"].min().date()),
            "post_launch_max_date": str(night_spine["night_date_ist"].max().date()),
            "night_store_spine_rows": int(len(night_spine)),
            "zero_order_store_nights": int(night_spine["is_zero_order_store_night"].sum()),
        },
        "validations": [
            {
                "name": c.name,
                "passed": c.passed,
                "detail": c.detail,
                "metric_value": c.metric_value,
            }
            for c in checks
        ],
        "all_validations_passed": all(c.passed for c in checks) and raw_files_unchanged,
    }

    audit_path = paths.processed_dir / "pipeline_audit.json"
    audit_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    return summary


def main() -> None:
    summary = run_pipeline()
    passed = sum(1 for c in summary["validations"] if c["passed"])
    total = len(summary["validations"])
    print(f"Raw files unchanged (SHA-256): {summary['raw_files_unchanged']}")
    print(f"Raw rows: {summary['cleaning_audit']['raw_row_count']:,}")
    print(f"Duplicates removed: {summary['cleaning_audit']['duplicate_order_id_rows_removed']:,}")
    print(f"Clean delivered orders: {summary['cleaning_audit']['delivered_rows_clean']:,}")
    print(f"Refund rows linked: {summary['refund_audit']['refund_row_count']:,}")
    print(f"Validations passed: {passed}/{total}")
    if not summary["all_validations_passed"]:
        failed = [c["name"] for c in summary["validations"] if not c["passed"]]
        raise SystemExit(f"Pipeline validation failed: {failed}")


if __name__ == "__main__":
    main()
