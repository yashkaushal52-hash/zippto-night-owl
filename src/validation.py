"""Programmatic data-quality, referential integrity, and financial reconciliation checks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from src.config import CLOSED_END_HOUR, CLOSED_START_HOUR, LAUNCH_IST_STR
from src.ingestion import CostSheet


@dataclass(frozen=True)
class ValidationCheck:
    name: str
    passed: bool
    detail: str
    metric_value: Any = None


def run_all_validations(
    *,
    raw_orders: pd.DataFrame,
    deduped_all: pd.DataFrame,
    removed_duplicates: pd.DataFrame,
    delivered_orders: pd.DataFrame,
    refunds_linked: pd.DataFrame,
    refunds_by_order: pd.DataFrame,
    night_spine: pd.DataFrame,
    customers: pd.DataFrame,
    stores: pd.DataFrame,
    riders: pd.DataFrame,
    experiment_assignment: pd.DataFrame,
    cost_sheet: CostSheet,
) -> list[ValidationCheck]:
    """Execute full suite of data-quality & reconciliation validations."""
    checks: list[ValidationCheck] = []
    launch_ts = pd.Timestamp(LAUNCH_IST_STR)

    # 1. Row accounting conservation
    accounted = len(deduped_all) + len(removed_duplicates)
    checks.append(
        ValidationCheck(
            name="raw_row_conservation",
            passed=(accounted == len(raw_orders)),
            detail=f"deduped_all ({len(deduped_all)}) + removed_duplicates ({len(removed_duplicates)}) == raw_orders ({len(raw_orders)})",
            metric_value=accounted,
        )
    )

    # 2. Canonical order IDs unique after deduplication
    dup_after = int(deduped_all["order_id"].duplicated().sum())
    checks.append(
        ValidationCheck(
            name="unique_order_ids_after_dedup",
            passed=(dup_after == 0),
            detail=f"Duplicate order_ids remaining in deduped_all: {dup_after}",
            metric_value=dup_after,
        )
    )

    # 3. City standardization matches canonical store/customer/rider dimensions
    canonical_cities = set(stores["city"].unique()) | set(customers["city"].unique()) | set(riders["city"].unique())
    order_cities = set(delivered_orders["city"].unique())
    bad_cities = sorted(order_cities - canonical_cities)
    checks.append(
        ValidationCheck(
            name="canonical_city_values",
            passed=(len(bad_cities) == 0),
            detail=f"Unexpected cities in delivered_orders: {bad_cities}; valid={sorted(canonical_cities)}",
            metric_value=sorted(order_cities),
        )
    )

    # 4. City matches store dimension 100%
    city_mismatch = int((delivered_orders["city"] != delivered_orders["store_city"]).sum())
    checks.append(
        ValidationCheck(
            name="city_matches_store_dim",
            passed=(city_mismatch == 0),
            detail=f"Order city vs store city mismatches: {city_mismatch}",
            metric_value=city_mismatch,
        )
    )

    # 5. No test orders remain in analytical tables
    test_in_delivered = int(delivered_orders["is_test"].sum())
    qa_in_delivered = int((delivered_orders["customer_id"] == "C_TEST_QA").sum())
    checks.append(
        ValidationCheck(
            name="no_test_orders_in_delivered",
            passed=(test_in_delivered == 0 and qa_in_delivered == 0),
            detail=f"is_test=True: {test_in_delivered}, customer C_TEST_QA: {qa_in_delivered}",
            metric_value=test_in_delivered + qa_in_delivered,
        )
    )

    # 6. Referential integrity on non-test delivered orders
    orphan_cust = int((~delivered_orders["customer_id"].isin(customers["customer_id"])).sum())
    orphan_store = int((~delivered_orders["store_id"].isin(stores["store_id"])).sum())
    orphan_rider = int((~delivered_orders["rider_id"].isin(riders["rider_id"])).sum())
    orphan_exp = int((~delivered_orders["customer_id"].isin(experiment_assignment["customer_id"])).sum())
    checks.append(
        ValidationCheck(
            name="referential_integrity_delivered",
            passed=(orphan_cust == 0 and orphan_store == 0 and orphan_rider == 0 and orphan_exp == 0),
            detail=f"Orphans — customers: {orphan_cust}, stores: {orphan_store}, riders: {orphan_rider}, exp: {orphan_exp}",
            metric_value=orphan_cust + orphan_store + orphan_rider + orphan_exp,
        )
    )

    # 7. No orphan refunds
    orphan_ref = int(refunds_linked["parent_gmv"].isna().sum())
    checks.append(
        ValidationCheck(
            name="no_orphan_refunds",
            passed=(orphan_ref == 0),
            detail=f"Refund rows without a matching delivered parent order: {orphan_ref}",
            metric_value=orphan_ref,
        )
    )

    # 8. No refund exceeds parent GMV
    excess_ref = int(refunds_linked["exceeds_parent_gmv"].sum())
    checks.append(
        ValidationCheck(
            name="no_refund_exceeds_parent_gmv",
            passed=(excess_ref == 0),
            detail=f"Refund rows exceeding parent GMV: {excess_ref}",
            metric_value=excess_ref,
        )
    )

    # 9. No double-counting of refunds when joined to delivered orders
    total_ref_ledger = float(refunds_linked["refund_amount_abs"].sum())
    total_ref_by_order = float(refunds_by_order["refund_amount_abs"].sum())
    total_ref_delivered = float(delivered_orders["refund_amount_abs"].sum())
    ref_diff = max(abs(total_ref_ledger - total_ref_by_order), abs(total_ref_ledger - total_ref_delivered))
    checks.append(
        ValidationCheck(
            name="refund_totals_reconcile",
            passed=(ref_diff < 0.01),
            detail=(
                f"ledger={total_ref_ledger:,.2f}, by_order={total_ref_by_order:,.2f}, "
                f"attached={total_ref_delivered:,.2f} (max_diff={ref_diff:.6f})"
            ),
            metric_value=round(ref_diff, 6),
        )
    )

    # 10. Delivered orders have non-null delivered_minutes and discount <= gmv
    null_deliv_min = int(delivered_orders["delivered_minutes"].isna().sum())
    disc_gt_gmv = int((delivered_orders["discount"] > delivered_orders["gmv"]).sum())
    checks.append(
        ValidationCheck(
            name="delivered_minutes_non_null",
            passed=(null_deliv_min == 0),
            detail=f"Null delivered_minutes in clean delivered orders: {null_deliv_min}",
            metric_value=null_deliv_min,
        )
    )
    checks.append(
        ValidationCheck(
            name="discount_not_exceeding_gmv",
            passed=(disc_gt_gmv == 0),
            detail=f"Clean delivered orders with discount > gmv: {disc_gt_gmv}",
            metric_value=disc_gt_gmv,
        )
    )

    # 11. No night orders at non-night-enabled stores
    bad_night_store = int(
        (delivered_orders["is_night"] & ~delivered_orders["night_enabled"].astype(bool)).sum()
    )
    checks.append(
        ValidationCheck(
            name="no_night_orders_at_day_only_stores",
            passed=(bad_night_store == 0),
            detail=f"Night orders (00:00-03:59 IST) at night_enabled=False stores: {bad_night_store}",
            metric_value=bad_night_store,
        )
    )

    # 12. No delivered orders in 04:00-05:59 IST closure window
    closed_window_cnt = int(
        (
            (delivered_orders["order_hour_ist"] >= CLOSED_START_HOUR)
            & (delivered_orders["order_hour_ist"] < CLOSED_END_HOUR)
        ).sum()
    )
    checks.append(
        ValidationCheck(
            name="no_orders_in_closed_window",
            passed=(closed_window_cnt == 0),
            detail=f"Delivered orders in 04:00-05:59 IST closure window: {closed_window_cnt}",
            metric_value=closed_window_cnt,
        )
    )

    # 13. No night orders before launch (2026-09-28 00:00 IST)
    pre_launch_night = int(
        (delivered_orders["is_night"] & (delivered_orders["created_at_ist"] < launch_ts)).sum()
    )
    checks.append(
        ValidationCheck(
            name="no_pre_launch_night_orders",
            passed=(pre_launch_night == 0),
            detail=f"Night orders before {LAUNCH_IST_STR} IST: {pre_launch_night}",
            metric_value=pre_launch_night,
        )
    )

    # 14. Night store fixed cost reconciles between spine and orders
    active_spine_cost = float(
        night_spine.loc[~night_spine["is_zero_order_store_night"], "night_store_cost_total"].sum()
    )
    total_spine_cost = float(night_spine["night_store_cost_total"].sum())
    allocated_order_cost = float(delivered_orders["allocated_night_store_cost"].sum())
    night_cost_diff = abs(active_spine_cost - allocated_order_cost)
    expected_spine_rows = (
        int(stores["night_enabled"].sum()) * int(night_spine["night_date_ist"].nunique())
    )
    checks.append(
        ValidationCheck(
            name="night_store_cost_spine_reconciles",
            passed=(night_cost_diff < 0.01 and len(night_spine) == expected_spine_rows),
            detail=(
                f"spine_rows={len(night_spine)} (expected={expected_spine_rows}), "
                f"total_spine_cost={total_spine_cost:,.2f}, active_spine_cost={active_spine_cost:,.2f}, "
                f"allocated_to_orders={allocated_order_cost:,.2f}, "
                f"zero_order_store_nights={int(night_spine['is_zero_order_store_night'].sum())}"
            ),
            metric_value=round(night_cost_diff, 6),
        )
    )

    # 15. Contribution margin identity reconciles per order
    recomputed_net_rev = (
        cost_sheet.gross_margin_on_goods * (delivered_orders["gmv"] - delivered_orders["discount"])
        + delivered_orders["delivery_fee"]
    )
    recomputed_cm = (
        recomputed_net_rev
        - delivered_orders["rider_cost"]
        - delivered_orders["packaging_cost"]
        - delivered_orders["allocated_night_store_cost"]
    )
    max_cm_diff = float((delivered_orders["contribution_margin"] - recomputed_cm).abs().max())
    checks.append(
        ValidationCheck(
            name="contribution_margin_identity",
            passed=(max_cm_diff < 1e-9),
            detail=f"Max absolute diff vs official formula: {max_cm_diff:.2e}",
            metric_value=max_cm_diff,
        )
    )

    return checks
