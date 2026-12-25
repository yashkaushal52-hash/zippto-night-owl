"""Automated pytest suite for Phase 3 Business Questions, Unit Economics & Experiment."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from src.config import PROCESSED_DATA_DIR, REPORTS_DIR, SQL_DIR

ANALYSIS_SQL_DIR = SQL_DIR / "analysis"
BQ_RESULTS_DIR = REPORTS_DIR / "business_question_results"
UE_RESULTS_DIR = REPORTS_DIR / "unit_economics_results"
EXP_RESULTS_DIR = REPORTS_DIR / "experiment_results"
DB_PATH = PROCESSED_DATA_DIR / "zippto_night_owl.duckdb"


def _query(sql_file: str) -> pd.DataFrame:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        return con.execute((ANALYSIS_SQL_DIR / sql_file).read_text(encoding="utf-8")).df()
    finally:
        con.close()


def test_all_12_bq_sql_files_and_csvs_exist() -> None:
    sql_files = sorted(ANALYSIS_SQL_DIR.glob("q*.sql"))
    assert len(sql_files) == 12
    for sql_file in sql_files:
        csv_path = BQ_RESULTS_DIR / sql_file.name.replace(".sql", ".csv")
        assert csv_path.is_file(), f"Missing CSV output for {sql_file.name}"
        df = pd.read_csv(csv_path)
        assert not df.empty, f"Empty CSV output for {csv_file.name}"


def test_bq_sql_outputs_match_saved_csvs() -> None:
    expected_columns = {
        "q01_delivered_orders.sql": {"delivered_orders", "unique_order_ids"},
        "q02_net_gmv_by_city.sql": {"city_rank", "city", "net_gmv_inr"},
        "q03_night_order_share.sql": {"night_order_share_pct", "night_orders", "total_post_launch_orders"},
        "q04_aov_night_vs_day.sql": {"day_night", "aov_gmv_inr"},
        "q05_on_time_pct.sql": {"day_night", "on_time_pct"},
        "q06_contribution_margin_per_order.sql": {"day_night", "contribution_margin_per_order_inr"},
        "q07_city_most_negative_night_cm.sql": {"most_negative_rank", "city", "contribution_margin_per_night_order_inr"},
        "q08_night_repeat_rate.sql": {"night_repeat_rate_pct", "repeat_night_customers_2plus", "customers_with_1plus_night_orders"},
        "q09_refund_rate.sql": {"day_night", "refund_gmv_rate_pct"},
        "q10_duplicates_removed.sql": {"status", "is_test", "duplicate_rows_removed"},
        "q11_raw_utc_rows.sql": {"status", "is_test", "raw_utc_rows"},
        "q12_experiment_night_orders_per_user.sql": {"experiment_group", "assigned_users", "night_orders_per_assigned_user", "pct_lift_vs_control"},
    }
    for sql_file, req_cols in expected_columns.items():
        df = _query(sql_file)
        assert req_cols.issubset(set(df.columns)), f"{sql_file} missing columns {req_cols - set(df.columns)}"
        assert len(df) >= 1


def test_q1_q10_q11_checkpoints() -> None:
    q1 = _query("q01_delivered_orders.sql").iloc[0]
    assert int(q1["delivered_orders"]) == 316981
    assert int(q1["unique_order_ids"]) == 316981

    q10 = _query("q10_duplicates_removed.sql")
    q10_total = q10.loc[q10["status"].isna() & q10["is_test"].isna(), "duplicate_rows_removed"].iloc[0]
    assert int(q10_total) == 3702

    q11 = _query("q11_raw_utc_rows.sql")
    q11_total = q11.loc[q11["status"].isna() & q11["is_test"].isna(), "raw_utc_rows"].iloc[0]
    assert int(q11_total) == 102224


def test_refunds_attributed_to_parent_orders_no_leakage() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        q2_sum = float(
            con.execute("SELECT SUM(net_gmv_inr) FROM (" + (ANALYSIS_SQL_DIR / "q02_net_gmv_by_city.sql").read_text()[:-2] + ")").fetchone()[0]
        )
        direct_sum = float(
            con.execute(
                """
                SELECT SUM(o.gmv) - COALESCE(SUM(r.refund_amount_abs), 0.0)
                FROM clean_delivered_orders o
                LEFT JOIN clean_refunds_by_order r ON o.order_id = r.order_id
                WHERE o.is_post_launch
                """
            ).fetchone()[0]
        )
    finally:
        con.close()
    assert abs(q2_sum - direct_sum) < 0.05


def test_experiment_population_and_zero_order_inclusion() -> None:
    cust_df = _query("exp_customer_level.sql")
    assert len(cust_df) == 42000
    assert cust_df["customer_id"].is_unique
    grp_counts = cust_df["experiment_group"].value_counts().to_dict()
    assert grp_counts == {"control": 20902, "free_delivery": 21098}
    # Zero-order customers must be present
    assert int((cust_df["total_orders"] == 0).sum()) > 0
    assert int((cust_df["night_orders"] == 0).sum()) > 0


def test_experiment_totals_reconcile_to_q12_and_delivered_orders() -> None:
    cust_df = _query("exp_customer_level.sql")
    q12 = _query("q12_experiment_night_orders_per_user.sql")
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        post_deliv_cnt = int(con.execute("SELECT COUNT(*) FROM clean_delivered_orders WHERE is_post_launch").fetchone()[0])
        post_night_cnt = int(con.execute("SELECT COUNT(*) FROM clean_delivered_orders WHERE is_post_launch AND is_night").fetchone()[0])
        test_cnt = int(con.execute("SELECT COUNT(*) FROM clean_delivered_orders WHERE is_test").fetchone()[0])
        dup_cnt = int(con.execute("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM clean_delivered_orders").fetchone()[0])
    finally:
        con.close()

    assert test_cnt == 0
    assert dup_cnt == 0
    assert int(cust_df["total_orders"].sum()) == post_deliv_cnt
    assert int(cust_df["night_orders"].sum()) == post_night_cnt
    assert int(q12["total_night_orders"].sum()) == post_night_cnt


def test_unit_economics_and_spine_reconcile_with_phase2() -> None:
    rec = _query("ue_reconciliation.sql").iloc[0]
    assert int(rec["spine_rows"]) == 896
    assert abs(float(rec["spine_night_store_cost_inr"]) - 896 * 2300.0) < 0.01
    assert abs(float(rec["orders_allocated_night_cost_inr"]) - float(rec["spine_night_store_cost_inr"])) < 0.01
    assert float(rec["day_night_cost_leakage"]) == 0.0
    assert float(rec["pre_launch_night_cost_leakage"]) == 0.0
    assert abs(float(rec["net_revenue_inr"]) - float(rec["net_revenue_recomputed_inr"])) < 0.02
    assert abs(float(rec["total_cm_inr"]) - float(rec["total_cm_recomputed_inr"])) < 0.02
    assert abs(float(rec["refund_ledger_total_inr"]) - float(rec["refund_attached_total_inr"])) < 0.02


def test_phase3_reports_and_summaries_generated() -> None:
    for p in (
        REPORTS_DIR / "business_questions.md",
        REPORTS_DIR / "unit_economics.md",
        REPORTS_DIR / "experiment_analysis.md",
        BQ_RESULTS_DIR / "all_answers.json",
        UE_RESULTS_DIR / "unit_economics_summary.json",
        EXP_RESULTS_DIR / "experiment_summary.json",
    ):
        assert p.is_file(), f"Missing deliverable: {p}"
        assert p.stat().st_size > 200

    ue_summary = json.loads((UE_RESULTS_DIR / "unit_economics_summary.json").read_text(encoding="utf-8"))
    assert ue_summary["all_reconciled"] is True
    exp_summary = json.loads((EXP_RESULTS_DIR / "experiment_summary.json").read_text(encoding="utf-8"))
    assert exp_summary["integrity"]["total_assigned"] == 42000
    assert exp_summary["integrity"]["duplicate_assignments"] == 0
    assert exp_summary["recommendation"] == "STOP"


def test_memo_does_not_claim_every_night_order_is_profitable() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        orders, negative, avg_cm = con.execute(
            """
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE net_revenue - rider_cost - packaging_cost < 0),
                   AVG(net_revenue - rider_cost - packaging_cost)
            FROM clean_delivered_orders
            WHERE is_post_launch AND is_night AND experiment_group = 'control'
            """
        ).fetchone()
    finally:
        con.close()
    memo = (REPORTS_DIR / "cfo_memo.md").read_text(encoding="utf-8").replace("*", "")

    assert negative > 0
    assert "every night order" not in memo.lower()
    assert f"the average night order generates +₹{avg_cm:.2f}" in memo
    assert f"{negative:,} of {orders:,}, or {100 * negative / orders:.1f}%" in memo
