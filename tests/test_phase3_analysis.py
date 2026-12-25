"""Automated pytest suite for Phase 3 Business Questions, Unit Economics & Experiment."""

from __future__ import annotations

import copy
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from src.bonus_analysis import backtest, night_user_habit
from src.config import HOUR_BANDS, PROCESSED_DATA_DIR, PROJECT_ROOT, REPORTS_DIR, SQL_DIR
from src.phase3_audit import compare_with_saved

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
        assert not df.empty, f"Empty CSV output for {csv_path.name}"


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
        saved = pd.read_csv(BQ_RESULTS_DIR / sql_file.replace(".sql", ".csv"))
        fresh = pd.read_csv(io.StringIO(df.to_csv(index=False)))
        pd.testing.assert_frame_equal(fresh, saved, check_exact=False, rtol=1e-9, obj=sql_file)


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


def _audit_inputs() -> tuple[dict, dict, dict, dict]:
    paths = (
        REPORTS_DIR / "phase3_audit_results.json",
        BQ_RESULTS_DIR / "all_answers.json",
        UE_RESULTS_DIR / "unit_economics_summary.json",
        EXP_RESULTS_DIR / "experiment_summary.json",
    )
    return tuple(json.loads(p.read_text(encoding="utf-8")) for p in paths)


def test_independent_audit_matches_saved_results() -> None:
    audit, bq, ue, exp = _audit_inputs()
    checks = compare_with_saved(audit, bq, ue, exp)
    assert len(checks) >= 40
    assert [c["name"] for c in checks if not c["passed"]] == []
    assert audit["comparison"]["passed"] == audit["comparison"]["total"] == len(checks)


def test_independent_audit_detects_wrong_results() -> None:
    audit, bq, ue, exp = _audit_inputs()
    bad_bq, bad_exp = copy.deepcopy(bq), copy.deepcopy(exp)
    bad_bq["questions"]["q01"]["rows"][0]["delivered_orders"] += 1
    next(e for e in bad_exp["effects"] if e["metric"] == "night_cm_variable")["abs_diff"] += 0.5
    failed = {c["name"] for c in compare_with_saved(audit, bad_bq, ue, bad_exp) if not c["passed"]}
    assert failed == {"Q1 delivered orders", "Effect night_cm_variable"}


def test_rupee_output_works_when_redirected_on_windows() -> None:
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    code = "from src.config import use_utf8_output; use_utf8_output(); print('\u20b9-21.52')"
    out = subprocess.run([sys.executable, "-c", code], cwd=PROJECT_ROOT, env=env, capture_output=True, check=True)
    assert out.stdout.decode("utf-8").strip() == "₹-21.52"
    for module in ("business_questions", "unit_economics"):
        source = (PROJECT_ROOT / "src" / f"{module}.py").read_text(encoding="utf-8")
        assert "def main() -> None:\n    use_utf8_output()" in source


def test_repeat_rate_is_not_confused_with_its_lift() -> None:
    text = (REPORTS_DIR / "experiment_analysis.md").read_text(encoding="utf-8")
    assert "`+7.59%` repeat rate" not in text
    assert "rose from `17.63%` to `18.97%`" in text


# --- Hour bands, order value, bonus analyses ---


def test_hour_band_sql_matches_config_and_official_margins() -> None:
    sql = (ANALYSIS_SQL_DIR / "ue_by_hour_band.sql").read_text(encoding="utf-8")
    for label, end in HOUR_BANDS[:-1]:
        assert f"WHEN order_hour_ist < {end} THEN '{label}'" in sql
    df = _query("ue_by_hour_band.sql")
    total = df.loc[df["city"] == "All cities"].set_index("hour_band")
    by_city = df.loc[df["city"] != "All cities"].groupby("hour_band")

    assert total.loc["00:00–03:59", "orders"] == 29343
    assert total.loc["00:00–03:59", "cm_per_order_inr"] == -21.52
    assert (total.drop("00:00–03:59")["cm_per_order_inr"] > 0).all()
    assert abs(total["total_cm_inr"].sum() - (14030313.76 - 631513.43)) < 0.1
    pd.testing.assert_series_equal(by_city["orders"].sum(), total["orders"], check_names=False)
    assert (by_city["total_cm_inr"].sum() - total["total_cm_inr"]).abs().max() < 0.1
    q7 = _query("q07_city_most_negative_night_cm.sql").set_index("city")["contribution_margin_per_night_order_inr"]
    night = df.loc[(df["hour_band"] == "00:00–03:59") & (df["city"] != "All cities")].set_index("city")["cm_per_order_inr"]
    pd.testing.assert_series_equal(night.sort_index(), q7.sort_index(), check_names=False)


def test_order_value_effect_reconciles_and_is_not_significant() -> None:
    effects = {e["metric"]: e for e in json.loads((EXP_RESULTS_DIR / "experiment_summary.json").read_text(encoding="utf-8"))["effects"]}
    orders = pd.read_csv(EXP_RESULTS_DIR / "exp_order_level_aov_and_costs.csv").set_index(["experiment_group", "day_night"])["aov_gmv_inr"]
    for metric, segment in (("night_aov", "night"), ("day_aov", "day")):
        e = effects[metric]
        assert abs(e["control"] - orders["control", segment]) < 0.01
        assert abs(e["treatment"] - orders["free_delivery", segment]) < 0.01
        assert e["ci95_low"] < 0 < e["ci95_high"] and e["p_value"] > 0.05


def test_bonus_habit_and_forecast() -> None:
    s = json.loads((REPORTS_DIR / "bonus_results" / "bonus_summary.json").read_text(encoding="utf-8"))
    fresh = night_user_habit(_query("bonus_night_users_day_orders.sql"))
    assert fresh["night_users"]["customers"] == 8968
    assert fresh["night_users"]["customers"] + fresh["other_customers"]["customers"] == 42000
    assert s["habit"]["after_launch"]["diff"] == pytest.approx(fresh["after_launch"]["diff"])

    f = s["forecast"]
    assert f["weeks"] == [17, 18, 19, 20]
    assert sum(h["night_orders"] for h in f["history"]) == 29343
    recent = [h["night_orders"] for h in f["history"][-4:]]
    assert f["current_mix"]["weekly_orders"] == pytest.approx(sum(recent) / 4)
    for scenario in (f["current_mix"], f["all_pay_fee"]):
        assert scenario["weekly_low"] < scenario["weekly_orders"] < scenario["weekly_high"]
        expected = 4 * (scenario["weekly_orders"] * scenario["variable_cm_per_order"] - 16 * 7 * 2300)
        assert scenario["horizon_margin"] == pytest.approx(expected)


def test_backtest_prefers_the_right_method_on_known_patterns() -> None:
    line = backtest(pd.Series(range(100, 180, 10)).to_numpy(float))
    assert line["Straight-line trend"] == pytest.approx(0, abs=1e-6)
    flat = backtest(pd.Series([50.0] * 8).to_numpy())
    assert max(flat.values()) == pytest.approx(0, abs=1e-6)


def test_ai_judgment_and_memo_cover_the_brief() -> None:
    ai = (REPORTS_DIR / "ai_judgment.md").read_text(encoding="utf-8")
    for heading in ("## Where AI helped", "## How the work was checked", "## One place AI was wrong"):
        assert heading in ai
    memo = (REPORTS_DIR / "cfo_memo.md").read_text(encoding="utf-8")
    for heading in ("## Decision", "## Three pieces of evidence", "## Risks"):
        assert heading in memo
