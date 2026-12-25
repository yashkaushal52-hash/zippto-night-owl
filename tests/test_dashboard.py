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
    compute_repeat_rate,
    compute_store_scorecard,
    compute_subsidy_impact,
    load_dashboard_data,
)
from dashboard.formatting import inr, inr_short, num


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
    assert len(at.tabs) == 8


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


# --- Dashboard presentation ---


def test_rupee_formatting() -> None:
    assert inr(-21.516) == "−₹21.52"
    assert inr(97.17, signed=True) == "+₹97.17"
    assert inr(-0.001) == "₹0.00"
    assert inr(2060800, 0) == "₹20,60,800"
    assert inr(-631513.43, 0) == "−₹6,31,513"
    assert inr(float("nan")) == "–"
    assert inr_short(-631513.43) == "−₹6.32 lakh"
    assert inr_short(14030313.76) == "₹1.40 crore"
    assert num(144383, 0) == "144,383"


@pytest.mark.parametrize(
    "filters",
    [
        {},
        {"flt_dn": "Night (00:00–03:59 IST)"},
        {"flt_dn": "Day (06:00–23:59 IST)"},
        {"flt_period": "Pre-Launch (Weeks 1–8)"},
        {"flt_exp": "control"},
        {"flt_cities": []},
        {"flt_stores": ["SBEN01"], "flt_dates": (date(2026, 10, 1), date(2026, 10, 1))},
    ],
    ids=["default", "night", "day", "pre_launch", "control", "no_city", "one_store_one_day"],
)
def test_every_view_renders_with_clean_rupee_signs(filters) -> None:
    at = _run_app(**filters)
    assert len(at.tabs) == 8
    text = " ".join(m.value for m in at.markdown) + " ".join(str(c.proto.spec) for c in at.get("plotly_chart"))
    text += " ".join(t.value.to_string() for t in at.table)
    assert "₹-" not in text and "₹+" not in text and "₹−" not in text
    assert "₹nan" not in text and "₹–" not in text


def test_overview_leads_with_key_figures(dash_data) -> None:
    cards = _plain(next(m.value for m in _run_app().markdown if "Night share of orders" in m.value))
    for figure in ("29,343", "16.89%", "−₹6.32 lakh", "−₹21.52", "+₹97.17", "−₹12.48 per user"):
        assert figure in cards


# --- Stage 3 regressions: date filter, derived text, rounding, shared-cost margins ---

NIGHT = "Night (00:00–03:59 IST)"


def _chart(at, title: str) -> dict:
    specs = [json.loads(chart.proto.spec) for chart in at.get("plotly_chart")]
    return next(s for s in specs if title in s["layout"]["title"]["text"])["data"]


def test_histogram_asset_matches_fact_table(dash_data) -> None:
    keys = ["order_date", "store_id", "day_night", "experiment_group"]
    hist = dash_data.delivery_hist.groupby(keys)["orders"].sum()
    fact = dash_data.fact_daily.groupby(keys)["orders"].sum()
    pd.testing.assert_series_equal(hist.sort_index(), fact.sort_index())


@pytest.mark.parametrize(
    "filters",
    [
        {},
        {"date_range": (date(2026, 9, 28), date(2026, 10, 4))},
        {"date_range": (date(2026, 11, 16), date(2026, 11, 22)), "cities": ["Mumbai"], "day_night": NIGHT},
        {"date_range": (date(2026, 10, 1), date(2026, 10, 1)), "stores": ["SBEN01"], "experiment_group": "control"},
        {"period": "Pre-Launch (Weeks 1–8)", "date_range": (date(2026, 8, 3), date(2026, 8, 9))},
        {"period": "Pre-Launch (Weeks 1–8)", "date_range": (date(2026, 10, 1), date(2026, 10, 7))},
    ],
)
def test_histogram_and_fact_filters_select_the_same_orders(dash_data, filters) -> None:
    hist = apply_hist_filters(dash_data.delivery_hist, **filters)
    fact = apply_fact_filters(dash_data.fact_daily, **filters)
    assert hist["orders"].sum() == fact["orders"].sum()
    minutes = (hist["delivered_minutes"] * hist["orders"]).sum()
    assert minutes == pytest.approx(fact["sum_delivered_minutes"].sum())


def test_dashboard_histogram_follows_date_range() -> None:
    title = "How long deliveries take"
    everything = _chart(_run_app(), title)
    first_week = _chart(_run_app(flt_dates=(date(2026, 9, 28), date(2026, 10, 4))), title)
    last_week = _chart(_run_app(flt_dates=(date(2026, 11, 16), date(2026, 11, 22))), title)
    assert first_week != everything and last_week != everything and first_week != last_week


