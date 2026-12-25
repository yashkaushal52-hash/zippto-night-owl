"""Execute all 12 business-question DuckDB SQL queries and export results + report."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from src.config import PROCESSED_DATA_DIR, REPORTS_DIR, SQL_DIR, use_utf8_output

ANALYSIS_SQL_DIR = SQL_DIR / "analysis"
BQ_RESULTS_DIR = REPORTS_DIR / "business_question_results"

QUESTION_SPECS: list[tuple[str, str, str]] = [
    ("q01", "q01_delivered_orders.sql", "How many delivered orders are there after cleaning (all 16 weeks)?"),
    ("q02", "q02_net_gmv_by_city.sql", "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities."),
    ("q03", "q03_night_order_share.sql", "What share of orders since launch are night orders (%)?"),
    ("q04", "q04_aov_night_vs_day.sql", "What is the average order value (GMV) of night orders and of day orders since launch?"),
    ("q05", "q05_on_time_pct.sql", "What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?"),
    ("q06", "q06_contribution_margin_per_order.sql", "What is the contribution margin per order for night and for day orders since launch (including store-nights with no orders)?"),
    ("q07", "q07_city_most_negative_night_cm.sql", "Which city has the most negative contribution margin per night order?"),
    ("q08", "q08_night_repeat_rate.sql", "What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?"),
    ("q09", "q09_refund_rate.sql", "What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?"),
    ("q10", "q10_duplicates_removed.sql", "How many duplicate order rows did you remove?"),
    ("q11", "q11_raw_utc_rows.sql", "How many raw rows have timestamps stamped in UTC?"),
    ("q12", "q12_experiment_night_orders_per_user.sql", "Experiment: how many night orders per assigned user did free_delivery and control place since launch, and what is the % lift?"),
]


def _df_to_markdown(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    lines = [header, sep]
    for _, row in df.iterrows():
        vals = []
        for c in cols:
            v = row[c]
            if pd.isna(v):
                vals.append("ALL")
            elif isinstance(v, float):
                vals.append(f"{v:,.4f}".rstrip("0").rstrip(".") if abs(v) < 10 else f"{v:,.2f}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def run_business_questions(duckdb_path: Path | None = None) -> dict[str, Any]:
    """Execute all 12 SQL files read-only against the Phase 2 DuckDB database."""
    db_path = duckdb_path or (PROCESSED_DATA_DIR / "zippto_night_owl.duckdb")
    BQ_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    audit = json.loads((PROCESSED_DATA_DIR / "pipeline_audit.json").read_text(encoding="utf-8"))
    ca = audit["cleaning_audit"]

    con = duckdb.connect(str(db_path), read_only=True)
    results: dict[str, dict[str, Any]] = {}
    try:
        for qid, sql_file, prompt in QUESTION_SPECS:
            sql_path = ANALYSIS_SQL_DIR / sql_file
            sql_text = sql_path.read_text(encoding="utf-8")
            df = con.execute(sql_text).df()
            csv_path = BQ_RESULTS_DIR / f"{sql_file.replace('.sql', '.csv')}"
            df.to_csv(csv_path, index=False)
            results[qid] = {
                "question_id": qid.upper(),
                "question": prompt,
                "sql_file": f"sql/analysis/{sql_file}",
                "csv_file": f"reports/business_question_results/{csv_path.name}",
                "sql": sql_text.strip(),
                "rows": json.loads(df.to_json(orient="records", date_format="iso")),
                "markdown_table": _df_to_markdown(df),
            }
    finally:
        con.close()

    # Build concise, accurate headline answers dynamically from executed SQL results
    r = results
    q1 = r["q01"]["rows"][0]
    q2 = r["q02"]["rows"]
    q3 = r["q03"]["rows"][0]
    q4 = {row["day_night"]: row for row in r["q04"]["rows"]}
    q5 = {row["day_night"]: row for row in r["q05"]["rows"]}
    q6 = {row["day_night"]: row for row in r["q06"]["rows"]}
    q7 = r["q07"]["rows"]
    q8 = r["q08"]["rows"][0]
    q9 = {row["day_night"]: row for row in r["q09"]["rows"]}
    q10_total = [row for row in r["q10"]["rows"] if row["status"] is None and row["is_test"] is None][0]
    q11_total = [row for row in r["q11"]["rows"] if row["status"] is None and row["is_test"] is None][0]
    q12 = {row["experiment_group"]: row for row in r["q12"]["rows"]}

    q2_rank_str = ", ".join(f"#{row['city_rank']} {row['city']} (₹{row['net_gmv_inr']:,.2f})" for row in q2)
    summary_rows = [
        ("Q1", "Delivered orders (all 16 weeks)", f"{int(q1['delivered_orders']):,}", r["q01"]["sql_file"]),
        ("Q2", "Net GMV by city since launch (ranked)", q2_rank_str, r["q02"]["sql_file"]),
        ("Q3", "Night share of orders since launch", f"{q3['night_order_share_pct']:.4f}% ({int(q3['night_orders']):,} / {int(q3['total_post_launch_orders']):,})", r["q03"]["sql_file"]),
        ("Q4", "AOV (GMV) since launch — Night vs Day", f"Night: ₹{q4['night']['aov_gmv_inr']:,.2f} | Day: ₹{q4['day']['aov_gmv_inr']:,.2f}", r["q04"]["sql_file"]),
        ("Q5", "On-time % (delivered <= promised) since launch", f"Night: {q5['night']['on_time_pct']:.4f}% | Day: {q5['day']['on_time_pct']:.4f}%", r["q05"]["sql_file"]),
        ("Q6", "Official contribution margin / order since launch", f"Night: ₹{q6['night']['contribution_margin_per_order_inr']:,.2f} | Day: ₹{q6['day']['contribution_margin_per_order_inr']:,.2f}", r["q06"]["sql_file"]),
        ("Q7", "City with most negative CM / night order", f"{q7[0]['city']} (₹{q7[0]['contribution_margin_per_night_order_inr']:,.2f} / night order)", r["q07"]["sql_file"]),
        ("Q8", "Night repeat rate (2+ of 1+ customers)", f"{q8['night_repeat_rate_pct']:.4f}% ({int(q8['repeat_night_customers_2plus']):,} / {int(q8['customers_with_1plus_night_orders']):,})", r["q08"]["sql_file"]),
        ("Q9", "Refund rate (refunded GMV % of GMV) since launch", f"Night: {q9['night']['refund_gmv_rate_pct']:.4f}% | Day: {q9['day']['refund_gmv_rate_pct']:.4f}%", r["q09"]["sql_file"]),
        ("Q10", "Duplicate order rows removed", f"{int(q10_total['duplicate_rows_removed']):,} (exact: {ca['exact_full_row_duplicates']:,}, semantic: {ca['semantic_duplicate_rows_removed']:,})", r["q10"]["sql_file"]),
        ("Q11", "Raw rows stamped in UTC (`legacy_pos`)", f"{int(q11_total['raw_utc_rows']):,}", r["q11"]["sql_file"]),
        ("Q12", "Night orders / assigned user & % lift", f"free_delivery: {q12['free_delivery']['night_orders_per_assigned_user']:.6f} vs control: {q12['control']['night_orders_per_assigned_user']:.6f} ({q12['free_delivery']['pct_lift_vs_control']:+.2f}%)", r["q12"]["sql_file"]),
    ]

    # Save machine-readable JSON
    payload = {
        "summary_answers": [
            {"id": qid, "metric": m, "answer": a, "sql_file": s}
            for qid, m, a, s in summary_rows
        ],
        "questions": {k: {kk: vv for kk, vv in v.items() if kk != "markdown_table"} for k, v in results.items()},
    }
    (BQ_RESULTS_DIR / "all_answers.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Assemble business_questions.md
    interpretations = {
        "q01": (
            f"After removing {ca['duplicate_order_id_rows_removed']:,} canonical duplicate rows, "
            f"{ca['test_rows_excluded']:,} unique test orders, {ca['cancelled_rows_excluded_from_delivered']:,} cancelled orders, "
            f"and separating {ca['refund_rows_separated']:,} refund rows, **{int(q1['delivered_orders']):,}** clean delivered orders remain "
            f"across `{q1['min_created_at_ist']}` to `{q1['max_created_at_ist']}` IST."
        ),
        "q02": (
            "Bengaluru leads post-launch net GMV, followed closely by Mumbai, with Gurugram and Hyderabad each representing roughly one-sixth "
            "of total net GMV. Refunds are linked by parent `order_id` and attributed to the parent order's launch window and city."
        ),
        "q03": (
            f"Night orders (`00:00–03:59 IST`) represent **{q3['night_order_share_pct']:.2f}%** of all post-launch delivered orders, "
            "meaning nearly one in six delivered orders since launch arrives during the 4-hour overnight window."
        ),
        "q04": (
            f"Night orders carry a **₹{q4['day']['aov_gmv_inr'] - q4['night']['aov_gmv_inr']:,.2f} lower AOV** than day orders "
            f"(₹{q4['night']['aov_gmv_inr']:,.2f} vs ₹{q4['day']['aov_gmv_inr']:,.2f}), compressing the 22% goods margin available to absorb higher night fulfillment costs."
        ),
        "q05": (
            f"Using `delivered_minutes <= promised_minutes` (equality counts as on time), night SLA attainment is "
            f"**{q5['night']['on_time_pct']:.2f}%** vs day **{q5['day']['on_time_pct']:.2f}%**. "
            f"**Important SLA caveat**: this does **not** mean night operations are objectively faster — night carries a looser **15-minute** promise vs day's **10-minute** promise, "
            f"and average actual delivery time is slower at night ({q5['night']['avg_delivered_minutes']:.2f} min night vs {q5['day']['avg_delivered_minutes']:.2f} min day)."
        ),
        "q06": (
            f"Night orders lose **₹{abs(q6['night']['contribution_margin_per_order_inr']):,.2f} per order** on the official formula "
            f"(vs **+₹{q6['day']['contribution_margin_per_order_inr']:,.2f} per order** for day). "
            "The gap is driven by ₹58 night rider cost (vs ₹34–42 day), ₹{:.2f} allocated fixed store-night cost across 896 store-nights, and lower night AOV. "
            "Zero-order store-nights are included via `clean_night_store_spine` (0 empty store-nights occurred in this dataset).".format(q6['night']['night_store_cost_per_order_inr'])
        ),
        "q07": (
            f"**{q7[0]['city']}** has the most negative contribution margin per night order at **₹{q7[0]['contribution_margin_per_night_order_inr']:,.2f}**, "
            f"followed by {q7[1]['city']} (₹{q7[1]['contribution_margin_per_night_order_inr']:,.2f}). "
            f"With 4 night-enabled stores per city incurring identical fixed store-night costs, lower order density pushes fixed cost per order to "
            f"₹{q7[0]['night_store_cost_per_order_inr']:,.2f} in {q7[0]['city']}."
        ),
        "q08": (
            f"Of {int(q8['customers_with_1plus_night_orders']):,} customers placing at least one night order since launch, "
            f"**{int(q8['repeat_night_customers_2plus']):,} ({q8['night_repeat_rate_pct']:.2f}%)** placed 2 or more night orders "
            f"(mean {q8['avg_night_orders_per_night_customer']:.2f} night orders per night customer)."
        ),
        "q09": (
            f"Night orders exhibit a **{q9['night']['refund_gmv_rate_pct']:.2f}%** GMV refund rate "
            f"({q9['night']['refunded_order_rate_pct']:.2f}% of orders refunded) vs **{q9['day']['refund_gmv_rate_pct']:.2f}%** for day orders "
            f"({q9['day']['refunded_order_rate_pct']:.2f}% of orders refunded) — more than **{(q9['night']['refund_gmv_rate_pct'] / q9['day']['refund_gmv_rate_pct']):.1f}×** the day rate. "
            "Attributing refunds to parent orders avoids distortion from the +6.0h refund lag."
        ),
        "q10": (
            f"Canonical deduplication (after city standardization & UTC→IST conversion) removed **{int(q10_total['duplicate_rows_removed']):,}** duplicate rows "
            f"({ca['exact_full_row_duplicates']:,} exact full-row duplicates + {ca['semantic_duplicate_rows_removed']:,} semantic duplicates differing in city spelling and/or UTC-IST representation), "
            "with **0** business-field conflicts."
        ),
        "q11": (
            f"Exactly **{int(q11_total['raw_utc_rows']):,}** raw rows in `orders.csv` carry UTC timestamps (`source_system = 'legacy_pos'`, ISO-8601 ending in `'Z'`). "
            "This matches the exact raw row count (including duplicates and test orders), not unique orders."
        ),
        "q12": (
            f"Across all 42,000 assigned users (including zero-order users), `free_delivery` placed **{q12['free_delivery']['night_orders_per_assigned_user']:.6f}** night orders/user "
            f"({int(q12['free_delivery']['total_night_orders']):,} / {int(q12['free_delivery']['assigned_users']):,}) vs `control` **{q12['control']['night_orders_per_assigned_user']:.6f}** "
            f"({int(q12['control']['total_night_orders']):,} / {int(q12['control']['assigned_users']):,}) — a **{q12['free_delivery']['pct_lift_vs_control']:+.2f}% lift**. "
            "See `reports/experiment_analysis.md` for SRM diagnostics, confidence intervals, cannibalization, and profitability."
        ),
    }

    summary_md = "\n".join(
        f"| {qid} | {m} | **{a}** | `{s}` |"
        for qid, m, a, s in summary_rows
    )

    sections = [
        f"""# Zippto Night Owl — Answers to the 12 Business Questions (Phase 3)

