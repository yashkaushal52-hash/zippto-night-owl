"""Build compact, deployment-ready Parquet & JSON assets for the Streamlit dashboard.

Reads ONLY from the verified Phase 2 DuckDB database and Phase 3 JSON/CSV reports.
Zero hardcoded business metrics. Output fits comfortably in a public GitHub repo (~0.5 MB).
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from src.config import PROCESSED_DATA_DIR, PROJECT_ROOT, REPORTS_DIR, hour_band_sql

DASHBOARD_DATA_DIR = PROJECT_ROOT / "dashboard" / "data"


def build_assets(duckdb_path: Path | None = None) -> dict[str, int]:
    db_path = duckdb_path or (PROCESSED_DATA_DIR / "zippto_night_owl.duckdb")
    DASHBOARD_DATA_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        # 1. Exact pre-aggregated daily slice powering instant multi-filter dashboard interactivity
        fact_daily_pq = (DASHBOARD_DATA_DIR / "fact_daily_slice.parquet").resolve().as_posix().replace("'", "''")
        con.execute(
            f"""
            COPY (
                SELECT
                    CAST(order_date_ist AS DATE) AS order_date,
                    1 + CAST(FLOOR(DATEDIFF('day', DATE '2026-08-03', CAST(order_date_ist AS DATE)) / 7.0) AS INTEGER) AS week_num,
                    is_post_launch,
                    city,
                    store_id,
                    night_enabled,
                    day_night,
                    is_night,
                    {hour_band_sql()} AS hour_band,
                    experiment_group,
                    COUNT(*)::BIGINT AS orders,
                    ROUND(SUM(gmv), 4) AS gross_gmv,
                    ROUND(SUM(discount), 4) AS discount,
                    ROUND(SUM(delivery_fee), 4) AS delivery_fee,
                    ROUND(SUM(refund_amount_abs), 4) AS refunded_gmv,
                    SUM(CASE WHEN has_refund THEN 1 ELSE 0 END)::BIGINT AS refunded_orders,
                    ROUND(SUM(net_revenue), 4) AS net_revenue,
                    ROUND(SUM(rider_cost), 4) AS rider_cost,
                    ROUND(SUM(packaging_cost), 4) AS packaging_cost,
                    ROUND(SUM(allocated_night_store_cost), 4) AS allocated_night_store_cost,
                    ROUND(SUM(net_revenue - rider_cost - packaging_cost), 4) AS variable_cm,
                    ROUND(SUM(contribution_margin), 4) AS official_cm,
                    ROUND(SUM(contribution_margin_refund_adj), 4) AS refund_adj_cm,
                    ROUND(SUM(contribution_margin - refund_amount_abs), 4) AS full_refund_stress_cm,
                    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END)::BIGINT AS on_time_orders,
                    SUM(CASE WHEN delivered_minutes < promised_minutes THEN 1 ELSE 0 END)::BIGINT AS strictly_faster_orders,
                    SUM(CASE WHEN delivered_minutes = promised_minutes THEN 1 ELSE 0 END)::BIGINT AS boundary_orders,
                    SUM(CASE WHEN delivered_minutes <= 10 THEN 1 ELSE 0 END)::BIGINT AS le_10_min_orders,
                    SUM(CASE WHEN delivered_minutes <= 15 THEN 1 ELSE 0 END)::BIGINT AS le_15_min_orders,
                    SUM(delivered_minutes) AS sum_delivered_minutes,
                    SUM(promised_minutes) AS sum_promised_minutes
                FROM clean_delivered_orders
                GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
                ORDER BY 1, 4, 5, 9, 10
            ) TO '{fact_daily_pq}' (FORMAT PARQUET, COMPRESSION ZSTD);
            """
        )

        # 2. Exact delivery-time distribution slice (by date, so the dashboard date filter applies)
        hist_pq = (DASHBOARD_DATA_DIR / "delivery_time_hist.parquet").resolve().as_posix().replace("'", "''")
        con.execute(
            f"""
            COPY (
                SELECT
                    CAST(order_date_ist AS DATE) AS order_date,
                    is_post_launch,
                    city,
                    store_id,
                    day_night,
                    {hour_band_sql()} AS hour_band,
                    experiment_group,
                    CAST(delivered_minutes AS INTEGER) AS delivered_minutes,
                    COUNT(*)::BIGINT AS orders
                FROM clean_delivered_orders
                GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
                ORDER BY 1, 2, 3, 4, 5, 6, 7, 8
            ) TO '{hist_pq}' (FORMAT PARQUET, COMPRESSION ZSTD);
            """
        )

        # 3. Complete night store spine (896 rows)
        spine_pq = (DASHBOARD_DATA_DIR / "night_store_spine.parquet").resolve().as_posix().replace("'", "''")
        con.execute(
            f"""
            COPY (
                SELECT
                    store_id,
                    city,
                    CAST(night_date_ist AS DATE) AS night_date,
                    1 + CAST(FLOOR(DATEDIFF('day', DATE '2026-08-03', CAST(night_date_ist AS DATE)) / 7.0) AS INTEGER) AS week_num,
                    night_order_count,
                    is_zero_order_store_night,
                    night_store_cost_total,
                    allocated_night_store_cost_per_order
                FROM clean_night_store_spine
                ORDER BY night_date, store_id
            ) TO '{spine_pq}' (FORMAT PARQUET, COMPRESSION ZSTD);
            """
        )

        # 4. Stores dimension
        stores_pq = (DASHBOARD_DATA_DIR / "dim_stores.parquet").resolve().as_posix().replace("'", "''")
        con.execute(f"COPY dim_stores TO '{stores_pq}' (FORMAT PARQUET, COMPRESSION ZSTD);")

        # 5. Repeat customers. Customers can't be added up across weeks, hours or stores, so each
        # selectable slice is counted here. Only counts are saved, never customer IDs.
        repeat_pq = (DASHBOARD_DATA_DIR / "repeat_rates.parquet").resolve().as_posix().replace("'", "''")
        con.execute(
            f"""
            COPY (
                WITH orders AS (
                    SELECT
                        customer_id, experiment_group, city, store_id, day_night, {hour_band_sql()} AS hour_band, is_post_launch,
                        1 + CAST(FLOOR(DATEDIFF('day', DATE '2026-08-03', CAST(order_date_ist AS DATE)) / 7.0) AS INTEGER) AS week_num
                    FROM clean_delivered_orders
                ),
                per_customer AS (
                    SELECT place, weeks, segment, experiment_group, customer_id, COUNT(*) AS n
                    FROM orders,
                        UNNEST([city, store_id]) AS p(place),
                        UNNEST(['all', CASE WHEN is_post_launch THEN 'post' ELSE 'pre' END, CAST(week_num AS VARCHAR)]) AS w(weeks),
                        UNNEST(['all', day_night, hour_band]) AS s(segment)
                    GROUP BY 1, 2, 3, 4, 5
                )
                SELECT place, weeks, segment, experiment_group, COUNT(*)::BIGINT AS customers, COUNT(*) FILTER (WHERE n >= 2)::BIGINT AS repeat_customers
                FROM per_customer
                GROUP BY 1, 2, 3, 4
                ORDER BY 1, 2, 3, 4
            ) TO '{repeat_pq}' (FORMAT PARQUET, COMPRESSION ZSTD);
            """
        )

        row_counts = {
            "fact_daily_slice": int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{fact_daily_pq}')").fetchone()[0]),
            "delivery_time_hist": int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{hist_pq}')").fetchone()[0]),
            "night_store_spine": int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{spine_pq}')").fetchone()[0]),
            "repeat_rates": int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{repeat_pq}')").fetchone()[0]),
            "dim_stores": int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{stores_pq}')").fetchone()[0]),
        }
    finally:
        con.close()

    # 6. Copy compact Phase 3 summaries & small CSVs into dashboard/data/ so the dashboard
    # works cleanly from a standalone deploy even without data/processed/.
    # Sanitize local filesystem path before embedding audit metadata in public bundle
    pipe_audit = json.loads((PROCESSED_DATA_DIR / "pipeline_audit.json").read_text(encoding="utf-8"))
    if "raw_data_dir" in pipe_audit:
        pipe_audit["raw_data_dir"] = Path(pipe_audit["raw_data_dir"]).name

    small_json_bundle = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "pipeline_audit": pipe_audit,
        "business_questions": json.loads((REPORTS_DIR / "business_question_results" / "all_answers.json").read_text(encoding="utf-8")),
        "unit_economics": json.loads((REPORTS_DIR / "unit_economics_results" / "unit_economics_summary.json").read_text(encoding="utf-8")),
        "experiment": json.loads((REPORTS_DIR / "experiment_results" / "experiment_summary.json").read_text(encoding="utf-8")),
        "bonus": json.loads((REPORTS_DIR / "bonus_results" / "bonus_summary.json").read_text(encoding="utf-8")),
        "audit": json.loads((REPORTS_DIR / "phase3_audit_results.json").read_text(encoding="utf-8")),
    }
    (DASHBOARD_DATA_DIR / "dashboard_summaries.json").write_text(
        json.dumps(small_json_bundle, indent=2), encoding="utf-8"
    )

    for rel_csv in (
        "experiment_results/exp_group_summary.csv",
        "experiment_results/exp_treatment_effects.csv",
        "experiment_results/exp_weekly_comparison.csv",
        "experiment_results/exp_city_level.csv",
        "experiment_results/exp_srm_by_city.csv",
        "experiment_results/exp_pre_launch_balance.csv",
        "experiment_results/exp_order_level_aov_and_costs.csv",
        "business_question_results/q08_night_repeat_rate.csv",
    ):
        src_path = REPORTS_DIR / rel_csv
        shutil.copy2(src_path, DASHBOARD_DATA_DIR / src_path.name)

    return row_counts


def main() -> None:
    counts = build_assets()
    total_bytes = sum(p.stat().st_size for p in DASHBOARD_DATA_DIR.iterdir() if p.is_file())
    print("Dashboard assets built:")
    for name, n in counts.items():
        print(f"  {name}: {n:,} rows")
    print(f"Total dashboard/data size: {total_bytes / 1024:.1f} KB")


if __name__ == "__main__":
    main()
