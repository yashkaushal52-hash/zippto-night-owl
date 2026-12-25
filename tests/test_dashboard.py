"""Automated tests for Phase 4 Streamlit dashboard data layer, reconciliation & startup."""

from __future__ import annotations

import html
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd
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
    compute_store_scorecard,
    compute_subsidy_impact,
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


# --- Stage 2 regressions: store scorecard and subsidy impact wording ---

ROOT = Path(__file__).resolve().parent.parent


def _run_app(**session_values):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "dashboard" / "app.py"), default_timeout=30).run()
    for key, value in session_values.items():
        at.session_state[key] = value
    at.run()
    assert not at.exception, f"Streamlit app raised exception: {at.exception}"
    return at


def _scorecard(at) -> pd.DataFrame:
    tables = [d.value for d in at.dataframe if "status" in d.value.columns]
    assert len(tables) == 1
    return tables[0].sort_values("store_id").reset_index(drop=True)


def _store_chart(at) -> dict:
    specs = [json.loads(chart.proto.spec) for chart in at.get("plotly_chart")]
    matches = [s for s in specs if "by Store" in s["layout"]["title"]["text"]]
    assert len(matches) == 1
    return matches[0]["data"]


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>|\*+", "", text)))


def _subsidy_figures(data) -> list[str]:
    impact = compute_subsidy_impact(data.summaries["experiment"])
    out = []
    for name in ("treated", "full_rollout"):
        i = impact[name]
        out.append(f"₹{abs(i['impact']) / 1e5:.2f} lakh")
        out.append(f"₹{abs(i['ci95_high']) / 1e5:.2f}–{abs(i['ci95_low']) / 1e5:.2f} lakh")
    return out


def test_store_scorecard_reconciles_to_official_cm(dash_data) -> None:
    fact = apply_fact_filters(dash_data.fact_daily)
    sc = compute_store_scorecard(fact, dash_data.night_spine).set_index("store_id")
    official = fact.loc[fact["is_night"]].groupby("store_id")["official_cm"].sum()

    assert len(sc) == 16
    assert (sc["official_cm"] - official).abs().max() < 0.01
    assert sc.index[sc["status"] == "Profitable"].tolist() == ["SBEN01"]
    assert abs(sc["official_cm"].sum() - (-631513.43)) < 0.05


def test_store_scorecard_charges_fixed_cost_when_store_has_no_orders(dash_data) -> None:
    fact = apply_fact_filters(dash_data.fact_daily)
    sc = compute_store_scorecard(fact.loc[fact["store_id"] != "SBEN01"], dash_data.night_spine)
    row = sc.set_index("store_id").loc["SBEN01"]
    assert row["official_cm"] == -56 * 2300.0
    assert row["status"] == "Below Break-Even"
    assert pd.isna(row["official_cm_per_order"])


@pytest.mark.parametrize("group", ["control", "free_delivery"])
@pytest.mark.parametrize(
    "filters",
    [
        {},
        {
            "flt_cities": ["Bengaluru", "Mumbai"],
            "flt_dates": (date(2026, 9, 28), date(2026, 10, 4)),
            "flt_dn": "Night (00:00–03:59 IST)",
        },
    ],
    ids=["default", "city_date_night"],
)
def test_experiment_filter_does_not_change_store_profitability(group, filters) -> None:
    everyone = _run_app(**filters)
    one_group = _run_app(**filters, flt_exp=group)

    pd.testing.assert_frame_equal(_scorecard(one_group), _scorecard(everyone))
    assert _store_chart(one_group) == _store_chart(everyone)
    assert any("not an individual experiment group" in i.value for i in one_group.info)


def test_subsidy_impact_uses_explicit_populations(dash_data) -> None:
    impact = compute_subsidy_impact(dash_data.summaries["experiment"])
    treated, rollout = impact["treated"], impact["full_rollout"]

    assert treated["users"] == 21098
    assert rollout["users"] == 42000
    assert abs(treated["impact"] - (-263248)) < 1
    assert abs(rollout["impact"] - (-524050)) < 1
    for i in (treated, rollout):
        assert i["ci95_low"] < i["impact"] < i["ci95_high"] < 0


def test_dashboard_verdict_separates_estimate_from_projection(dash_data) -> None:
    verdicts = [_plain(m.value) for m in _run_app().markdown if "Executive Verdict" in m.value]
    assert len(verdicts) == 1
    treated, treated_ci, rollout, rollout_ci = _subsidy_figures(dash_data)
    estimate, projection = verdicts[0].split("Projection only:")

    assert treated in estimate and treated_ci in estimate and "21,098" in estimate
    assert rollout not in estimate
    assert rollout in projection and rollout_ci in projection and "42,000" in projection
    assert "not an actual loss or a realized saving" in projection
    assert "positive on average" in estimate


def test_cfo_memo_separates_estimate_from_projection(dash_data) -> None:
    memo = _plain((ROOT / "reports" / "cfo_memo.md").read_text(encoding="utf-8"))
    treated, treated_ci, rollout, rollout_ci = _subsidy_figures(dash_data)

    assert treated in memo and treated_ci in memo and "21,098" in memo
    assert memo.count(rollout) == 1
    before, after = memo.split(rollout)
    assert "Projection:" in before[-120:] and "42,000" in before[-120:]
    assert rollout_ci in after[:120]
    assert "not an actual loss or a realized saving" in after[:220]
    assert "avoids an estimated" not in memo
