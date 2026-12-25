"""Reusable, path-portable data loader and filter helpers for the Streamlit dashboard.

Reads compact pre-aggregated assets from `dashboard/data/` so deployment on
Streamlit Community Cloud requires zero raw CSVs, zero DuckDB binaries, and zero
absolute local paths.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

DATA_DIR: Path = Path(__file__).resolve().parent / "data"


@dataclass(frozen=True)
class DashboardData:
    fact_daily: pd.DataFrame
    delivery_hist: pd.DataFrame
    night_spine: pd.DataFrame
    dim_stores: pd.DataFrame
    summaries: dict[str, Any]
    exp_group_summary: pd.DataFrame
    exp_treatment_effects: pd.DataFrame
    exp_weekly_comparison: pd.DataFrame
    exp_city_level: pd.DataFrame
    exp_srm_by_city: pd.DataFrame
    exp_pre_launch_balance: pd.DataFrame
    exp_order_level_aov: pd.DataFrame
    q08_repeat: pd.DataFrame


def load_dashboard_data(data_dir: Path | None = None) -> DashboardData:
    """Load all dashboard datasets from relative `dashboard/data/` directory."""
    d = data_dir or DATA_DIR
    fact_daily = pd.read_parquet(d / "fact_daily_slice.parquet")
    fact_daily["order_date"] = pd.to_datetime(fact_daily["order_date"]).dt.date

    delivery_hist = pd.read_parquet(d / "delivery_time_hist.parquet")
    delivery_hist["order_date"] = pd.to_datetime(delivery_hist["order_date"]).dt.date
    night_spine = pd.read_parquet(d / "night_store_spine.parquet")
    night_spine["night_date"] = pd.to_datetime(night_spine["night_date"]).dt.date

    dim_stores = pd.read_parquet(d / "dim_stores.parquet")
    summaries = json.loads((d / "dashboard_summaries.json").read_text(encoding="utf-8"))

    return DashboardData(
        fact_daily=fact_daily,
        delivery_hist=delivery_hist,
        night_spine=night_spine,
        dim_stores=dim_stores,
        summaries=summaries,
        exp_group_summary=pd.read_csv(d / "exp_group_summary.csv"),
        exp_treatment_effects=pd.read_csv(d / "exp_treatment_effects.csv"),
        exp_weekly_comparison=pd.read_csv(d / "exp_weekly_comparison.csv"),
        exp_city_level=pd.read_csv(d / "exp_city_level.csv"),
        exp_srm_by_city=pd.read_csv(d / "exp_srm_by_city.csv"),
        exp_pre_launch_balance=pd.read_csv(d / "exp_pre_launch_balance.csv"),
        exp_order_level_aov=pd.read_csv(d / "exp_order_level_aov_and_costs.csv"),
        q08_repeat=pd.read_csv(d / "q08_night_repeat_rate.csv"),
    )


def apply_fact_filters(
    df: pd.DataFrame,
    *,
    period: str = "Since Launch (Weeks 9–16)",
    cities: list[str] | None = None,
    stores: list[str] | None = None,
    date_range: tuple[date, date] | None = None,
    day_night: str = "All",
    experiment_group: str = "All",
) -> pd.DataFrame:
    """Apply interactive sidebar filters consistently to `fact_daily`."""
    out = df
    if period == "Since Launch (Weeks 9–16)":
        out = out.loc[out["is_post_launch"]]
    elif period == "Pre-Launch (Weeks 1–8)":
        out = out.loc[~out["is_post_launch"]]

    if cities is not None:
        if len(cities) == 0:
            return out.iloc[0:0].copy()
        out = out.loc[out["city"].isin(cities)]

    if stores is not None:
        if len(stores) == 0:
            return out.iloc[0:0].copy()
        out = out.loc[out["store_id"].isin(stores)]

    if date_range is not None and len(date_range) == 2:
        start_d, end_d = date_range
        out = out.loc[(out["order_date"] >= start_d) & (out["order_date"] <= end_d)]

    if day_night == "Night (00:00–03:59 IST)":
        out = out.loc[out["day_night"] == "night"]
    elif day_night == "Day (06:00–23:59 IST)":
        out = out.loc[out["day_night"] == "day"]

    if experiment_group in ("control", "free_delivery"):
        out = out.loc[out["experiment_group"] == experiment_group]

    return out.copy()


def apply_hist_filters(
    df: pd.DataFrame,
    *,
    period: str = "Since Launch (Weeks 9–16)",
    cities: list[str] | None = None,
    stores: list[str] | None = None,
    date_range: tuple[date, date] | None = None,
    day_night: str = "All",
    experiment_group: str = "All",
) -> pd.DataFrame:
    """Apply the same filters as `apply_fact_filters` to the delivery-time distribution."""
    out = df
    if period == "Since Launch (Weeks 9–16)":
        out = out.loc[out["is_post_launch"]]
    elif period == "Pre-Launch (Weeks 1–8)":
        out = out.loc[~out["is_post_launch"]]

    if cities is not None:
        if len(cities) == 0:
            return out.iloc[0:0].copy()
        out = out.loc[out["city"].isin(cities)]

    if stores is not None:
        if len(stores) == 0:
            return out.iloc[0:0].copy()
        out = out.loc[out["store_id"].isin(stores)]

    if date_range is not None and len(date_range) == 2:
        start_d, end_d = date_range
        out = out.loc[(out["order_date"] >= start_d) & (out["order_date"] <= end_d)]

    if day_night == "Night (00:00–03:59 IST)":
        out = out.loc[out["day_night"] == "night"]
    elif day_night == "Day (06:00–23:59 IST)":
        out = out.loc[out["day_night"] == "day"]

    if experiment_group in ("control", "free_delivery"):
        out = out.loc[out["experiment_group"] == experiment_group]

    return out.copy()


def apply_spine_filters(
    spine: pd.DataFrame,
    *,
    cities: list[str] | None = None,
    stores: list[str] | None = None,
    date_range: tuple[date, date] | None = None,
) -> pd.DataFrame:
    """Apply city/store/date filters to the complete night store spine."""
    out = spine
    if cities is not None:
        if len(cities) == 0:
            return out.iloc[0:0].copy()
        out = out.loc[out["city"].isin(cities)]

    if stores is not None:
        if len(stores) == 0:
            return out.iloc[0:0].copy()
        out = out.loc[out["store_id"].isin(stores)]

    if date_range is not None and len(date_range) == 2:
        start_d, end_d = date_range
        out = out.loc[(out["night_date"] >= start_d) & (out["night_date"] <= end_d)]

    return out.copy()


def compute_kpis(df: pd.DataFrame) -> dict[str, float]:
    """Compute exact additive KPIs from a filtered `fact_daily` slice."""
    if df.empty or int(df["orders"].sum()) == 0:
        return {
            "orders": 0.0,
            "night_orders": 0.0,
            "day_orders": 0.0,
            "night_share_pct": 0.0,
            "gross_gmv": 0.0,
            "net_gmv": 0.0,
            "refunded_gmv": 0.0,
            "refund_rate_pct": 0.0,
            "aov": 0.0,
            "net_revenue": 0.0,
            "rider_cost": 0.0,
            "packaging_cost": 0.0,
            "allocated_night_store_cost": 0.0,
            "variable_cm": 0.0,
            "official_cm": 0.0,
            "refund_adj_cm": 0.0,
            "full_refund_stress_cm": 0.0,
            "var_cm_per_order": 0.0,
            "official_cm_per_order": 0.0,
            "refund_adj_cm_per_order": 0.0,
            "on_time_pct": 0.0,
            "le_10_pct": 0.0,
            "le_15_pct": 0.0,
            "avg_delivered_min": 0.0,
            "avg_promised_min": 0.0,
        }

    orders = float(df["orders"].sum())
    night_orders = float(df.loc[df["is_night"], "orders"].sum())
    day_orders = float(df.loc[~df["is_night"], "orders"].sum())
    gross_gmv = float(df["gross_gmv"].sum())
    refunded_gmv = float(df["refunded_gmv"].sum())
    net_revenue = float(df["net_revenue"].sum())
    rider_cost = float(df["rider_cost"].sum())
    packaging_cost = float(df["packaging_cost"].sum())
    alloc_night = float(df["allocated_night_store_cost"].sum())
    var_cm = float(df["variable_cm"].sum())
    official_cm = float(df["official_cm"].sum())
    refund_adj_cm = float(df["refund_adj_cm"].sum())
    full_refund_stress_cm = float(df["full_refund_stress_cm"].sum())

    return {
        "orders": orders,
        "night_orders": night_orders,
        "day_orders": day_orders,
        "night_share_pct": (100.0 * night_orders / orders),
        "gross_gmv": gross_gmv,
        "net_gmv": gross_gmv - refunded_gmv,
        "refunded_gmv": refunded_gmv,
        "refund_rate_pct": (100.0 * refunded_gmv / gross_gmv) if gross_gmv > 0 else 0.0,
        "aov": gross_gmv / orders,
        "net_revenue": net_revenue,
        "rider_cost": rider_cost,
        "packaging_cost": packaging_cost,
        "allocated_night_store_cost": alloc_night,
        "variable_cm": var_cm,
        "official_cm": official_cm,
        "refund_adj_cm": refund_adj_cm,
        "full_refund_stress_cm": full_refund_stress_cm,
        "var_cm_per_order": var_cm / orders,
        "official_cm_per_order": official_cm / orders,
        "refund_adj_cm_per_order": refund_adj_cm / orders,
        "on_time_pct": 100.0 * float(df["on_time_orders"].sum()) / orders,
        "le_10_pct": 100.0 * float(df["le_10_min_orders"].sum()) / orders,
        "le_15_pct": 100.0 * float(df["le_15_min_orders"].sum()) / orders,
        "avg_delivered_min": float(df["sum_delivered_minutes"].sum()) / orders,
        "avg_promised_min": float(df["sum_promised_minutes"].sum()) / orders,
    }


def compute_store_scorecard(all_groups_fact: pd.DataFrame, spine: pd.DataFrame) -> pd.DataFrame:
    """Night profitability per store from ALL night orders, whatever the experiment group.

    Both experiment groups share the same stores and the same fixed night cost, so a
    store can only be judged on its whole night business. Callers must pass fact rows
    that are NOT filtered by experiment group.
    """
    fixed = spine.groupby(["store_id", "city"], as_index=False).agg(
        store_nights=("night_date", "count"),
        fixed_cost=("night_store_cost_total", "sum"),
    )
    orders = (
        all_groups_fact.loc[all_groups_fact["is_night"]]
        .groupby(["store_id", "city"], as_index=False)
        .agg(night_orders=("orders", "sum"), variable_cm=("variable_cm", "sum"))
    )
    sc = fixed.merge(orders, on=["store_id", "city"], how="left")
    sc[["night_orders", "variable_cm"]] = sc[["night_orders", "variable_cm"]].fillna(0)
    sc["orders_per_store_night"] = sc["night_orders"] / sc["store_nights"]
    sc["official_cm"] = sc["variable_cm"] - sc["fixed_cost"]
    # Undefined (blank) rather than zero when a store has no night orders
    sc["official_cm_per_order"] = sc["official_cm"] / sc["night_orders"].where(sc["night_orders"] > 0)
    sc["status"] = sc["official_cm"].apply(lambda v: "Profitable" if v > 0 else "Below Break-Even")
    return sc


def compute_subsidy_impact(experiment: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Scale the per-user night variable CM effect to two explicit populations.

    - `treated`: users who were given free delivery (estimated impact of the experiment)
    - `full_rollout`: all assigned users (a projection, not an observed loss)
    """
    effect = next(e for e in experiment["effects"] if e["metric"] == "night_cm_variable")
    populations = {
        "treated": experiment["integrity"]["free_delivery"],
        "full_rollout": experiment["integrity"]["total_assigned"],
    }
    return {
        name: {
            "users": users,
            "impact": effect["abs_diff"] * users,
            "ci95_low": effect["ci95_low"] * users,
            "ci95_high": effect["ci95_high"] * users,
        }
        for name, users in populations.items()
    }