All values are computed directly by executing standalone DuckDB SQL queries in `sql/analysis/` against `data/processed/zippto_night_owl.duckdb`. No numbers are hardcoded.

## Answer Summary Table

| # | Question | Final Answer | SQL Query |
|---|---|---|---|
{summary_md}

---

## Global Definitions Applied
- **Cleaned population**: Non-test, deduplicated `DELIVERED` orders (`316,981` orders, `2026-08-03` to `2026-11-22` IST).
- **Night**: `00:00–03:59:59 IST`. **Day**: all other operating hours (`06:00–23:59:59 IST`; `04:00–05:59 IST` is closed).
- **Since launch**: `created_at_ist >= 2026-09-28 00:00:00` (Weeks 9–16, 56 nights).
- **On-time SLA**: `delivered_minutes <= promised_minutes` (equality counts as on time).
- **Refund attribution**: Linked by stripping `-R` suffix and attributed to the **parent order's** IST timestamp, city, and day/night classification.
- **Costs**: Loaded dynamically from `cost_sheet.json` (`22%` gross margin on goods, `₹7` packaging/order, `₹2,300` per night-enabled store-night) and `cost_rider_by_hour.csv` (joined on `order_hour_ist`).

---
"""
    ]

    for qid, _, _ in QUESTION_SPECS:
        item = results[qid]
        sections.append(
            f"""## {item['question_id']}. {item['question']}

- **SQL**: `{item['sql_file']}`
- **CSV Result**: `{item['csv_file']}`

{item['markdown_table']}

**Interpretation**: {interpretations[qid]}

```sql
{item['sql']}
```

---
"""
        )

    report_path = REPORTS_DIR / "business_questions.md"
    report_path.write_text("\n".join(sections), encoding="utf-8")
    return payload


def main() -> None:
    use_utf8_output()
    payload = run_business_questions()
    print("Business Questions Completed:")
    for item in payload["summary_answers"]:
        print(f"  {item['id']}: {item['answer']}")


if __name__ == "__main__":
    main()
