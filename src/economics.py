"""Unit economics, complete store-night spine allocation, and contribution margin.

All cost parameters are read dynamically from `cost_sheet.json` and
`cost_rider_by_hour.csv` — nothing is hardcoded.
"""

from __future__ import annotations

import pandas as pd

from src.ingestion import CostSheet


def build_night_store_spine(
    stores: pd.DataFrame,
    delivered_with_refunds: pd.DataFrame,
    cost_sheet: CostSheet,
    launch_date_ist: str = "2026-09-28",
) -> pd.DataFrame:
    """Build complete `store_id x night_date` spine for all night-enabled stores.

    Includes zero-order store-nights so fixed night store cost is never dropped
    when a store has zero orders on a given post-launch night.
    """
    night_stores = stores.loc[stores["night_enabled"].astype(bool), ["store_id", "city"]].copy()

    post_launch_dates = delivered_with_refunds.loc[
        delivered_with_refunds["is_post_launch"], "order_date_ist"
    ]
    if post_launch_dates.empty:
        raise ValueError("No post-launch delivered orders found to construct night spine.")

    min_date = max(pd.Timestamp(launch_date_ist), post_launch_dates.min())
    max_date = post_launch_dates.max()
    all_night_dates = pd.DataFrame({"night_date_ist": pd.date_range(min_date, max_date, freq="D")})

    spine = night_stores.merge(all_night_dates, how="cross")

    # Aggregate post-launch night delivered orders by (store_id, order_date_ist)
    night_orders = delivered_with_refunds.loc[
        delivered_with_refunds["is_post_launch"] & delivered_with_refunds["is_night"]
    ]
    counts = (
        night_orders.groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(night_order_count=("order_id", "count"))
        .rename(columns={"order_date_ist": "night_date_ist"})
    )

    spine = spine.merge(counts, on=["store_id", "night_date_ist"], how="left", validate="one_to_one")
    spine["night_order_count"] = spine["night_order_count"].fillna(0).astype("int64")
    spine["is_zero_order_store_night"] = spine["night_order_count"] == 0
    spine["night_store_cost_total"] = float(cost_sheet.night_store_cost_per_store_per_night_inr)
    spine["allocated_night_store_cost_per_order"] = 0.0
    nonzero_mask = spine["night_order_count"] > 0
    spine.loc[nonzero_mask, "allocated_night_store_cost_per_order"] = (
        spine.loc[nonzero_mask, "night_store_cost_total"]
        / spine.loc[nonzero_mask, "night_order_count"]
    )
    return spine.sort_values(["night_date_ist", "store_id"]).reset_index(drop=True)


def enrich_orders_with_economics(
    delivered_with_refunds: pd.DataFrame,
    stores: pd.DataFrame,
    experiment_assignment: pd.DataFrame,
    cost_rider_by_hour: pd.DataFrame,
    cost_sheet: CostSheet,
    launch_date_ist: str = "2026-09-28",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Join dimensions, hourly rider cost, packaging, and night store cost allocation.

    Official contribution margin formula (`cost_sheet.json`):
        net_revenue = gross_margin_on_goods * (gmv - discount) + delivery_fee
        contribution_margin = net_revenue - rider_cost - packaging_cost - allocated_night_store_cost

    Refund-adjusted sensitivity (non-double-counted, parent-order attributed):
        gmv_after_refund = gmv - refund_amount_abs
        net_revenue_refund_adj = gross_margin_on_goods * (gmv_after_refund - discount) + delivery_fee
        contribution_margin_refund_adj = (
            net_revenue_refund_adj - rider_cost - packaging_cost - allocated_night_store_cost
        )
    """
    orders = delivered_with_refunds.copy()

    # Join store metadata (night_enabled)
    store_dim = stores[["store_id", "city", "night_enabled"]].rename(
        columns={"city": "store_city"}
    )
    orders = orders.merge(store_dim, on="store_id", how="left", validate="many_to_one")

    # Join experiment group
    exp_dim = experiment_assignment[["customer_id", "experiment_group", "assigned_at"]]
    orders = orders.merge(exp_dim, on="customer_id", how="left", validate="many_to_one")

    # Join hourly rider cost from cost_rider_by_hour.csv
    rider_costs = cost_rider_by_hour[["hour", "rider_cost_per_order"]].rename(
        columns={"hour": "order_hour_ist", "rider_cost_per_order": "rider_cost"}
    )
    orders = orders.merge(rider_costs, on="order_hour_ist", how="left", validate="many_to_one")
    if orders["rider_cost"].isna().any():
        missing_hrs = sorted(orders.loc[orders["rider_cost"].isna(), "order_hour_ist"].unique().tolist())
        raise ValueError(f"Missing rider cost for IST hours: {missing_hrs}")

    # Build complete store-night spine and attach per-order share to post-launch night orders
    night_spine = build_night_store_spine(
        stores=stores,
        delivered_with_refunds=orders,
        cost_sheet=cost_sheet,
        launch_date_ist=launch_date_ist,
    )
    spine_alloc = night_spine[
        ["store_id", "night_date_ist", "allocated_night_store_cost_per_order"]
    ].rename(
        columns={
            "night_date_ist": "order_date_ist",
            "allocated_night_store_cost_per_order": "_spine_night_cost",
        }
    )
    orders = orders.merge(
        spine_alloc, on=["store_id", "order_date_ist"], how="left", validate="many_to_one"
    )
    # Apply allocated night store cost ONLY to post-launch night orders
    is_post_night = orders["is_post_launch"] & orders["is_night"]
    orders["allocated_night_store_cost"] = 0.0
    orders.loc[is_post_night, "allocated_night_store_cost"] = (
        orders.loc[is_post_night, "_spine_night_cost"].fillna(0.0)
    )
    orders = orders.drop(columns=["_spine_night_cost"])

    # Compute revenue and contribution margin using cost_sheet.json rates
    gm_rate = float(cost_sheet.gross_margin_on_goods)
    orders["packaging_cost"] = float(cost_sheet.packaging_cost_per_order)
    orders["net_revenue"] = gm_rate * (orders["gmv"] - orders["discount"]) + orders["delivery_fee"]
    orders["contribution_margin"] = (
        orders["net_revenue"]
        - orders["rider_cost"]
        - orders["packaging_cost"]
        - orders["allocated_night_store_cost"]
    )

    # Refund-adjusted sensitivity (parent-attributed, no double-counting)
    orders["net_revenue_refund_adj"] = (
        gm_rate * (orders["net_gmv"] - orders["discount"]) + orders["delivery_fee"]
    )
    orders["contribution_margin_refund_adj"] = (
        orders["net_revenue_refund_adj"]
        - orders["rider_cost"]
        - orders["packaging_cost"]
        - orders["allocated_night_store_cost"]
    )

    return orders, night_spine
