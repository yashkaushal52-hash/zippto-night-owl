"""Refund transaction separation, `-R` linkage, and parent attribution."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class RefundAudit:
    """Audit metrics for refund reconciliation."""

    refund_row_count: int = 0
    unique_parent_orders_refunded: int = 0
    orphan_refund_count: int = 0
    refund_exceeds_parent_gmv_count: int = 0
    full_refund_count: int = 0
    partial_refund_count: int = 0
    total_refund_gmv_abs: float = 0.0
    cross_day_night_boundary_count: int = 0
    cross_launch_boundary_count: int = 0
    post_window_refund_timestamp_count: int = 0
    min_refund_lag_hours: float = 0.0
    max_refund_lag_hours: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


def reconcile_refunds(
    refund_rows: pd.DataFrame,
    delivered_orders: pd.DataFrame,
    window_end_date_ist: str = "2026-11-22",
) -> tuple[pd.DataFrame, pd.DataFrame, RefundAudit]:
    """Link refund rows to parent delivered orders by stripping the `-R` suffix.

    Key analytical decision:
    Refund timestamps are logged hours after delivery (verified +6.0h lag in profiling),
    which causes thousands of refunds to cross the day/night boundary, the launch
    boundary, and the end of the 16-week order window. Therefore, every refund is
    attributed to its **parent order's** `created_at_ist`, `day_night`, and
    `is_post_launch` flags.

    Returns:
    - `refunds_linked`: row-level refund ledger enriched with parent attributes
    - `refunds_by_order`: aggregated 1-row-per-parent-order table (prevents double-counting)
    - `audit`: reconciliation audit summary
    """
    ref = refund_rows.copy()
    if not ref["order_id"].str.endswith("-R").all():
        bad = ref.loc[~ref["order_id"].str.endswith("-R"), "order_id"].head(5).tolist()
        raise ValueError(f"Refund order_id values missing '-R' suffix: {bad}")

    if (ref["gmv"] >= 0).any():
        bad_cnt = int((ref["gmv"] >= 0).sum())
        raise ValueError(f"Expected strictly negative GMV on refund rows; found {bad_cnt} non-negative.")

    ref["parent_order_id"] = ref["order_id"].str.slice(stop=-2)
    ref["refund_amount_abs"] = ref["gmv"].abs()

    parent_cols = [
        "order_id",
        "customer_id",
        "store_id",
        "city",
        "created_at_ist",
        "order_date_ist",
        "order_hour_ist",
        "is_night",
        "day_night",
        "is_post_launch",
        "gmv",
        "discount",
        "delivery_fee",
    ]
    parent_lookup = delivered_orders[parent_cols].rename(
        columns={
            "order_id": "parent_order_id",
            "customer_id": "parent_customer_id",
            "store_id": "parent_store_id",
            "city": "parent_city",
            "created_at_ist": "parent_created_at_ist",
            "order_date_ist": "parent_order_date_ist",
            "order_hour_ist": "parent_order_hour_ist",
            "is_night": "parent_is_night",
            "day_night": "parent_day_night",
            "is_post_launch": "parent_is_post_launch",
            "gmv": "parent_gmv",
            "discount": "parent_discount",
            "delivery_fee": "parent_delivery_fee",
        }
    )

    linked = ref.merge(parent_lookup, on="parent_order_id", how="left", validate="many_to_one")

    orphan_mask = linked["parent_gmv"].isna()
    orphan_count = int(orphan_mask.sum())

    # Rename refund-event timing fields explicitly so they are never confused with parent timing
    linked = linked.rename(
        columns={
            "created_at_ist": "refund_created_at_ist",
            "order_date_ist": "refund_date_ist",
            "order_hour_ist": "refund_hour_ist",
            "is_night": "refund_event_is_night",
            "day_night": "refund_event_day_night",
            "is_post_launch": "refund_event_is_post_launch",
            "gmv": "refund_gmv_signed",
        }
    )

    linked["refund_lag_hours"] = (
        linked["refund_created_at_ist"] - linked["parent_created_at_ist"]
    ).dt.total_seconds() / 3600.0
    linked["is_full_refund"] = (linked["refund_amount_abs"] - linked["parent_gmv"]).abs() < 0.011
    linked["exceeds_parent_gmv"] = (linked["refund_amount_abs"] - linked["parent_gmv"]) > 0.011

    # Aggregate to 1 row per parent order so joins to delivered_orders never fan out
    refunds_by_order = (
        linked.groupby("parent_order_id", as_index=False)
        .agg(
            refund_txn_count=("order_id", "count"),
            refund_gmv_signed=("refund_gmv_signed", "sum"),
            refund_amount_abs=("refund_amount_abs", "sum"),
            first_refund_at_ist=("refund_created_at_ist", "min"),
            last_refund_at_ist=("refund_created_at_ist", "max"),
        )
        .rename(columns={"parent_order_id": "order_id"})
    )

    window_end_ts = pd.Timestamp(window_end_date_ist)
    audit = RefundAudit(
        refund_row_count=int(len(linked)),
        unique_parent_orders_refunded=int(len(refunds_by_order)),
        orphan_refund_count=orphan_count,
        refund_exceeds_parent_gmv_count=int(linked["exceeds_parent_gmv"].sum()),
        full_refund_count=int(linked["is_full_refund"].sum()),
        partial_refund_count=int((~linked["is_full_refund"]).sum()),
        total_refund_gmv_abs=round(float(linked["refund_amount_abs"].sum()), 2),
        cross_day_night_boundary_count=int(
            (linked["refund_event_is_night"] != linked["parent_is_night"]).sum()
        ),
        cross_launch_boundary_count=int(
            (linked["refund_event_is_post_launch"] != linked["parent_is_post_launch"]).sum()
        ),
        post_window_refund_timestamp_count=int(
            (linked["refund_date_ist"] > window_end_ts).sum()
        ),
        min_refund_lag_hours=round(float(linked["refund_lag_hours"].min()), 3),
        max_refund_lag_hours=round(float(linked["refund_lag_hours"].max()), 3),
    )
    return linked, refunds_by_order, audit


def attach_refunds_to_delivered(
    delivered_orders: pd.DataFrame,
    refunds_by_order: pd.DataFrame,
) -> pd.DataFrame:
    """Attach aggregated refund metrics 1:1 to `delivered_orders` without duplication."""
    enriched = delivered_orders.merge(
        refunds_by_order, on="order_id", how="left", validate="one_to_one"
    )
    enriched["refund_txn_count"] = enriched["refund_txn_count"].fillna(0).astype("int32")
    enriched["refund_gmv_signed"] = enriched["refund_gmv_signed"].fillna(0.0)
    enriched["refund_amount_abs"] = enriched["refund_amount_abs"].fillna(0.0)
    enriched["has_refund"] = enriched["refund_txn_count"] > 0
    enriched["net_gmv"] = enriched["gmv"] - enriched["refund_amount_abs"]
    return enriched