@pytest.mark.parametrize("group", ["control", "free_delivery"])
def test_margins_after_store_cost_ignore_experiment_filter(group) -> None:
    everyone, one_group = _run_app(flt_dn=NIGHT), _run_app(flt_dn=NIGHT, flt_exp=group)

    def city_table(at) -> pd.DataFrame:
        return next(d.value for d in at.dataframe if "var_cm_per_order" in d.value.columns).reset_index(drop=True)

    pd.testing.assert_frame_equal(city_table(one_group), city_table(everyone))
    assert (city_table(one_group)["official_cm"] < 0).all()
    for title in ("Contribution margin per order", "Official CM per order by week"):
        assert _chart(one_group, title) == _chart(everyone, title)

    for label in ("Total night contribution margin", "Night CM after refunds"):
        cards = _plain(next(m.value for m in one_group.markdown if label in m.value))
        assert "−₹21.52" in cards and "both groups" in cards
    # A single group's waterfall stops before the shared store cost
    steps = _chart(one_group, "Night: from revenue to margin")[0]["x"]
    assert steps[-1] == "Variable<br>CM"
    assert _chart(everyone, "Night: from revenue to margin")[0]["x"][-1] == "Official<br>CM"


def test_explanatory_text_is_derived_from_data(dash_data) -> None:
    source = (ROOT / "dashboard" / "app.py").read_text(encoding="utf-8")
    for typed in ("316,981", "42,000", "3.39", "12.51", "42.64", "36.70", "21.47", "4,303", "3.71%", "0.15%", "3,702", "20,60,800", "₹2,300"):
        assert typed not in source, f"{typed} is typed into app.py"

    at = _run_app()
    text = _plain(" ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption))
    for expected in (
        "316,981 cleaned delivered orders over 16 weeks, 3 Aug 2026 to 22 Nov 2026",
        "3.39 minutes longer on average (12.51 vs 9.12 minutes)",
        "Bengaluru is the only city estimated to clear break-even",
        "Bengaluru 42.64 orders (est. +₹7.90 per order); Mumbai 36.70 orders (est. −₹0.74 per order)",
        "4,303 refunds between day and night, 33 across the launch date and 36 past the end",
        "by 36% (3.71% instead of 2.72%)",
        "all 42,000 randomly assigned users",
        "5,000 bootstrap samples",
        "a 0.15% difference",
        "16 night stores × 56 nights = 896 store-nights × ₹2,300 = ₹20,60,800",
    ):
        assert expected in text, f"Missing: {expected}"


def test_night_order_lift_is_rounded_consistently(dash_data) -> None:
    lift = next(e for e in dash_data.summaries["experiment"]["effects"] if e["metric"] == "night_orders")["pct_lift"]
    assert f"{lift:.2f}" == "14.85"
    for name in ("cfo_memo.md", "business_questions.md", "experiment_analysis.md", "phase3_final_audit.md"):
        text = (ROOT / "reports" / name).read_text(encoding="utf-8")
        assert "+14.85%" in text, name
        assert "14.86" not in text and "14.8550" not in text, name
    q12 = next(a for a in dash_data.summaries["business_questions"]["summary_answers"] if a["id"] == "Q12")
    assert "(+14.85%)" in q12["answer"]


def test_experiment_report_does_not_claim_every_order_is_profitable() -> None:
    text = (ROOT / "reports" / "experiment_analysis.md").read_text(encoding="utf-8").lower()
    assert "each night order" not in text
    assert text.count("average night order") == 2


def test_segments_without_orders_are_hidden_not_shown_as_zero() -> None:
    at = _run_app(flt_dn=NIGHT)
    assert len(_chart(at, "Contribution margin per order")[0]["x"]) == 2
    segments = [d.value["Segment"].tolist() for d in at.dataframe if "Segment" in d.value.columns]
    assert segments == [[NIGHT], ["Night"]]


# --- Stage 5 regressions ---


def test_changing_city_drops_stores_from_other_cities() -> None:
    at = _run_app(flt_stores=["SBEN01", "SMUM02"], flt_cities=["Mumbai"])
    assert at.session_state["flt_stores"] == ["SMUM02"]
    assert _scorecard(at)["store_id"].tolist() == ["SMUM02"]


def test_cfo_memo_fits_one_page() -> None:
    words = (ROOT / "reports" / "cfo_memo.md").read_text(encoding="utf-8").replace("|", " ").split()
    assert len(words) <= 520, f"CFO memo has {len(words)} words"


# --- Full-brief requirements: week and hour filters, repeat rate, drill-down, bonus ---

BANDS = ["00:00–03:59", "06:00–11:59", "12:00–16:59", "17:00–21:59", "22:00–23:59"]
ALL_CITIES = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]


