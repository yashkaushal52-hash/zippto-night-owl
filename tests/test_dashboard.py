"""Automated tests for Phase 4 Streamlit dashboard data layer, reconciliation & startup."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from dashboard.charts import (
    chart_city_breakeven,
    chart_cm_comparison_bar,
    chart_delivery_time_histogram,
    chart_experiment_cm_bridge,
    chart_experiment_forest,
    chart_refund_attribution_comparison,
    chart_sla_common_threshold,
    chart_store_cm,
    chart_unit_economics_waterfall,
    chart_weekly_cm,
    chart_weekly_novelty,
    chart_weekly_orders_and_share,
)
from dashboard.data_loader import (
    apply_fact_filters,
    apply_hist_filters,
    apply_spine_filters,
    compute_kpis,
    load_dashboard_data,
)


@pytest.fixture(scope="session")
def dash_data():
    return load_dashboard_data()


def test_dashboard_assets_compact_and_complete(dash_data) -> None:
    data_dir = Path(__file__).resolve().parent.parent / "dashboard" / "data"
    total_kb = sum(p.stat().st_size for p in data_dir.iterdir() if p.is_file()) / 1024
    assert total_kb < 2048, f"dashboard/data bundle too large: {total_kb:.1f} KB"
    assert len(dash_data.dim_stores) == 28
    assert len(dash_data.night_spine) == 896


def test_unfiltered_dashboard_reconciles_to_phase3(dash_data) -> None:
    # All 16 weeks
    all_df = apply_fact_filters(dash_data.fact_daily, period="All 16 Weeks")
    k_all = compute_kpis(all_df)
    assert int(k_all["orders"]) == 316981
    assert abs(k_all["allocated_night_store_cost"] - 2060800.0) < 0.01
    assert abs(k_all["official_cm"] - 27362903.99) < 0.05

    # Post-launch default
    post_df = apply_fact_filters(dash_data.fact_daily, period="Since Launch (Weeks 9–16)")
    k_post = compute_kpis(post_df)
    k_night = compute_kpis(post_df.loc[post_df["is_night"]])
    k_day = compute_kpis(post_df.loc[~post_df["is_night"]])

    assert int(k_post["orders"]) == 173726
    assert int(k_night["orders"]) == 29343
    assert int(k_day["orders"]) == 144383
    assert abs(k_post["night_share_pct"] - 16.8904) < 0.001
    assert abs(k_night["aov"] - 475.08) < 0.01
    assert abs(k_day["aov"] - 575.30) < 0.01
    assert abs(k_night["on_time_pct"] - 80.3122) < 0.001
    assert abs(k_day["on_time_pct"] - 66.5840) < 0.001
    assert abs(k_night["le_10_pct"] - 28.3509) < 0.001
    assert abs(k_day["le_15_pct"] - 96.7877) < 0.001
    assert abs(k_night["official_cm_per_order"] - (-21.52)) < 0.01
    assert abs(k_day["official_cm_per_order"] - 97.17) < 0.01
    assert abs(k_night["var_cm_per_order"] - 48.71) < 0.01
    assert abs(k_night["refund_rate_pct"] - 2.7188) < 0.001
    assert abs(k_day["refund_rate_pct"] - 1.8104) < 0.001

    # Post-launch city net GMV (Q2)
    city_gmv = (
        post_df.groupby("city")
        .apply(lambda g: float(g["gross_gmv"].sum() - g["refunded_gmv"].sum()), include_groups=False)
        .to_dict()
    )
    assert abs(city_gmv["Bengaluru"] - 32123771.74) < 0.05
    assert abs(city_gmv["Mumbai"] - 29164027.49) < 0.05
    assert abs(city_gmv["Gurugram"] - 17017372.66) < 0.05
    assert abs(city_gmv["Hyderabad"] - 16815852.52) < 0.05


def test_filter_behavior_and_empty_selections(dash_data) -> None:
    # Empty cities -> 0 orders cleanly
    empty_df = apply_fact_filters(dash_data.fact_daily, cities=[])
    assert empty_df.empty
    assert compute_kpis(empty_df)["orders"] == 0.0

    # Empty stores -> 0 orders cleanly
    empty_st = apply_fact_filters(dash_data.fact_daily, stores=[])
    assert empty_st.empty

    # City filter updates orders accurately
    blr_night = apply_fact_filters(
        dash_data.fact_daily,
        period="Since Launch (Weeks 9–16)",
        cities=["Bengaluru"],
        day_night="Night (00:00–03:59 IST)",
    )
    assert int(blr_night["orders"].sum()) == 10070

    # Experiment filter isolates arms
    ctrl_night = apply_fact_filters(
        dash_data.fact_daily,
        period="Since Launch (Weeks 9–16)",
        day_night="Night (00:00–03:59 IST)",
        experiment_group="control",
    )
    assert int(ctrl_night["orders"].sum()) == 13589

    # Date filter works accurately
    wk9 = apply_fact_filters(
        dash_data.fact_daily,
        period="All 16 Weeks",
        date_range=(date(2026, 9, 28), date(2026, 10, 4)),
        day_night="Night (00:00–03:59 IST)",
    )
    assert int(wk9["orders"].sum()) > 0
    assert wk9["week_num"].unique().tolist() == [9]

    # Hist & spine filter helpers handle empty lists
    assert apply_hist_filters(dash_data.delivery_hist, cities=[]).empty
    assert apply_spine_filters(dash_data.night_spine, cities=[]).empty


def test_plotly_chart_builders_return_traces(dash_data) -> None:
    post_df = apply_fact_filters(dash_data.fact_daily, period="Since Launch (Weeks 9–16)")
    k_night = compute_kpis(post_df.loc[post_df["is_night"]])
    k_day = compute_kpis(post_df.loc[~post_df["is_night"]])
    hist_post = apply_hist_filters(dash_data.delivery_hist, period="Since Launch (Weeks 9–16)")
    ue = dash_data.summaries["unit_economics"]
    exp = dash_data.summaries["experiment"]
    audit = dash_data.summaries["audit"]

    figs = [
        chart_cm_comparison_bar(k_night["var_cm_per_order"], k_night["official_cm_per_order"], k_day["official_cm_per_order"]),
        chart_weekly_orders_and_share(post_df),
        chart_delivery_time_histogram(hist_post),
        chart_sla_common_threshold(k_day, k_night),
        chart_unit_economics_waterfall(k_night, "Night"),
        chart_city_breakeven(
            audit["city_audit"],
            ue["breakeven_orders_per_store_night_control"],
            ue["breakeven_orders_per_store_night_blended"],
            ue["breakeven_orders_per_store_night_free_delivery"],
        ),
        chart_store_cm(post_df),
        chart_weekly_cm(post_df),
        chart_experiment_forest(dash_data.exp_treatment_effects),
        chart_experiment_cm_bridge(exp["cm_bridge_night_per_assigned_user"]),
        chart_weekly_novelty(dash_data.exp_weekly_comparison),
        chart_refund_attribution_comparison(audit["refund_audit"]),
    ]
    for fig in figs:
        assert len(fig.data) >= 1


def test_streamlit_app_headless_startup() -> None:
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parent.parent / "dashboard" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    assert not at.exception, f"Streamlit app raised exception: {at.exception}"
    assert len(at.tabs) == 7


def test_no_hardcoded_windows_paths_in_dashboard() -> None:
    dash_dir = Path(__file__).resolve().parent.parent / "dashboard"
    for py_file in dash_dir.glob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        assert "E:\\Coding" not in text and "e:\\Coding" not in text and "C:\\Users" not in text


def test_cfo_memo_and_deployment_files_exist() -> None:
    root = Path(__file__).resolve().parent.parent
    for rel in (
        "dashboard/app.py",
        "dashboard/requirements.txt",
        ".streamlit/config.toml",
        "reports/cfo_memo.md",
    ):
        assert (root / rel).is_file(), f"Missing file: {rel}"
