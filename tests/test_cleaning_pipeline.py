"""Automated pytest suite for Phase 2 cleaning, timezone, refunds, and economics."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from src.config import CLOSED_END_HOUR, CLOSED_START_HOUR, LAUNCH_IST_STR, ProjectPaths
from src.economics import build_night_store_spine
from src.ingestion import CostSheet, register_raw_tables_duckdb
from src.pipeline import run_pipeline
from src.timezone import normalize_timestamps_to_ist


@pytest.fixture(scope="session")
def pipeline_outputs() -> dict:
    """Run the full Phase 2 pipeline once per pytest session and load DuckDB tables."""
    paths = ProjectPaths.default()
    summary = run_pipeline(paths.raw_dir)
    con = duckdb.connect(str(paths.duckdb_path), read_only=True)
    try:
        tables = {
            "raw_orders": con.execute("SELECT * FROM raw_orders").df(),
            "delivered": con.execute("SELECT * FROM clean_delivered_orders").df(),
            "refunds_linked": con.execute("SELECT * FROM clean_refunds_linked").df(),
            "refunds_by_order": con.execute("SELECT * FROM clean_refunds_by_order").df(),
            "removed_duplicates": con.execute("SELECT * FROM audit_removed_duplicates").df(),
            "test_orders": con.execute("SELECT * FROM clean_test_orders").df(),
            "night_spine": con.execute("SELECT * FROM clean_night_store_spine").df(),
            "stores": con.execute("SELECT * FROM dim_stores").df(),
            "customers": con.execute("SELECT * FROM dim_customers").df(),
            "riders": con.execute("SELECT * FROM dim_riders").df(),
            "exp": con.execute("SELECT * FROM dim_experiment_assignment").df(),
            "cost_sheet": con.execute("SELECT * FROM raw_cost_sheet").df(),
        }
    finally:
        con.close()
    return {"summary": summary, "tables": tables, "paths": paths}


def test_raw_files_unchanged(pipeline_outputs: dict) -> None:
    assert pipeline_outputs["summary"]["raw_files_unchanged"] is True


def test_all_pipeline_validations_passed(pipeline_outputs: dict) -> None:
    summary = pipeline_outputs["summary"]
    failed = [c for c in summary["validations"] if not c["passed"]]
    assert not failed, f"Failed pipeline validations: {failed}"


def test_duplicate_count_checkpoint(pipeline_outputs: dict) -> None:
    """Profiling checkpoint: 3,702 canonical duplicate order_id rows removed."""
    removed = pipeline_outputs["tables"]["removed_duplicates"]
    audit = pipeline_outputs["summary"]["cleaning_audit"]
    assert len(removed) == 3702
    assert audit["duplicate_order_id_rows_removed"] == 3702
    assert audit["duplicate_canonical_conflicts"] == 0
    assert audit["exact_full_row_duplicates"] == 1133
    assert audit["semantic_duplicate_rows_removed"] == 2569
    assert audit["exact_full_row_duplicates"] + audit["semantic_duplicate_rows_removed"] == 3702


def test_canonical_order_ids_unique_after_cleaning(pipeline_outputs: dict) -> None:
    delivered = pipeline_outputs["tables"]["delivered"]
    refunds = pipeline_outputs["tables"]["refunds_linked"]
    test_orders = pipeline_outputs["tables"]["test_orders"]
    assert delivered["order_id"].is_unique
    assert refunds["order_id"].is_unique
    assert test_orders["order_id"].is_unique


def test_utc_rows_converted_to_ist_correctly(pipeline_outputs: dict) -> None:
    """Verify exact +05:30 shift for legacy_pos rows and identity for app rows."""
    sample = pd.DataFrame(
        {
            "created_at": ["2026-09-27T18:30:00Z", "2026-09-28 00:00:00"],
            "source_system": ["legacy_pos", "app"],
        }
    )
    out = normalize_timestamps_to_ist(sample)
    assert out.loc[0, "created_at_ist"] == pd.Timestamp("2026-09-28 00:00:00")
    assert out.loc[1, "created_at_ist"] == pd.Timestamp("2026-09-28 00:00:00")
    assert bool(out.loc[0, "is_night"]) is True
    assert bool(out.loc[0, "is_post_launch"]) is True
    assert bool(out.loc[0, "is_utc_raw"]) is True
    assert bool(out.loc[1, "is_utc_raw"]) is False

    # Verify raw UTC count checkpoint across full dataset
    raw_audit = pipeline_outputs["summary"]["cleaning_audit"]
    assert raw_audit["raw_utc_row_count"] == 102224

    # Verify delivered legacy_pos rows actually shifted +05:30 from raw UTC string
    delivered = pipeline_outputs["tables"]["delivered"]
    utc_deliv = delivered.loc[delivered["is_utc_raw"]].head(100)
    raw_parsed = pd.to_datetime(utc_deliv["created_at"], utc=True).dt.tz_convert(None)
    diff_minutes = (utc_deliv["created_at_ist"] - raw_parsed).dt.total_seconds() / 60.0
    assert (diff_minutes == 330.0).all()


def test_city_values_match_canonical_dimensions(pipeline_outputs: dict) -> None:
    t = pipeline_outputs["tables"]
    valid_cities = set(t["stores"]["city"].unique())
    assert valid_cities == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert set(t["delivered"]["city"].unique()) == valid_cities
    assert (t["delivered"]["city"] == t["delivered"]["store_city"]).all()


def test_no_test_orders_remain(pipeline_outputs: dict) -> None:
    delivered = pipeline_outputs["tables"]["delivered"]
    assert (delivered["is_test"] == False).all()  # noqa: E712
    assert (delivered["customer_id"] != "C_TEST_QA").all()
    assert (~delivered["order_id"].str.startswith("T")).all()


def test_no_orphan_refunds_and_no_excess_refunds(pipeline_outputs: dict) -> None:
    ref = pipeline_outputs["tables"]["refunds_linked"]
    assert ref["parent_gmv"].notna().all()
    assert (ref["refund_amount_abs"] <= ref["parent_gmv"] + 0.011).all()
    assert (~ref["exceeds_parent_gmv"]).all()


def test_delivered_minutes_non_null(pipeline_outputs: dict) -> None:
    delivered = pipeline_outputs["tables"]["delivered"]
    assert delivered["delivered_minutes"].notna().all()
    assert (delivered["discount"] <= delivered["gmv"]).all()


def test_no_night_orders_at_non_night_stores(pipeline_outputs: dict) -> None:
    delivered = pipeline_outputs["tables"]["delivered"]
    bad = delivered.loc[delivered["is_night"] & ~delivered["night_enabled"].astype(bool)]
    assert len(bad) == 0


def test_no_delivered_orders_in_closed_window(pipeline_outputs: dict) -> None:
    delivered = pipeline_outputs["tables"]["delivered"]
    closed = delivered.loc[
        (delivered["order_hour_ist"] >= CLOSED_START_HOUR)
        & (delivered["order_hour_ist"] < CLOSED_END_HOUR)
    ]
    assert len(closed) == 0


def test_no_night_orders_before_launch(pipeline_outputs: dict) -> None:
    delivered = pipeline_outputs["tables"]["delivered"]
    launch_ts = pd.Timestamp(LAUNCH_IST_STR)
    pre_night = delivered.loc[delivered["is_night"] & (delivered["created_at_ist"] < launch_ts)]
    assert len(pre_night) == 0


def test_financial_calculations_reconcile(pipeline_outputs: dict) -> None:
    t = pipeline_outputs["tables"]
    delivered = t["delivered"]
    ref_ledger = t["refunds_linked"]
    spine = t["night_spine"]
    cs = t["cost_sheet"].iloc[0]

    gm = float(cs["gross_margin_on_goods"])
    pkg = float(cs["packaging_cost_per_order"])
    night_fixed = float(cs["night_store_cost_per_store_per_night_inr"])

    # Packaging matches cost_sheet.json
    assert (delivered["packaging_cost"] == pkg).all()

    # Official net revenue & contribution margin identity
    expected_nr = gm * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    expected_cm = (
        expected_nr
        - delivered["rider_cost"]
        - delivered["packaging_cost"]
        - delivered["allocated_night_store_cost"]
    )
    assert (delivered["net_revenue"] - expected_nr).abs().max() < 1e-9
    assert (delivered["contribution_margin"] - expected_cm).abs().max() < 1e-9

    # Refund totals match without double-counting
    assert abs(ref_ledger["refund_amount_abs"].sum() - delivered["refund_amount_abs"].sum()) < 0.01

    # Refund-adjusted sensitivity reconciles
    expected_nr_adj = (
        gm * (delivered["gmv"] - delivered["refund_amount_abs"] - delivered["discount"])
        + delivered["delivery_fee"]
    )
    expected_cm_adj = (
        expected_nr_adj
        - delivered["rider_cost"]
        - delivered["packaging_cost"]
        - delivered["allocated_night_store_cost"]
    )
    assert (delivered["contribution_margin_refund_adj"] - expected_cm_adj).abs().max() < 1e-9

    # Night store fixed cost allocated equals active spine cost
    expected_spine_cost = int(t["stores"]["night_enabled"].sum()) * spine["night_date_ist"].nunique() * night_fixed
    assert abs(spine["night_store_cost_total"].sum() - expected_spine_cost) < 0.01
    active_spine_cost = spine.loc[~spine["is_zero_order_store_night"], "night_store_cost_total"].sum()
    assert abs(delivered["allocated_night_store_cost"].sum() - active_spine_cost) < 0.01


def test_zero_order_store_night_spine_unit() -> None:
    """Synthetic unit test verifying zero-order store-nights stay on the spine."""
    stores = pd.DataFrame(
        {
            "store_id": ["S1", "S2", "S3"],
            "city": ["Bengaluru", "Bengaluru", "Bengaluru"],
            "night_enabled": [True, True, False],
        }
    )
    orders = pd.DataFrame(
        {
            "order_id": ["O1"],
            "store_id": ["S1"],
            "order_date_ist": [pd.Timestamp("2026-09-28")],
            "is_post_launch": [True],
            "is_night": [True],
        }
    )
    cs = CostSheet(
        gross_margin_on_goods=0.22,
        packaging_cost_per_order=7.0,
        night_store_cost_per_store_per_night_inr=2300.0,
        notes="",
    )
    spine = build_night_store_spine(stores, orders, cs, launch_date_ist="2026-09-28")
    assert len(spine) == 2
    assert int(spine["is_zero_order_store_night"].sum()) == 1
    assert spine["night_store_cost_total"].sum() == 4600.0


def test_sql_views_match_python_pipeline(pipeline_outputs: dict) -> None:
    """Ensure SQL cleaning script in sql/01_clean_pipeline.sql produces identical counts."""
    paths = pipeline_outputs["paths"]
    sql_path = Path(__file__).resolve().parent.parent / "sql" / "01_clean_pipeline.sql"
    sql_text = sql_path.read_text(encoding="utf-8")

    con_py = duckdb.connect(str(paths.duckdb_path), read_only=True)
    try:
        py_delivered_cnt = int(con_py.execute("SELECT COUNT(*) FROM clean_delivered_orders").fetchone()[0])
        py_refund_abs = float(con_py.execute("SELECT SUM(refund_amount_abs) FROM clean_refunds_by_order").fetchone()[0])
        py_spine_cnt = int(con_py.execute("SELECT COUNT(*) FROM clean_night_store_spine").fetchone()[0])
    finally:
        con_py.close()

    con_sql = duckdb.connect(":memory:")
    try:
        register_raw_tables_duckdb(con_sql, paths.raw_dir)
        con_sql.execute(sql_text)
        sql_delivered_cnt = int(con_sql.execute("SELECT COUNT(*) FROM v_sql_delivered_orders").fetchone()[0])
        sql_refund_abs = float(con_sql.execute("SELECT SUM(refund_amount_abs) FROM v_sql_refunds_by_order").fetchone()[0])
        sql_spine_cnt = int(con_sql.execute("SELECT COUNT(*) FROM v_sql_night_store_spine").fetchone()[0])
    finally:
        con_sql.close()

    assert sql_delivered_cnt == py_delivered_cnt
    assert abs(sql_refund_abs - py_refund_abs) < 0.01
    assert sql_spine_cnt == py_spine_cnt
