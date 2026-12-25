"""Zippto Night Owl — Executive Analytics Dashboard (Streamlit).

Publicly accessible, login-free dashboard backed by compact pre-aggregated
Parquet & JSON artifacts in `dashboard/data/` (zero hardcoded business metrics,
zero absolute local paths).
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure sibling modules import cleanly whether launched from repo root or dashboard/
APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR.parent) not in sys.path:
    sys.path.insert(0, str(APP_DIR.parent))

import pandas as pd
import streamlit as st

from dashboard.charts import (
    chart_city_breakeven,
    chart_cm_comparison_bar,
    chart_delivery_time_histogram,
    chart_experiment_cm_bridge,
    chart_experiment_forest,
    chart_hour_band_cm,
    chart_night_forecast,
    chart_refund_attribution_comparison,
    chart_refund_by_city,
    chart_sla_common_threshold,
    chart_store_cm,
    chart_unit_economics_waterfall,
    chart_weekly_cm,
    chart_weekly_novelty,
    chart_weekly_orders_and_share,
)
from dashboard.data_loader import (
    DashboardData,
    apply_fact_filters,
    apply_hist_filters,
    apply_spine_filters,
    compute_kpis,
    compute_repeat_rate,
    compute_store_scorecard,
    compute_subsidy_impact,
    kpis_by,
    load_dashboard_data,
)
from dashboard.formatting import inr, inr_short, num, p_value

st.set_page_config(
    page_title="Zippto Night Owl — Executive Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="auto",
)

REPO_URL = "https://github.com/yashkaushal52-hash/zippto-night-owl"

APP_CSS = """
<style>
:root {
  --ink: #0F1B3D; --ink-2: #5B6785; --line: #E1E6F0; --card: #FFFFFF;
  --accent: #1D4ED8; --profit: #15803D; --loss: #C62828;
}
/* Leave room for Streamlit's fixed top bar so the title is never hidden */
[data-testid="stMainBlockContainer"] { padding: 4.5rem 2.25rem 3rem; max-width: 1400px; }
[data-testid="stApp"] { background: #F5F7FB; }
[data-testid="stHeader"] { background: #F5F7FB; }
[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid var(--line); }
/* Custom blocks keep the normal gap to whatever follows them */
[data-testid="stMarkdownContainer"]:has(.hero, .kpi-grid, .verdict, .note, .brand) { margin-bottom: 0; }
[data-testid="stSidebarHeader"] { height: 3rem; padding-bottom: 0; margin-bottom: 0; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 0.85rem; }
[data-testid="stMain"] h3 { font-size: 1.2rem; font-weight: 700; color: var(--ink); padding: 1rem 0 0.25rem; }

.brand { font-size: 1.15rem; font-weight: 700; color: var(--ink); }
.brand-sub { font-size: 0.86rem; color: var(--ink-2); }

.hero { background: linear-gradient(105deg, #0F1B3D 0%, #1E3A8A 100%); border-radius: 14px; padding: 1.35rem 1.6rem 1.25rem; }
.hero-title { font-size: 1.85rem; line-height: 1.2; font-weight: 700; color: #FFFFFF; }
.hero-sub { font-size: 1rem; color: #D3DCF5; margin-top: 0.3rem; }
.chips { display: flex; flex-wrap: wrap; gap: 0.45rem; margin-top: 0.85rem; }
.chip { font-size: 0.84rem; color: #FFFFFF; background: rgba(255,255,255,0.14); border-radius: 999px; padding: 0.18rem 0.75rem; }

[data-testid="stTabs"] [role="tablist"] { gap: 1.5rem; border-bottom: 1px solid var(--line); }
[data-testid="stTabs"] [role="tab"] { padding: 0.55rem 0; }
[data-testid="stTabs"] [role="tab"] p { font-size: 0.98rem; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] p { font-weight: 700; }

.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 0.9rem; }
.kpi-grid.six { grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }
.kpi-grid.six .kpi-value { font-size: 1.35rem; }
.kpi-grid.three { grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); }
.kpi-card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 0.95rem 1.15rem; }
.kpi-label { font-size: 0.9rem; font-weight: 600; color: var(--ink-2); }
.kpi-value { font-size: 1.7rem; line-height: 1.25; font-weight: 700; color: var(--ink); margin-top: 0.15rem; }
.kpi-value.profit { color: var(--profit); }
.kpi-value.loss { color: var(--loss); }
.kpi-sub { font-size: 0.88rem; color: var(--ink-2); margin-top: 0.2rem; }

.verdict { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 1.2rem 1.4rem; color: var(--ink); }
.verdict-head { font-size: 1.2rem; font-weight: 700; }
.verdict-lead { margin-top: 0.3rem; font-size: 1rem; line-height: 1.55; }
.verdict-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1.5rem; margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--line); }
.verdict-grid h4 { font-size: 0.92rem; font-weight: 700; color: var(--ink-2); padding: 0; margin: 0 0 0.2rem; }
.verdict-grid .figure { font-size: 1.4rem; font-weight: 700; line-height: 1.3; }
.verdict-grid p { font-size: 0.93rem; line-height: 1.5; margin: 0; }
.verdict-note { font-size: 0.86rem; color: var(--ink-2); margin-top: 0.9rem; }

.note { background: #EDF2FE; border-radius: 10px; padding: 0.8rem 1.05rem; color: var(--ink); font-size: 0.95rem; line-height: 1.55; }
.note.warn { background: #FFF5DF; }

[data-testid="stPlotlyChart"] { background: var(--card); border: 1px solid var(--line); border-radius: 12px; overflow: hidden; }
[data-testid="stTable"] { background: var(--card); overflow-x: auto; }
@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"] { padding: 4.25rem 1rem 2rem; }
  .hero-title { font-size: 1.45rem; }
}
</style>
"""
st.markdown(APP_CSS, unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def get_data() -> DashboardData:
    return load_dashboard_data()


def html(markup: str) -> None:
    """Render an HTML block; indentation is stripped so Markdown never treats it as code."""
    st.markdown("".join(line.strip() + " " for line in markup.splitlines() if line.strip()), unsafe_allow_html=True)


def tone_of(value: float) -> str:
    return "profit" if value > 0 else "loss" if value < 0 else ""


def render_kpis(cards: list[tuple], three: bool = False, six: bool = False) -> None:
    """Render equal-height KPI cards from (label, value, sub[, tone]) tuples."""
    body = "".join(
        f'<div class="kpi-card"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value {tone[0] if tone else ""}">{value}</div><div class="kpi-sub">{sub}</div></div>'
        for label, value, sub, *tone in cards
    )
    html(f'<div class="kpi-grid{" three" if three else " six" if six else ""}">{body}</div>')


def show_chart(fig, key: str | None = None) -> None:
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False}, key=key)


def show_table(df: pd.DataFrame, labels: dict[str, str], formats: dict, profit_cols: tuple[str, ...] = (), widths: dict[str, str] | None = None) -> None:
    """Show a full-height table with readable headers, formatted numbers and green/red margins."""
    styler = df.style.format({c: f for c, f in formats.items() if c in df.columns}, na_rep="–")
    if profit_cols:
        styler = styler.map(
            lambda v: "color: #15803D" if v > 0 else "color: #C62828" if v < 0 else "",
            subset=list(profit_cols),
        )
    config = {c: st.column_config.Column(labels.get(c, c), width=(widths or {}).get(c)) for c in df.columns}
    st.dataframe(styler, width="stretch", height=35 * (len(df) + 1) + 3, hide_index=True, column_config=config)


def count(value: float) -> str:
    return num(value, 0)


def pct(value: float) -> str:
    return f"{num(value)}%"


def signed_inr(value: float) -> str:
    return inr(value, signed=True)


def day(value) -> str:
    return f"{value.day} {value:%b %Y}"


def whole_inr(value: float) -> str:
    return inr(value, 0)


def main() -> None:
    data = get_data()
    fact = data.fact_daily
    summaries = data.summaries
    ue_sum = summaries["unit_economics"]
    exp_sum = summaries["experiment"]
    audit_sum = summaries["audit"]
    pipe_audit = summaries["pipeline_audit"]
    ca = pipe_audit["cleaning_audit"]
    ra = pipe_audit["refund_audit"]

    all_cities = sorted(fact["city"].unique().tolist())
    min_d = fact["order_date"].min()
    max_d = fact["order_date"].max()

    def reset_filters() -> None:
        st.session_state["flt_period"] = "Since Launch (Weeks 9–16)"
        st.session_state["flt_cities"] = all_cities
        st.session_state["flt_stores"] = []
        st.session_state["flt_dates"] = (min_d, max_d)
        st.session_state["flt_dn"] = "All"
        st.session_state["flt_exp"] = "All"
        st.session_state["flt_weeks"] = []
        st.session_state["flt_bands"] = []

    # Initialize session defaults cleanly once
    if "flt_period" not in st.session_state:
        reset_filters()

    # --- Sidebar Filters ---
    with st.sidebar:
        html('<div class="brand">🌙 Zippto Night Owl</div><div class="brand-sub">India AI Open, Round 2</div>')

        period = st.selectbox(
            "Period",
            options=["Since Launch (Weeks 9–16)", "All 16 Weeks", "Pre-Launch (Weeks 1–8)"],
            key="flt_period",
        )
        period_rows = fact if period == "All 16 Weeks" else fact.loc[fact["is_post_launch"] == period.startswith("Since")]
        week_options = sorted(int(w) for w in period_rows["week_num"].unique())
        st.session_state["flt_weeks"] = [w for w in st.session_state["flt_weeks"] if w in week_options]
        weeks = st.multiselect("Week", options=week_options, placeholder="All weeks", format_func=lambda w: f"Week {w}", key="flt_weeks")
        selected_cities = st.multiselect(
            "City",
            options=all_cities,
            key="flt_cities",
        )
        available_stores = sorted(
            data.dim_stores.loc[data.dim_stores["city"].isin(selected_cities), "store_id"].tolist()
        )
        # Keep only stores still valid for chosen cities
        st.session_state["flt_stores"] = [s for s in st.session_state["flt_stores"] if s in available_stores]
        selected_stores_raw = st.multiselect(
            "Store",
            options=available_stores,
            placeholder="All stores in these cities",
            key="flt_stores",
        )
        effective_stores = selected_stores_raw if selected_stores_raw else (available_stores if selected_cities else [])

        date_input_val = st.date_input(
            "Dates (IST)",
            min_value=min_d,
            max_value=max_d,
            key="flt_dates",
        )
        if isinstance(date_input_val, (tuple, list)) and len(date_input_val) == 2:
            date_range = (date_input_val[0], date_input_val[1])
        else:
            date_range = (min_d, max_d)

        dn_choice = st.radio(
            "Time of day",
            options=["All", "Night (00:00–03:59 IST)", "Day (06:00–23:59 IST)"],
            key="flt_dn",
        )
        band_rows = fact if dn_choice == "All" else fact.loc[fact["is_night"] == dn_choice.startswith("Night")]
        band_options = sorted(band_rows["hour_band"].unique().tolist())
        st.session_state["flt_bands"] = [b for b in st.session_state["flt_bands"] if b in band_options]
        hour_bands = st.multiselect("Hour band (IST)", options=band_options, placeholder="All hours", key="flt_bands")
        exp_choice = st.selectbox(
            "Experiment group",
            options=["All", "control", "free_delivery"],
            format_func={"All": "All customers", "control": "Control (₹25 fee)", "free_delivery": "Free delivery"}.get,
            key="flt_exp",
        )

        st.button("Reset filters", on_click=reset_filters, width="stretch")
        st.caption(
            f"{count(fact['orders'].sum())} cleaned delivered orders over {fact['week_num'].nunique()} weeks, {day(min_d)} to {day(max_d)}. "
            f"Night means 00:00–03:59 IST. Night delivery launched on {day(fact.loc[fact['is_post_launch'], 'order_date'].min())}."
        )

    # Apply filters consistently across analytical slices
    filtered = apply_fact_filters(
        fact,
        period=period,
        cities=selected_cities,
        stores=effective_stores,
        date_range=date_range,
        day_night=dn_choice,
        experiment_group=exp_choice,
        weeks=weeks,
        hour_bands=hour_bands,
    )
    # Any margin after fixed store cost ignores the experiment filter: both groups share that cost
    margin_fact = apply_fact_filters(
        fact,
        period=period,
        cities=selected_cities,
        stores=effective_stores,
        date_range=date_range,
        day_night=dn_choice,
        experiment_group="All",
        weeks=weeks,
        hour_bands=hour_bands,
    )
    filtered_hist = apply_hist_filters(
        data.delivery_hist,
        period=period,
        cities=selected_cities,
        stores=effective_stores,
        date_range=date_range,
        day_night=dn_choice,
        experiment_group=exp_choice,
        weeks=weeks,
        hour_bands=hour_bands,
    )
    filtered_spine = apply_spine_filters(
        data.night_spine,
        cities=selected_cities,
        stores=effective_stores,
        date_range=date_range,
        weeks=weeks,
    )

    def repeat_card(day_night: str, exp: str = exp_choice, places: list[str] | None = None) -> str:
        """Repeat rate for the current filters, or N/A when customers can't be counted for them."""
        if places is None:
            places = selected_stores_raw or selected_cities
        rate = None if date_range != (min_d, max_d) else compute_repeat_rate(
            data.repeat_rates, places=places, period=period, weeks=weeks, day_night=day_night, hour_bands=hour_bands, experiment_group=exp
        )
        return "N/A" if rate is None else pct(rate)

    kpis_all = compute_kpis(filtered)
    kpis_night = compute_kpis(filtered.loc[filtered["is_night"]])
    kpis_day = compute_kpis(filtered.loc[~filtered["is_night"]])

    margin_night = compute_kpis(margin_fact.loc[margin_fact["is_night"]])
    margin_day = compute_kpis(margin_fact.loc[~margin_fact["is_night"]])
    one_group = exp_choice != "All"
    both_groups = " (both groups)" if one_group else ""

    # Unfiltered since-launch figures and constants used in explanatory text
    launch_fact = apply_fact_filters(fact)
    launch_night = compute_kpis(launch_fact.loc[launch_fact["is_night"]])
    launch_day = compute_kpis(launch_fact.loc[~launch_fact["is_night"]])
    costs = ue_sum["cost_sheet"]
    goods_margin = f"{costs['gross_margin_on_goods'] * 100:.0f}%"
    store_night_cost = whole_inr(costs["night_store_cost_per_store_per_night_inr"])
    assigned_users = count(exp_sum["integrity"]["total_assigned"])

    # Experiment effects always come from every assigned user
    eff_map = {e["metric"]: e for e in exp_sum["effects"]}
    e_var_cm = eff_map["night_cm_variable"]
    e_no = eff_map["night_orders"]
    e_nc = eff_map["converted_night"]
    subsidy = compute_subsidy_impact(exp_sum)
    treated, rollout = subsidy["treated"], subsidy["full_rollout"]

    # --- Header ---
    if not selected_cities:
        city_chip = "No city selected"
    elif len(selected_cities) == len(all_cities):
        city_chip = "All cities"
    else:
        city_chip = ", ".join(selected_cities)
    chips = [period, city_chip, f"{count(kpis_all['orders'])} orders selected"]
    if selected_stores_raw:
        chips.insert(2, f"{len(selected_stores_raw)} store{'s' if len(selected_stores_raw) > 1 else ''}")
    if date_range != (min_d, max_d):
        chips.insert(-1, f"{day(date_range[0])} to {day(date_range[1])}")
    if weeks:
        chips.insert(-1, f"Week{'s' if len(weeks) > 1 else ''} {', '.join(str(w) for w in sorted(weeks))}")
    if dn_choice != "All":
        chips.insert(-1, dn_choice)
    if hour_bands:
        chips.insert(-1, ", ".join(sorted(hour_bands)))
    html(
        f"""
        <div class="hero">
        <div class="hero-title">Zippto Night Owl</div>
        <div class="hero-sub">Is night delivery profitable, and does free delivery help?</div>
        <div class="chips">{"".join(f'<span class="chip">{c}</span>' for c in chips)}</div>
        </div>
        """
    )

    if one_group:
        html(
            f"""
            <div class="note warn"><strong>Showing <code>{exp_choice}</code> orders only.</strong>
            Orders, GMV, delivery times and refund rates follow this choice. Margins after store cost always cover both groups,
            because both use the same stores and share the same fixed night cost. Experiment results always use all {assigned_users} assigned users.</div>
            """
        )

    tabs = st.tabs([
        "Executive Overview",
        "Night vs Day",
        "Unit Economics",
        "City & Store",
        "Free-Delivery Experiment",
        "Refunds",
        "Habit & Forecast",
        "Data Quality & Methods",
    ])

    # Handle empty selection gracefully inside data-driven tabs
    no_data_msg = "No orders match these filters. Change the city, store, dates or time of day, or click **Reset filters**."
    has_night, has_day = kpis_night["orders"] > 0, kpis_day["orders"] > 0

    # ------------------------------------------------------------------
    # TAB A: EXECUTIVE OVERVIEW
    # ------------------------------------------------------------------
    with tabs[0]:
        if filtered.empty:
            st.warning(no_data_msg)
        else:
            render_kpis([
                ("Night orders", count(kpis_night["orders"]), f"of {count(kpis_all['orders'])} orders selected"),
                ("Night share of orders", pct(kpis_all["night_share_pct"]), f"{count(kpis_day['orders'])} day orders"),
                ("Total night contribution margin", inr_short(margin_night["official_cm"]), f"after {inr_short(margin_night['allocated_night_store_cost'])} fixed store cost{both_groups}", tone_of(margin_night["official_cm"]))
                if has_night else ("Total night contribution margin", "N/A", "No night orders selected"),
                ("Night margin per order", inr(margin_night["official_cm_per_order"], signed=True), f"{signed_inr(margin_night['var_cm_per_order'])} before {inr(margin_night['allocated_night_store_cost'] / margin_night['orders'])} fixed cost{both_groups}", tone_of(margin_night["official_cm_per_order"]))
                if has_night else ("Night margin per order", "N/A", "No night orders selected"),
                ("Day margin per order", inr(margin_day["official_cm_per_order"], signed=True), f"{inr_short(margin_day['official_cm'])} in total{both_groups}", tone_of(margin_day["official_cm_per_order"]))
                if has_day else ("Day margin per order", "N/A", "No day orders selected"),
                ("Effect of free delivery", f"{signed_inr(e_var_cm['abs_diff'])} per user", f"night variable margin, {num(e_var_cm['pct_lift'], 1)}% vs control", tone_of(e_var_cm["abs_diff"])),
            ], three=True)

            html(
                f"""
                <div class="verdict">
                <div class="verdict-head">Executive Verdict: stop blanket free night delivery and keep the ₹25 fee</div>
                <div class="verdict-lead">Night delivery is <strong>variable-margin positive on average</strong>
                ({signed_inr(ue_sum['night_variable_cm_per_order_inr'])} per order overall, {signed_inr(ue_sum['ctrl_night_variable_cm_per_order_inr'])} with the ₹25 fee),
                but fixed costs of {store_night_cost} per store per night turn that into
                <strong>{inr(ue_sum['night_summary']['cm_per_order_inr'])} per order</strong> at today's order volume. Free delivery makes the gap wider.</div>
                <div class="verdict-grid">
                <div><h4>What free delivery did</h4><div class="figure">{num(e_no['pct_lift'], signed=True)}% night orders</div>
                <p>The lift faded to {num(data.exp_weekly_comparison.iloc[-1]['orders_pct_lift'], signed=True)}% by week 16. There was no significant rise
                in customers ordering at night (p&nbsp;=&nbsp;{e_nc['p_value']:.3f}).</p></div>
                <div><h4>Estimated impact in the experiment</h4><div class="figure">₹{abs(treated['impact']) / 1e5:.2f} lakh lower margin</div>
                <p>Variable CM over 8 weeks across the {treated['users']:,} free-delivery users
                (95% CI: ₹{abs(treated['ci95_high']) / 1e5:.2f}–{abs(treated['ci95_low']) / 1e5:.2f} lakh).</p></div>
                <div><h4>Projection only: free delivery for everyone</h4><div class="figure">₹{abs(rollout['impact']) / 1e5:.2f} lakh lower margin</div>
                <p>Per 8 weeks if all {rollout['users']:,} users had free delivery
                (95% CI: ₹{abs(rollout['ci95_high']) / 1e5:.2f}–{abs(rollout['ci95_low']) / 1e5:.2f} lakh). This is not an actual loss or a realized saving.</p></div>
                </div>
                <div class="verdict-note">The verdict uses all orders since launch and all assigned users. It does not change with the filters.</div>
                </div>
                """
            )

            margin_all = compute_kpis(margin_fact)
            st.subheader("Selected orders at a glance")
            render_kpis([
                ("Orders", count(kpis_all["orders"]), "delivered"),
                ("GMV", inr_short(kpis_all["gross_gmv"]), "before refunds"),
                ("Order value", inr(kpis_all["aov"]), "average GMV"),
                ("Margin per order", signed_inr(margin_all["official_cm_per_order"]), f"after all costs{both_groups}", tone_of(margin_all["official_cm_per_order"])),
                ("On time", pct(kpis_all["on_time_pct"]), "within the promise"),
                ("Repeat rate", repeat_card(dn_choice), "customers with 2+ orders"),
            ], six=True)
            st.caption(
                "These six figures follow every filter in the sidebar. The repeat rate shows N/A for custom dates or for more than one store, week or hour band, "
                "because the same customer could be counted twice."
            )

            col_l, col_r = st.columns(2)
            with col_l:
                show_chart(
                    chart_cm_comparison_bar(
                        margin_night["var_cm_per_order"] if has_night else None,
                        margin_night["official_cm_per_order"] if has_night else None,
                        margin_day["official_cm_per_order"] if has_day else None,
                    )
                )
            with col_r:
                show_chart(chart_weekly_orders_and_share(filtered))

    # ------------------------------------------------------------------
    # TAB B: NIGHT VS DAY PERFORMANCE
    # ------------------------------------------------------------------
    with tabs[1]:
        if filtered.empty:
            st.warning(no_data_msg)
        else:
            html(
                f"""
                <div class="note"><strong>Night looks more punctual, but it is slower.</strong>
                Night orders are promised in {count(launch_night['avg_promised_min'])} minutes and day orders in {count(launch_day['avg_promised_min'])}, so the on-time rates are not directly comparable.
                Since launch, night deliveries took {num(launch_night['avg_delivered_min'] - launch_day['avg_delivered_min'])} minutes longer on average ({num(launch_night['avg_delivered_min'])} vs {num(launch_day['avg_delivered_min'])} minutes). A delivery exactly at the promised time counts as on time.</div>
                """
            )

            both = has_night and has_day

            def night_day(key: str, fmt) -> str:
                return f"{fmt(kpis_night[key])} / {fmt(kpis_day[key])}" if both else fmt(kpis_all[key])

            which = "Night / day" if both else "Night" if has_night else "Day"
            render_kpis([
                (f"{which} orders", night_day("orders", count), f"Night share {pct(kpis_all['night_share_pct'])}"),
                (f"{which} GMV", night_day("gross_gmv", lambda v: inr_short(v).replace(" crore", " cr")), f"{inr_short(kpis_all['net_gmv'])} total after refunds"),
                (f"{which} order value", night_day("aov", lambda v: inr(v, 0)), "Average GMV per order"),
                (f"{which} delivery time", night_day("avg_delivered_min", num), "Average minutes"),
                (f"{which} on time", night_day("on_time_pct", pct), "Within the promised time"),
                (f"{which} repeat rate", " / ".join(repeat_card(s) for s, has in (("Night (00:00–03:59 IST)", has_night), ("Day (06:00–23:59 IST)", has_day)) if has), "Customers with 2+ orders"),
            ], three=True)

            c_l, c_r = st.columns(2)
            with c_l:
                show_chart(chart_delivery_time_histogram(filtered_hist))
            with c_r:
                show_chart(chart_sla_common_threshold(kpis_day, kpis_night))

            # Summary table by day/night
            dn_tbl = pd.DataFrame([
                {
                    "Segment": "Night (00:00–03:59 IST)",
                    "Orders": int(kpis_night["orders"]),
                    "Gross GMV (₹)": round(kpis_night["gross_gmv"], 2),
                    "AOV (₹)": round(kpis_night["aov"], 2),
                    "Promised SLA (min)": round(kpis_night["avg_promised_min"], 1),
                    "Avg Delivered (min)": round(kpis_night["avg_delivered_min"], 2),
                    "Official On-Time %": round(kpis_night["on_time_pct"], 2),
                    "≤10 min %": round(kpis_night["le_10_pct"], 2),
                    "≤15 min %": round(kpis_night["le_15_pct"], 2),
                },
                {
                    "Segment": "Day (06:00–23:59 IST)",
                    "Orders": int(kpis_day["orders"]),
                    "Gross GMV (₹)": round(kpis_day["gross_gmv"], 2),
                    "AOV (₹)": round(kpis_day["aov"], 2),
                    "Promised SLA (min)": round(kpis_day["avg_promised_min"], 1),
                    "Avg Delivered (min)": round(kpis_day["avg_delivered_min"], 2),
                    "Official On-Time %": round(kpis_day["on_time_pct"], 2),
                    "≤10 min %": round(kpis_day["le_10_pct"], 2),
                    "≤15 min %": round(kpis_day["le_15_pct"], 2),
                },
            ])
            show_table(
                dn_tbl.loc[dn_tbl["Orders"] > 0],
                labels={"Gross GMV (₹)": "GMV", "AOV (₹)": "Order value", "Promised SLA (min)": "Promised (min)", "Avg Delivered (min)": "Delivered (min)", "Official On-Time %": "On time", "≤10 min %": "Within 10 min", "≤15 min %": "Within 15 min"},
                formats={"Orders": count, "Gross GMV (₹)": whole_inr, "AOV (₹)": inr, "Promised SLA (min)": count, "Avg Delivered (min)": num, "Official On-Time %": pct, "≤10 min %": pct, "≤15 min %": pct},
            )

    # ------------------------------------------------------------------
    # TAB C: UNIT ECONOMICS
    # ------------------------------------------------------------------
    with tabs[2]:
        if filtered.empty:
            st.warning(no_data_msg)
        else:
            c_wf1, c_wf2 = st.columns(2)
            with c_wf1:
                if has_night:
                    show_chart(chart_unit_economics_waterfall(kpis_night, "Night", include_fixed_cost=not one_group))
                else:
                    st.info("No night orders match these filters.")
            with c_wf2:
                if has_day:
                    show_chart(chart_unit_economics_waterfall(kpis_day, "Day", include_fixed_cost=not one_group))
                else:
                    st.info("No day orders match these filters.")
            st.caption(
                f"Net revenue = {goods_margin} of (GMV − discount) + delivery fee. Contribution margin (CM) = net revenue − rider cost − {whole_inr(costs['packaging_cost_per_order'])} packaging − night store cost. "
                f"Variable CM leaves out the night store cost, which is {store_night_cost} per store per night."
                + (" With one experiment group selected, the charts above stop at variable CM and the weekly chart below covers both groups." if one_group else "")
            )

            st.subheader("Margin by hour band")
            bands = kpis_by(margin_fact, "hour_band")
            show_chart(chart_hour_band_cm(bands))
            show_table(
                bands[["hour_band", "orders", "order_value", "discount_each", "net_revenue_each", "rider_cost_each", "packaging_cost_each", "store_cost_each", "official_cm_each"]],
                labels={"hour_band": "Hour band (IST)", "orders": "Orders", "order_value": "GMV", "discount_each": "Discount", "net_revenue_each": "Net revenue", "rider_cost_each": "Rider cost", "packaging_cost_each": "Packaging", "store_cost_each": "Night store cost", "official_cm_each": "Margin"},
                formats={"orders": count, **{c: inr for c in ("order_value", "discount_each", "net_revenue_each", "rider_cost_each", "packaging_cost_each", "store_cost_each", "official_cm_each")}},
                profit_cols=("official_cm_each",),
            )
            st.caption(f"All amounts are per order. Rider cost changes with the hour, so late evening earns less than the rest of the day. No orders fall between 04:00 and 05:59.{' This section covers both experiment groups.' if one_group else ''}")
            by_both = margin_fact.groupby(["city", "hour_band"])[["official_cm", "orders"]].sum()
            grid = (by_both["official_cm"] / by_both["orders"]).unstack().reset_index().rename_axis(columns=None)
            band_cols = [c for c in grid.columns if c != "city"]
            st.markdown("**Margin per order by city and hour band**")
            show_table(grid, labels={"city": "City"}, formats={c: signed_inr for c in band_cols}, profit_cols=tuple(band_cols))

            st.subheader("Margin by week")
            show_chart(chart_weekly_cm(margin_fact))

            st.subheader("How many night orders does a store need?")
            st.caption("Break-even orders per store per night, based on all orders since launch. This section does not change with the filters.")
            render_kpis([
                ("If everyone pays ₹25", num(ue_sum["breakeven_orders_per_store_night_control"]), f"{signed_inr(ue_sum['ctrl_night_variable_cm_per_order_inr'])} variable CM per order"),
                ("At today's mix", num(ue_sum["breakeven_orders_per_store_night_blended"]), f"{signed_inr(ue_sum['night_variable_cm_per_order_inr'])} variable CM per order"),
                ("If everyone gets free delivery", num(ue_sum["breakeven_orders_per_store_night_free_delivery"]), f"{signed_inr(ue_sum['treat_night_variable_cm_per_order_inr'])} variable CM per order"),
            ], three=True)

            show_chart(
                chart_city_breakeven(
                    audit_sum["city_audit"],
                    ue_sum["breakeven_orders_per_store_night_control"],
                    ue_sum["breakeven_orders_per_store_night_blended"],
                    ue_sum["breakeven_orders_per_store_night_free_delivery"],
                )
            )
            cities = sorted(audit_sum["city_audit"], key=lambda c: -c["control_scaled_orders_per_sn"])
            clear = [c["city"] for c in cities if c["control_scaled_cm_per_order_est"] > 0]
            headline = (
                "No city is" if not clear else f"{clear[0]} is the only city" if len(clear) == 1 else f"{', '.join(clear)} are"
            )
            city_text = "; ".join(
                f"{c['city']} {num(c['control_scaled_orders_per_sn'])} orders (est. {signed_inr(c['control_scaled_cm_per_order_est'])} per order)" for c in cities
            )
            html(
                f"""
                <div class="note"><strong>{headline} estimated to clear break-even if everyone pays ₹25.</strong>
                Today's order counts include extra orders from free delivery, so the estimate scales each city's control group to all its users.
                Orders per store per night, against a break-even of {num(ue_sum['breakeven_orders_per_store_night_control'])}: {city_text}.</div>
                """
            )

    # ------------------------------------------------------------------
    # TAB D: CITY & STORE ANALYSIS
    # ------------------------------------------------------------------
    with tabs[3]:
        if filtered.empty:
            st.warning(no_data_msg)
        else:
            st.info(
                "City and store profitability are calculated from the overall business, not an individual experiment group. The break-even scorecard uses all night orders. "
                "Control and free-delivery orders share the same stores and fixed night cost, so the experiment group filter does not change this tab."
            )
            st.subheader("City performance")
            city_tbl = (
                margin_fact.groupby("city", as_index=False)
                .agg(
                    orders=("orders", "sum"),
                    gross_gmv=("gross_gmv", "sum"),
                    refunded_gmv=("refunded_gmv", "sum"),
                    net_revenue=("net_revenue", "sum"),
                    rider_cost=("rider_cost", "sum"),
                    packaging_cost=("packaging_cost", "sum"),
                    allocated_night_store_cost=("allocated_night_store_cost", "sum"),
                    variable_cm=("variable_cm", "sum"),
                    official_cm=("official_cm", "sum"),
                )
            )
            city_tbl["net_gmv"] = city_tbl["gross_gmv"] - city_tbl["refunded_gmv"]
            city_tbl["var_cm_per_order"] = city_tbl["variable_cm"] / city_tbl["orders"]
            city_tbl["official_cm_per_order"] = city_tbl["official_cm"] / city_tbl["orders"]
            city_tbl = city_tbl.sort_values("official_cm_per_order", ascending=False)
            show_table(
                city_tbl[["city", "orders", "net_gmv", "net_revenue", "allocated_night_store_cost", "variable_cm", "official_cm", "var_cm_per_order", "official_cm_per_order"]].round(2),
                labels={"city": "City", "orders": "Orders", "net_gmv": "Net GMV", "net_revenue": "Net revenue", "allocated_night_store_cost": "Night store cost", "variable_cm": "Variable CM", "official_cm": "Official CM", "var_cm_per_order": "Variable CM / order", "official_cm_per_order": "Official CM / order"},
                formats={"orders": count, "net_gmv": whole_inr, "net_revenue": whole_inr, "allocated_night_store_cost": whole_inr, "variable_cm": whole_inr, "official_cm": whole_inr, "var_cm_per_order": inr, "official_cm_per_order": inr},
                profit_cols=("official_cm", "official_cm_per_order"),
            )

            st.subheader("Drill down: city, then store, then hours and weeks")
            drill_1, drill_2 = st.columns(2)
            city_options = city_tbl["city"].tolist()
            drill_city = drill_1.selectbox("Open a city", city_options, key="drill_city")
            city_rows = margin_fact.loc[margin_fact["city"] == drill_city]
            store_options = ["All stores", *sorted(city_rows["store_id"].unique())]
            if st.session_state.get("drill_store") not in store_options:
                st.session_state["drill_store"] = "All stores"
            drill_store = drill_2.selectbox("Open a store", store_options, key="drill_store")

            store_tbl = kpis_by(city_rows, "store_id").sort_values("official_cm_each")
            store_tbl["repeat"] = [repeat_card(dn_choice, "All", [s]) for s in store_tbl["store_id"]]
            show_table(
                store_tbl[["store_id", "orders", "gmv", "order_value", "official_cm_each", "on_time_pct", "repeat"]],
                labels={"store_id": f"{drill_city} store", "orders": "Orders", "gmv": "GMV", "order_value": "Order value", "official_cm_each": "Margin / order", "on_time_pct": "On time", "repeat": "Repeat rate"},
                formats={"orders": count, "gmv": whole_inr, "order_value": inr, "official_cm_each": signed_inr, "on_time_pct": pct},
                profit_cols=("official_cm_each",),
            )
            st.caption("Repeat rate here is the share of a store's customers who ordered from that same store 2+ times. This table and the two charts cover both experiment groups.")
            opened = city_rows if drill_store == "All stores" else city_rows.loc[city_rows["store_id"] == drill_store]
            opened_name = drill_city if drill_store == "All stores" else drill_store
            dc1, dc2 = st.columns(2)
            with dc1:
                show_chart(chart_hour_band_cm(kpis_by(opened, "hour_band"), f"{opened_name}: margin per order by hour (₹)"), key="drill_hours")
            with dc2:
                show_chart(chart_weekly_cm(opened, f"{opened_name}: margin per order by week (₹)"), key="drill_weeks")

            st.subheader("Store profitability")
            show_chart(chart_store_cm(margin_fact))

            # Night-enabled store break-even scorecard (always all experiment groups)
            if margin_fact["is_night"].any() and not filtered_spine.empty:
                st.subheader("Night store break-even scorecard")
                sc = compute_store_scorecard(margin_fact, filtered_spine)
                profitable_cnt = int((sc["status"] == "Profitable").sum())
                st.caption(f"Profitable night stores in the selected cities, stores and dates: **{profitable_cnt} / {len(sc)}**")
                show_table(
                    sc.sort_values("official_cm_per_order", ascending=False)[
                        ["store_id", "city", "store_nights", "night_orders", "orders_per_store_night", "variable_cm", "fixed_cost", "official_cm", "official_cm_per_order", "status"]
                    ].round(2),
                    labels={"store_id": "Store", "city": "City", "store_nights": "Nights", "night_orders": "Night orders", "orders_per_store_night": "Orders / night", "variable_cm": "Variable CM", "fixed_cost": "Fixed cost", "official_cm": "Official CM", "official_cm_per_order": "CM / order", "status": "Status"},
                    formats={"store_nights": count, "night_orders": count, "orders_per_store_night": num, "variable_cm": whole_inr, "fixed_cost": whole_inr, "official_cm": whole_inr, "official_cm_per_order": inr},
                    profit_cols=("official_cm", "official_cm_per_order"),
                )

    # ------------------------------------------------------------------
    # TAB E: FREE-DELIVERY EXPERIMENT
    # ------------------------------------------------------------------
    with tabs[4]:
        integ = exp_sum["integrity"]
        nov = exp_sum["novelty"]
        wk_trend = audit_sum["weekly_novelty"]

        html(
            f"""
            <div class="verdict">
            <div class="verdict-head">Free delivery brought more orders but lost money</div>
            <div class="verdict-lead">Night orders per user rose <strong>{num(e_no['pct_lift'], signed=True)}%</strong> (p = {e_no['p_value']:.1e}),
            but night variable margin fell by <strong>{inr(abs(e_var_cm['abs_diff']))} per assigned user</strong>
            (95% CI: {inr(e_var_cm['ci95_low'])} to {inr(e_var_cm['ci95_high'])}, p = {e_var_cm['p_value']:.1e}).
            It did not significantly raise the share of users who order at night (p = {e_nc['p_value']:.3f}),
            and the extra orders had faded to {num(data.exp_weekly_comparison.iloc[-1]['orders_pct_lift'], signed=True)}% by week 16.</div>
            <div class="verdict-note">Results always use all {assigned_users} randomly assigned users, including those who never ordered. Sidebar filters do not change this tab.
            Confidence intervals come from {count(int(e_var_cm["method"].rsplit("B", 1)[1]))} bootstrap samples of customers.</div>
            </div>
            """
        )
        render_kpis([
            ("Night orders per user", f"{e_no['control']:.4f} → {e_no['treatment']:.4f}", "control → free delivery"),
            ("Night variable margin per user", f"{inr(e_var_cm['control'])} → {inr(e_var_cm['treatment'])}", "control → free delivery"),
            ("Weekly change in lift", f"{num(wk_trend['linear_trend_slope_pp_per_week'], signed=True)} points", f"R² = {wk_trend['linear_trend_r2']:.2f}, p = {wk_trend['linear_trend_p_value']:.4f}"),
            ("Users per group", f"{integ['control']:,} / {integ['free_delivery']:,}", f"Split check passed (p&nbsp;=&nbsp;{integ['srm_p_value']:.4f}, χ²&nbsp;=&nbsp;{integ['srm_chi2']:.4f})"),
        ])

        ec1, ec2 = st.columns(2)
        with ec1:
            show_chart(chart_experiment_cm_bridge(exp_sum["cm_bridge_night_per_assigned_user"]))
        with ec2:
            show_chart(chart_experiment_forest(data.exp_treatment_effects))
        st.caption(f"*Fixed night-store cost is split between the groups by order count, because both use the same {ue_sum['total_night_stores']} stores. Variable CM is the fair measure of what free delivery caused.")

        show_chart(chart_weekly_novelty(data.exp_weekly_comparison))

        st.subheader("All measured effects")
        st.caption("Each row is measured per assigned user, except order value, which is measured per order placed.")
        eff_tbl = data.exp_treatment_effects[["label", "control", "treatment", "abs_diff", "pct_lift", "ci95_low", "ci95_high", "p_value"]].copy()
        eff_tbl["Significance (α=0.05)"] = eff_tbl["p_value"].apply(lambda p: "Significant" if p < 0.05 else "Not significant")
        eff_tbl["pct_lift"] = eff_tbl.apply(
            lambda r: f"{num(r['pct_lift'], signed=True)}%" if r["control"] > 0 else f"N/A (loss +{abs(r['abs_diff'] / r['control']) * 100:.1f}%)",
            axis=1,
        )
        eff_tbl["label"] = eff_tbl["label"].str.replace(" per assigned customer", "", regex=False).str.replace(", INR)", ", ₹)", regex=False).str.replace("(INR)", "(₹)", regex=False).str.replace(" placed, INR)", ", ₹)", regex=False)
        four = lambda v: num(v, 4)  # noqa: E731
        show_table(
            eff_tbl,
            labels={"label": "Measure", "control": "Control", "treatment": "Free delivery", "abs_diff": "Difference", "pct_lift": "Change", "ci95_low": "CI low", "ci95_high": "CI high", "p_value": "p-value", "Significance (α=0.05)": "Significance"},
            formats={"control": four, "treatment": four, "abs_diff": four, "ci95_low": four, "ci95_high": four, "p_value": p_value},
            widths={"label": "large"},
        )

        with st.expander("Were the two groups comparable before launch?"):
            c_s1, c_s2 = st.columns(2)
            with c_s1:
                st.markdown("**Group sizes by city**")
                show_table(
                    data.exp_srm_by_city,
                    labels={"city": "City", "control": "Control", "free_delivery": "Free delivery", "expected_each": "Expected each", "chi2": "χ²", "p_value": "p-value"},
                    formats={"control": count, "free_delivery": count, "expected_each": lambda v: num(v, 1), "chi2": lambda v: num(v, 4), "p_value": p_value},
                )
            with c_s2:
                st.markdown("**Behaviour before launch (weeks 1–8)**")
                balance = data.exp_pre_launch_balance.set_index("experiment_group").T.rename_axis("measure").reset_index()
                balance["measure"] = balance["measure"].map({
                    "assigned_users": "Assigned users", "pre_active_users": "Users who ordered", "pre_active_pct": "Users who ordered (%)",
                    "pre_total_orders": "Orders", "pre_orders_per_user": "Orders per user", "pre_gmv_per_user_inr": "GMV per user (₹)", "pre_cm_per_user_inr": "CM per user (₹)",
                }).fillna(balance["measure"])
                tidy = lambda v: num(v, 0 if float(v).is_integer() else 2)  # noqa: E731
                show_table(balance, labels={"measure": "Measure", "control": "Control", "free_delivery": "Free delivery"}, formats={"control": tidy, "free_delivery": tidy})
            strat = audit_sum["pre_launch_stratification"]
            st.caption(
                f"The share of users who ordered before launch differs slightly (p = {integ['pre_launch_balance']['active_pct_p_value']:.4f}), "
                f"but orders per user (p = {integ['pre_launch_balance']['pre_orders_p_value']:.4f}) and GMV per user (p = {integ['pre_launch_balance']['pre_gmv_p_value']:.4f}) are balanced. "
                f"Adjusting for this moves the night variable CM effect only from {inr(strat['unadjusted_night_var_cm_ate'])} to {inr(strat['post_stratified_night_var_cm_ate'])}, a {abs(strat['post_stratified_night_var_cm_ate'] / strat['unadjusted_night_var_cm_ate'] - 1) * 100:.2f}% difference."
            )

    # ------------------------------------------------------------------
    # TAB F: REFUNDS
    # ------------------------------------------------------------------
    with tabs[5]:
        if filtered.empty:
            st.warning(no_data_msg)
        else:
            timing = audit_sum["refund_audit"]
            overstated = 100 * (timing["wrong_night_refund_pct"] / timing["parent_night_refund_pct"] - 1)
            html(
                f"""
                <div class="note"><strong>Refunds are counted against the original order.</strong>
                Every refund is recorded exactly {ra['max_refund_lag_hours']:.0f} hours after the order. Using the refund time instead would move
                {count(ra['cross_day_night_boundary_count'])} refunds between day and night, {ra['cross_launch_boundary_count']} across the launch date
                and {ra['post_window_refund_timestamp_count']} past the end of the data. It would overstate the night refund rate by {overstated:.0f}%
                ({pct(timing['wrong_night_refund_pct'])} instead of {pct(timing['parent_night_refund_pct'])}).</div>
                """
            )
            render_kpis([
                ("Night refund rate", pct(kpis_night["refund_rate_pct"]) if has_night else "N/A", f"{inr_short(kpis_night['refunded_gmv'])} refunded"),
                ("Day refund rate", pct(kpis_day["refund_rate_pct"]) if has_day else "N/A", f"{inr_short(kpis_day['refunded_gmv'])} refunded"),
                ("Night CM per order", signed_inr(margin_night["official_cm_per_order"]), f"Official formula{both_groups}", tone_of(margin_night["official_cm_per_order"])) if has_night else ("Night CM per order", "N/A", "Official formula"),
                ("Night CM after refunds", signed_inr(margin_night["refund_adj_cm_per_order"]), f"If the {goods_margin} goods margin is lost{both_groups}", tone_of(margin_night["refund_adj_cm_per_order"])) if has_night else ("Night CM after refunds", "N/A", f"If the {goods_margin} goods margin is lost"),
            ])

            rc1, rc2 = st.columns(2)
            with rc1:
                city_ref = filtered.groupby(["city", "day_night"], as_index=False).agg(refunded_gmv=("refunded_gmv", "sum"), gross_gmv=("gross_gmv", "sum"))
                city_ref["refund_rate_pct"] = 100.0 * city_ref["refunded_gmv"] / city_ref["gross_gmv"]
                show_chart(chart_refund_by_city(city_ref))
            with rc2:
                show_chart(chart_refund_attribution_comparison(audit_sum["refund_audit"]))
                st.caption("This chart uses all orders since launch and does not change with the filters.")

            st.subheader("How much could refunds hurt margin?")
            if one_group:
                st.caption("This table covers both experiment groups.")
            sens_tbl = pd.DataFrame([
                {
                    "Segment": "Night",
                    "Orders": int(margin_night["orders"]),
                    "Official CM / Order (₹)": round(margin_night["official_cm_per_order"], 2),
                    "Refund-Adj CM / Order (22% GM, ₹)": round(margin_night["refund_adj_cm_per_order"], 2),
                    "Stress CM / Order (100% GMV, ₹)": round(margin_night["full_refund_stress_cm"] / margin_night["orders"], 2) if margin_night["orders"] else 0.0,
                },
                {
                    "Segment": "Day",
                    "Orders": int(margin_day["orders"]),
                    "Official CM / Order (₹)": round(margin_day["official_cm_per_order"], 2),
                    "Refund-Adj CM / Order (22% GM, ₹)": round(margin_day["refund_adj_cm_per_order"], 2),
                    "Stress CM / Order (100% GMV, ₹)": round(margin_day["full_refund_stress_cm"] / margin_day["orders"], 2) if margin_day["orders"] else 0.0,
                },
            ])
            sens_cols = [c for c in sens_tbl.columns if c not in ("Segment", "Orders")]
            show_table(
                sens_tbl.loc[sens_tbl["Orders"] > 0],
                labels=dict(zip(sens_cols, ["Official CM / order", f"If goods margin is lost ({goods_margin})", "If full order value is lost (100%)"])),
                formats={"Orders": count, **{c: inr for c in sens_cols}},
                profit_cols=tuple(sens_cols),
            )

    # ------------------------------------------------------------------
    # TAB G: BONUS ANALYSES
    # ------------------------------------------------------------------
    with tabs[6]:
        habit, forecast = summaries["bonus"]["habit"], summaries["bonus"]["forecast"]
        night_u, other_u, gap = habit["night_users"], habit["other_customers"], habit["after_launch"]
        now, fee = forecast["current_mix"], forecast["all_pay_fee"]
        st.caption("This tab uses all orders and does not change with the filters.")

        st.subheader("Do night users order more during the day too?")
        more = gap["p_value"] < 0.05 and gap["diff"] > 0
        html(
            f"""
            <div class="note"><strong>{'Yes.' if more else 'No clear difference.'}</strong>
            Since launch, night users placed {num(night_u['after'], 2)} day orders each and other customers placed {num(other_u['after'], 2)}
            (difference {num(gap['diff'], 3, signed=True)}, 95% CI {num(gap['ci95_low'], 3, signed=True)} to {num(gap['ci95_high'], 3, signed=True)}, p = {gap['p_value']:.3f}).
            Customers chose whether to order at night, so this shows a pattern, not cause and effect.</div>
            """
        )
        three = lambda v: num(v, 3)  # noqa: E731
        show_table(
            pd.DataFrame([{"group": name, **values} for name, values in (("Night users (1+ night order)", night_u), ("Other customers", other_u))]),
            labels={"group": "Average day orders per customer", "customers": "Customers", "before": "8 weeks before launch", "after": "8 weeks after launch", "change": "Change"},
            formats={"customers": count, "before": three, "after": three, "change": lambda v: num(v, 3, signed=True)},
        )

        st.subheader("How many night orders should we expect over the next 4 weeks?")
        render_kpis([
            ("Today's mix", f"{count(now['weekly_orders'])} a week", f"95% range for a week: {count(now['weekly_low'])}–{count(now['weekly_high'])}"),
            ("If everyone pays ₹25 (estimate)", f"{count(fee['weekly_orders'])} a week", f"95% range for a week: {count(fee['weekly_low'])}–{count(fee['weekly_high'])}"),
            ("4-week night margin", f"{inr_short(now['horizon_margin'])} → {inr_short(fee['horizon_margin'])}", "today's mix → everyone pays ₹25"),
        ], three=True)
        show_chart(chart_night_forecast(forecast))
        errors = forecast["backtest_error_pct"]
        st.caption(
            "The forecast is the average of the last 4 weeks. Average error when earlier weeks were used to predict later ones: "
            + "; ".join(f"{k[0].lower() + k[1:]} {num(v, 1)}%" for k, v in errors.items())
            + ". The four-week average is used because a single week is noisy. Only 8 weeks of night data exist, so it cannot account for festivals, new stores or longer-term growth."
        )

    # ------------------------------------------------------------------
    # TAB H: DATA QUALITY & METHODOLOGY
    # ------------------------------------------------------------------
    with tabs[7]:
        render_kpis([
            ("Clean delivered orders", f"{ca['delivered_rows_clean']:,}", f"from {ca['raw_row_count']:,} raw rows"),
            ("Duplicates removed", f"{ca['duplicate_order_id_rows_removed']:,}", f"{ca['exact_full_row_duplicates']:,} exact, {ca['semantic_duplicate_rows_removed']:,} with different formatting"),
            ("UTC times converted", f"{ca['raw_utc_row_count']:,}", f"to IST; {ca['test_rows_excluded']:,} test orders removed"),
            ("Refunds matched", f"{ra['refund_row_count']:,}", f"{inr_short(ra['total_refund_gmv_abs'])}; {ra['orphan_refund_count']} unmatched"),
        ])

        checks = {v["name"]: v for v in pipe_audit["validations"]}
        passed = sum(1 for v in checks.values() if v["passed"])
        status = f"**Data checks:** {passed} of {len(checks)} passed. " + (
            "Checksums confirm the raw files were not changed." if pipe_audit["raw_files_unchanged"] else "The raw files changed during processing."
        )
        (st.success if passed == len(checks) and pipe_audit["raw_files_unchanged"] else st.error)(status)

        st.subheader("Data issues: before and after each fix")
        deduped = ca["unique_orders_after_dedup"]
        non_test = ca["non_test_unique_rows"]
        no_cancelled = non_test - ca["cancelled_rows_excluded_from_delivered"]
        st.table(pd.DataFrame([
            ("City spellings", count(ca["city_rows_standardized"]), "Mapped to one name per city", f"{len(ca['raw_city_counts'])} spellings", f"{len(all_cities)} cities"),
            ("UTC and IST times mixed", count(ca["raw_utc_row_count"]), "Converted UTC to IST", f"{count(ca['raw_utc_row_count'])} UTC rows", "0 UTC rows"),
            ("Duplicate orders", count(ca["duplicate_order_id_rows_removed"]), "Kept one copy of each order", f"{count(ca['raw_row_count'])} rows", f"{count(deduped)} rows"),
            ("Test orders", count(ca["test_rows_excluded"]), "Removed", f"{count(deduped)} rows", f"{count(non_test)} rows"),
            ("Cancelled orders", count(ca["cancelled_rows_excluded_from_delivered"]), "Left out of delivered orders", f"{count(non_test)} rows", f"{count(no_cancelled)} rows"),
            ("Refunds as negative rows", count(ra["refund_row_count"]), "Linked to the original order", f"{count(no_cancelled)} rows", f"{count(ca['delivered_rows_clean'])} rows"),
        ], columns=["Issue", "Rows affected", "Fix", "Before", "After"]).set_index("Issue"))

        st.subheader("Answers to the 12 business questions")
        q_df = pd.DataFrame(summaries["business_questions"]["summary_answers"])
        q_df["answer"] = q_df["answer"].str.replace("₹-", "−₹", regex=False)
        st.table(q_df.rename(columns={"id": "No.", "metric": "Question", "answer": "Answer", "sql_file": "SQL file"}).set_index("No."))

        st.subheader("Method and assumptions")
        night_stores, store_nights = ue_sum["total_night_stores"], int(ue_sum["reconciliation"]["spine_rows"])
        found = {name: int(checks[name]["metric_value"]) for name in ("no_orders_in_closed_window", "no_night_orders_at_day_only_stores", "no_pre_launch_night_orders")}
        st.markdown(
            f"""
- **Duplicates:** {len(ca['raw_city_counts'])} city spellings were standardised to {len(all_cities)} cities and `legacy_pos` times converted from UTC to IST before removing repeats of the same `order_id`. The {count(ca['duplicate_order_id_rows_removed'])} duplicates had {ca['duplicate_canonical_conflicts']} conflicting values.
- **Night window:** {found['no_orders_in_closed_window']} orders fall between 04:00 and 05:59 IST, {found['no_night_orders_at_day_only_stores']} night orders are at day-only stores, and {found['no_pre_launch_night_orders']} night orders are before launch.
- **Night store cost:** {night_stores} night stores × {store_nights // night_stores} nights = {store_nights} store-nights × {store_night_cost} = {whole_inr(ue_sum['reconciliation']['spine_night_store_cost_inr'])}. Nights with no orders would still be charged; this data has {int(ue_sum['reconciliation']['zero_order_store_nights'])}.
- **Experiment:** customers were assigned at random. All {assigned_users} are counted, including those with no orders. Variable CM is used because both groups share the fixed store cost.
- **Refund sensitivity:** the official CM follows `cost_sheet.json`. The refund view also takes off {goods_margin} of refunded GMV, and the worst case takes off all of it.
"""
        )

        st.subheader("How AI was used and checked")
        st.markdown(
            f"""
- **Where AI helped:** Antigravity built the first version. Claude Code audited it, fixed errors, redesigned this dashboard and wrote the tests.
- **How it was checked:** the results were recalculated from the raw files with separate code. {audit_sum['comparison']['passed']} of {audit_sum['comparison']['total']} values match, and the script stops if any differ.
- **One place it was wrong:** with only control customers selected, the store scorecard showed 8 of 16 night stores as profitable. It charged each store its full fixed cost but judged it on a margin carrying only part of that cost. The true answer is {ue_sum['profitable_night_stores']} of {ue_sum['total_night_stores']}. It was corrected and tests were added.

Read the [full report]({REPO_URL}/blob/main/reports/zippto_night_owl_report.pdf), the [CFO memo]({REPO_URL}/blob/main/reports/cfo_memo.md) or the [AI notes]({REPO_URL}/blob/main/reports/ai_judgment.md).
"""
        )


if __name__ == "__main__":
    main()