@pytest.mark.parametrize(
    "filters",
    [
        {"weeks": [9]},
        {"weeks": [10, 16], "cities": ["Mumbai"]},
        {"hour_bands": ["22:00–23:59"]},
        {"hour_bands": ["00:00–03:59", "06:00–11:59"], "weeks": [12], "experiment_group": "control"},
        {"weeks": [3], "period": "All 16 Weeks"},
    ],
)
def test_week_and_hour_filters_agree_across_datasets(dash_data, filters) -> None:
    fact = apply_fact_filters(dash_data.fact_daily, **filters)
    hist = apply_hist_filters(dash_data.delivery_hist, **filters)
    assert 0 < fact["orders"].sum() == hist["orders"].sum()
    assert set(fact["week_num"]) <= set(filters.get("weeks", range(1, 17)))
    assert set(fact["hour_band"]) <= set(filters.get("hour_bands", BANDS))


def test_hour_bands_reconcile_to_night_and_day(dash_data) -> None:
    fact = dash_data.fact_daily
    assert sorted(fact["hour_band"].unique()) == BANDS
    assert (fact.loc[fact["is_night"], "hour_band"] == "00:00–03:59").all()
    assert (fact.loc[~fact["is_night"], "hour_band"] != "00:00–03:59").all()


def test_night_store_cost_follows_week_filter(dash_data) -> None:
    fact = apply_fact_filters(dash_data.fact_daily, weeks=[9, 12])
    sc = compute_store_scorecard(fact, apply_spine_filters(dash_data.night_spine, weeks=[9, 12]))
    assert (sc["store_nights"] == 14).all()
    assert abs(sc["official_cm"].sum() - fact.loc[fact["is_night"], "official_cm"].sum()) < 0.05


def test_repeat_rate_matches_business_question_and_hides_unsafe_slices(dash_data) -> None:
    rates = dash_data.repeat_rates
    night = compute_repeat_rate(rates, places=ALL_CITIES, day_night=NIGHT)
    assert abs(night - float(dash_data.q08_repeat["night_repeat_rate_pct"].iloc[0])) < 0.0001
    assert compute_repeat_rate(rates, places=ALL_CITIES, day_night=NIGHT, hour_bands=["00:00–03:59"]) == night
    assert compute_repeat_rate(rates, places=["SBEN01"], weeks=[9]) is not None
    for unsafe in ({"weeks": [9, 10]}, {"hour_bands": BANDS[:2]}, {"places": ["SBEN01", "SBEN02"]}, {"places": []}):
        assert compute_repeat_rate(rates, **{"places": ALL_CITIES, **unsafe}) is None
    assert not {"customer_id", "order_id"} & set(rates.columns)


def test_sidebar_week_and_hour_filters_update_the_dashboard(dash_data) -> None:
    at = _run_app(flt_weeks=[9], flt_bands=["22:00–23:59"])
    expected = apply_fact_filters(dash_data.fact_daily, weeks=[9], hour_bands=["22:00–23:59"])["orders"].sum()
    cards = _plain(next(m.value for m in at.markdown if "Repeat rate" in m.value and "GMV" in m.value))
    assert f"{expected:,}" in cards and "N/A" not in cards
    # Choices that no longer fit are dropped instead of leaving an empty page
    at = _run_app(flt_weeks=[9], flt_period="Pre-Launch (Weeks 1–8)", flt_bands=["22:00–23:59"], flt_dn=NIGHT)
    assert at.session_state["flt_weeks"] == [] and at.session_state["flt_bands"] == []


def test_city_to_store_drill_down() -> None:
    # Like a user: open the city first, then one of its stores
    at = _run_app(drill_city="Mumbai")
    at.session_state["drill_store"] = "SMUM02"
    at.run()
    assert not at.exception
    stores = next(d.value for d in at.dataframe if "repeat" in d.value.columns)
    assert len(stores) == 7 and stores["store_id"].str.startswith("SMUM").all()
    assert _chart(at, "SMUM02: margin per order by hour")
    assert _chart(at, "SMUM02: margin per order by week")
    at.session_state["drill_city"] = "Hyderabad"
    at.run()
    assert not at.exception and at.session_state["drill_store"] == "All stores"


def test_every_mandatory_topic_is_on_the_live_page() -> None:
    at = _run_app()
    headings = " | ".join(s.value for s in at.subheader)
    for topic in ("Margin by hour band", "Drill down", "All measured effects", "before and after each fix", "12 business questions", "How AI was used", "next 4 weeks"):
        assert topic in headings, topic
    effects = next(d.value for d in at.dataframe if "ci95_low" in d.value.columns)
    assert effects["label"].str.contains("order value").sum() == 2
