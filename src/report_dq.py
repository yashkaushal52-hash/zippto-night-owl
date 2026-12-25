"""Generate reports/data_quality_report.md dynamically from pipeline_audit.json."""

from __future__ import annotations

import json
from pathlib import Path

from src.config import PROCESSED_DATA_DIR, REPORTS_DIR


def render_report(audit: dict) -> str:
    ca = audit["cleaning_audit"]
    ra = audit["refund_audit"]
    dc = audit["date_coverage"]
    cs = audit["cost_sheet"]
    validations = audit["validations"]
    passed_cnt = sum(1 for v in validations if v["passed"])
    total_cnt = len(validations)

    raw_city_lines = "\n".join(
        f"| `{city}` | {cnt:,} |"
        for city, cnt in sorted(ca["raw_city_counts"].items(), key=lambda kv: -kv[1])
    )
    utc_status_lines = "\n".join(
        f"| `{st}` | {cnt:,} |"
        for st, cnt in sorted(ca["raw_utc_by_status"].items())
    )
    dup_status_lines = "\n".join(
        f"| `{st}` | {cnt:,} |"
        for st, cnt in sorted(ca["duplicate_rows_by_status"].items())
    )
    test_status_lines = "\n".join(
        f"| `{st}` | {cnt:,} |"
        for st, cnt in sorted(ca["test_rows_by_status"].items())
    )
    val_lines = "\n".join(
        f"| `{v['name']}` | {'PASS' if v['passed'] else 'FAIL'} | {v['detail']} |"
        for v in validations
    )
    checksum_lines = "\n".join(
        f"| `{fn}` | `{sha[:16]}...` |"
        for fn, sha in sorted(audit["raw_checksums_sha256"].items())
    )

    return f"""# Zippto Night Owl — Data Quality & Cleaning Report (Phase 2)

Generated automatically from `data/processed/pipeline_audit.json` (zero hardcoded metrics).

- **Generated at (UTC):** `{audit['generated_at_utc']}`
- **Raw dataset directory:** `{Path(audit['raw_data_dir']).name}` (configured via `ZIPPTO_RAW_DATA_DIR`)
- **Raw files unchanged (SHA-256 verified):** `{'YES' if audit['raw_files_unchanged'] else 'NO'}`
- **Validation summary:** **{passed_cnt} / {total_cnt} checks passed**

---

## 1. Raw Source Table Counts

| Table | Raw Row Count |
|---|---:|
| `raw_orders` | {audit['raw_table_counts']['raw_orders']:,} |
| `raw_customers` | {audit['raw_table_counts']['raw_customers']:,} |
| `raw_stores` | {audit['raw_table_counts']['raw_stores']:,} |
| `raw_riders` | {audit['raw_table_counts']['raw_riders']:,} |
| `raw_experiment_assignment` | {audit['raw_table_counts']['raw_experiment_assignment']:,} |
| `raw_cost_rider_by_hour` | {audit['raw_table_counts']['raw_cost_rider_by_hour']:,} |

Cost sheet loaded dynamically from `cost_sheet.json`:
- `gross_margin_on_goods`: `{cs['gross_margin_on_goods']}`
- `packaging_cost_per_order`: `₹{cs['packaging_cost_per_order']:.2f}`
- `night_store_cost_per_store_per_night_inr`: `₹{cs['night_store_cost_per_store_per_night_inr']:,.2f}`

---

## 2. Orders Cleaning Funnel

| Stage | Row Count | Delta / Notes |
|---|---:|---|
| Raw `orders.csv` rows | {ca['raw_row_count']:,} | Unmodified source snapshot |
| Canonical duplicate rows removed | {ca['duplicate_order_id_rows_removed']:,} | Exact full-row: {ca['exact_full_row_duplicates']:,}; semantic (city/UTC-IST): {ca['semantic_duplicate_rows_removed']:,} |
| Unique orders after deduplication | {ca['unique_orders_after_dedup']:,} | Canonical conflicts: {ca['duplicate_canonical_conflicts']} |
| Test orders excluded (`is_test = True`) | {ca['test_rows_excluded']:,} | Retained in `clean_test_orders` audit table |
| Unique non-test orders | {ca['non_test_unique_rows']:,} | — |
| Cancelled orders separated | {ca['cancelled_rows_excluded_from_delivered']:,} | Retained in `clean_cancelled_orders` |
| Refund rows separated (`-R` suffix) | {ca['refund_rows_separated']:,} | Linked 1:1 / many:1 in `clean_refunds_linked` & `clean_refunds_by_order` |
| **Clean delivered orders (analytical table)** | **{ca['delivered_rows_clean']:,}** | Stored in `clean_delivered_orders` |

---

## 3. Cleaning Operations & Affected Rows

### A. City Name Standardization
Total raw rows modified from variant spellings to canonical names: **{ca['city_rows_standardized']:,}**.

| Raw `city` Value | Raw Row Count |
|---|---:|
{raw_city_lines}

### B. Timezone Normalization (`legacy_pos` UTC → IST, `app` IST)
Total raw UTC rows converted (`+05:30` to IST): **{ca['raw_utc_row_count']:,}** (`{ca['raw_utc_test_count']:,}` of these are test rows).

| Status | Raw UTC Rows |
|---|---:|
{utc_status_lines}

### C. Canonical Deduplication (`order_id`)
Naive exact full-row deduplication detects only **{ca['exact_full_row_duplicates']:,}** rows. After normalizing `city` and converting `created_at` to IST (ignoring `source_system`), **{ca['duplicate_order_id_rows_removed']:,}** duplicate rows are identified with **{ca['duplicate_canonical_conflicts']}** canonical business-field conflicts.

| Status | Duplicate Rows Removed |
|---|---:|
{dup_status_lines}

Preference rule when selecting the retained row:
1. Prefer `source_system = 'app'` (native IST timestamp).
2. Prefer exact canonical city spelling (`city_raw == city`).
3. Deterministic tie-break on original row order.

### D. Test Order Exclusion
All **{ca['test_rows_excluded']:,}** unique test orders (`is_test = True`, `customer_id = 'C_TEST_QA'`, `order_id LIKE 'T%'`) are excluded from analytical tables and preserved in `clean_test_orders`.

| Status | Excluded Test Rows |
|---|---:|
{test_status_lines}

---

## 4. Refund Separation & Reconciliation

Refund transactions are never discarded. They are separated, linked to their parent delivered order by removing the `-R` suffix, and attributed to the **parent order's** IST timestamp (`day_night`, `is_post_launch`).

| Metric | Value |
|---|---:|
| Unique refund rows linked | {ra['refund_row_count']:,} |
| Unique parent orders refunded | {ra['unique_parent_orders_refunded']:,} |
| Orphan refunds (no delivered parent) | {ra['orphan_refund_count']} |
| Refunds exceeding parent GMV | {ra['refund_exceeds_parent_gmv_count']} |
| Full-GMV refunds | {ra['full_refund_count']:,} |
| Partial-GMV refunds | {ra['partial_refund_count']:,} |
| Total refunded GMV (abs INR) | ₹{ra['total_refund_gmv_abs']:,.2f} |
| Refund lag vs parent order (hours) | min `{ra['min_refund_lag_hours']}` / max `{ra['max_refund_lag_hours']}` |
| Crossing day/night boundary | {ra['cross_day_night_boundary_count']:,} |
| Crossing launch boundary | {ra['cross_launch_boundary_count']:,} |
| Refund timestamp after 16-week order window | {ra['post_window_refund_timestamp_count']:,} |

---

## 5. Date Coverage & Night Store Spine

- **Delivered orders span (IST):** `{dc['delivered_min_ist']}` to `{dc['delivered_max_ist']}`
- **Post-launch night spine window:** `{dc['post_launch_min_date']}` to `{dc['post_launch_max_date']}`
- **Spine rows (`store_id × night_date`):** `{dc['night_store_spine_rows']:,}`
- **Zero-order store-nights on spine:** `{dc['zero_order_store_nights']}`

---

## 6. Automated Validation Checks

| Check | Status | Details |
|---|---|---|
{val_lines}

---

## 7. Raw File Integrity (SHA-256 Prefix)

| File | SHA-256 (prefix) |
|---|---|
{checksum_lines}
"""


def main() -> None:
    audit_path = PROCESSED_DATA_DIR / "pipeline_audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    report_path = REPORTS_DIR / "data_quality_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_report(audit), encoding="utf-8")
    print(f"Wrote {report_path}")


if __name__ == "__main__":
    main()
