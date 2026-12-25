"""Plotly visualization builders for the Zippto Night Owl executive dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# Restrained executive palette
NAVY = "#0F172A"
SLATE = "#475569"
LIGHT_GRID = "#E2E8F0"
DAY_TEAL = "#0D9488"
NIGHT_CORAL = "#DC2626"
CTRL_BLUE = "#2563EB"
TREAT_AMBER = "#D97706"
MUTED_GRAY = "#94A3B8"
POS_GREEN = "#059669"


def _apply_clean_layout(fig: go.Figure, title: str, height: int = 360) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=NAVY), x=0.0, xanchor="left"),
        height=height,
        margin=dict(l=16, r=16, t=48, b=36),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif", size=12, color=NAVY),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1.0, title=None),
        xaxis=dict(showgrid=False, linecolor=LIGHT_GRID),
        yaxis=dict(gridcolor=LIGHT_GRID, zerolinecolor="#CBD5E1"),
        hovermode="x unified",
    )
    return fig


def chart_cm_comparison_bar(night_var: float, night_off: float, day_off: float) -> go.Figure:
    labels = ["Night Variable CM<br>(excl. fixed cost)", "Night Official CM<br>(incl. ₹2,300/store-night)", "Day Official CM<br>(no night fixed cost)"]
    vals = [night_var, night_off, day_off]
    colors = [POS_GREEN if v >= 0 else NIGHT_CORAL for v in vals]
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=vals,
            marker_color=colors,
            text=[f"₹{v:+,.2f}" for v in vals],
            textposition="outside",
            hovertemplate="%{x}: ₹%{y:,.2f}/order<extra></extra>",
        )
    )
    _apply_clean_layout(fig, "Contribution Margin per Order (₹)", height=340)
    fig.update_layout(hovermode="closest")
    fig.add_hline(y=0, line_color=NAVY, line_width=1)
    y_min = min(vals) * 1.35 if min(vals) < 0 else -10
    y_max = max(vals) * 1.25 if max(vals) > 0 else 10
    fig.update_yaxes(range=[y_min, y_max])
    return fig


def chart_weekly_orders_and_share(df: pd.DataFrame) -> go.Figure:
    wk = df.groupby(["week_num", "day_night"], as_index=False)["orders"].sum()
    pivot = wk.pivot(index="week_num", columns="day_night", values="orders").fillna(0).reset_index()
    for col in ("day", "night"):
        if col not in pivot.columns:
            pivot[col] = 0
    fig = go.Figure()
    fig.add_trace(go.Bar(x=pivot["week_num"], y=pivot["day"], name="Day Orders", marker_color=DAY_TEAL))
    fig.add_trace(go.Bar(x=pivot["week_num"], y=pivot["night"], name="Night Orders", marker_color=NIGHT_CORAL))
    fig.update_layout(barmode="stack")
    _apply_clean_layout(fig, "Weekly Delivered Orders — Day vs Night", height=340)
    fig.update_xaxes(title="Week Number (W9 = Launch)", dtick=1)
    fig.update_yaxes(title="Orders")
    return fig


def chart_delivery_time_histogram(hist_df: pd.DataFrame) -> go.Figure:
    agg = hist_df.groupby(["day_night", "delivered_minutes"], as_index=False)["orders"].sum()
    totals = agg.groupby("day_night")["orders"].transform("sum")
    agg["pct"] = 100.0 * agg["orders"] / totals
    fig = go.Figure()
    for dn, name, color in [("day", "Day (10-min SLA)", DAY_TEAL), ("night", "Night (15-min SLA)", NIGHT_CORAL)]:
        sub = agg.loc[agg["day_night"] == dn]
        if not sub.empty:
            fig.add_trace(
                go.Bar(
                    x=sub["delivered_minutes"],
                    y=sub["pct"],
                    name=name,
                    marker_color=color,
                    opacity=0.72,
                    hovertemplate=f"{name}<br>%{{x}} min: %{{y:.2f}}%<extra></extra>",
                )
            )
    fig.update_layout(barmode="overlay")
    _apply_clean_layout(fig, "Actual Delivery Time Distribution (% of Segment Orders)", height=350)
    fig.add_vline(x=10, line_dash="dash", line_color=DAY_TEAL, annotation_text="10m Day SLA", annotation_position="top left")
    fig.add_vline(x=15, line_dash="dash", line_color=NIGHT_CORAL, annotation_text="15m Night SLA", annotation_position="top right")
    fig.update_xaxes(title="Delivered Minutes", dtick=2)
    fig.update_yaxes(title="Share of Orders (%)")
    return fig


def chart_sla_common_threshold(day_kpis: dict[str, float], night_kpis: dict[str, float]) -> go.Figure:
    cats = ["Official SLA<br>(10m day / 15m night)", "Common ≤ 10 min<br>Benchmark", "Common ≤ 15 min<br>Benchmark"]
    day_vals = [day_kpis["on_time_pct"], day_kpis["le_10_pct"], day_kpis["le_15_pct"]]
    night_vals = [night_kpis["on_time_pct"], night_kpis["le_10_pct"], night_kpis["le_15_pct"]]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=cats, y=day_vals, name="Day", marker_color=DAY_TEAL, text=[f"{v:.1f}%" for v in day_vals], textposition="outside"))
    fig.add_trace(go.Bar(x=cats, y=night_vals, name="Night", marker_color=NIGHT_CORAL, text=[f"{v:.1f}%" for v in night_vals], textposition="outside"))
    fig.update_layout(barmode="group")
    _apply_clean_layout(fig, "On-Time Rate: Official vs Common Time Thresholds", height=350)
    fig.update_layout(hovermode="closest")
    fig.update_yaxes(range=[0, 112], title="Orders Delivered Within Threshold (%)")
    return fig


def chart_unit_economics_waterfall(kpis: dict[str, float], label: str = "Selected Segment") -> go.Figure:
    o = kpis["orders"]
    if o == 0:
        return go.Figure()
    nr = kpis["net_revenue"] / o
    rc = -kpis["rider_cost"] / o
    pc = -kpis["packaging_cost"] / o
    fc = -kpis["allocated_night_store_cost"] / o
    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=["absolute", "relative", "relative", "total", "relative", "total"],
            x=["Net Revenue", "Rider Cost", "Packaging", "Variable CM", "Fixed Night Store", "Official CM"],
            y=[nr, rc, pc, 0, fc, 0],
            text=[f"₹{nr:,.2f}", f"₹{rc:,.2f}", f"₹{pc:,.2f}", f"₹{nr+rc+pc:,.2f}", f"₹{fc:,.2f}", f"₹{nr+rc+pc+fc:,.2f}"],
            textposition="outside",
            increasing=dict(marker=dict(color=DAY_TEAL)),
            decreasing=dict(marker=dict(color=NIGHT_CORAL)),
            totals=dict(marker=dict(color=NAVY)),
            connector=dict(line=dict(color=LIGHT_GRID)),
        )
    )
    _apply_clean_layout(fig, f"Per-Order Unit Economics Waterfall — {label} (₹)", height=360)
    fig.update_layout(hovermode="closest")
    low = min(nr + rc + pc + fc, 0) - 25
    high = nr + 30
    fig.update_yaxes(range=[low, high], title="₹ per Order")
    return fig


def chart_city_breakeven(city_audit: list[dict], be_ctrl: float, be_blended: float, be_free: float) -> go.Figure:
    cdf = pd.DataFrame(city_audit).sort_values("blended_orders_per_sn", ascending=True)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=cdf["city"],
            x=cdf["blended_orders_per_sn"],
            name="Observed Blended Density",
            orientation="h",
            marker_color=SLATE,
            text=[f"{v:.1f}" for v in cdf["blended_orders_per_sn"]],
            textposition="outside",
        )
    )
    fig.add_trace(
        go.Bar(
            y=cdf["city"],
            x=cdf["control_scaled_orders_per_sn"],
            name="Control-Scaled Density (no free delivery)",
            orientation="h",
            marker_color=CTRL_BLUE,
            text=[f"{v:.1f}" for v in cdf["control_scaled_orders_per_sn"]],
            textposition="outside",
        )
    )
    fig.add_vline(x=be_ctrl, line_dash="dash", line_color=POS_GREEN, annotation_text=f"Control BE ({be_ctrl:.1f})", annotation_position="top")
    fig.add_vline(x=be_blended, line_dash="dot", line_color=TREAT_AMBER, annotation_text=f"Blended BE ({be_blended:.1f})", annotation_position="bottom right")
    fig.add_vline(x=be_free, line_dash="dash", line_color=NIGHT_CORAL, annotation_text=f"Free-Deliv BE ({be_free:.1f})", annotation_position="top right")
    fig.update_layout(barmode="group")
    _apply_clean_layout(fig, "City Night Density vs Break-Even Thresholds (Orders / Store-Night)", height=360)
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(range=[0, max(be_free + 12, float(cdf["blended_orders_per_sn"].max()) + 12)], title="Orders per Store-Night")
    return fig


def chart_store_cm(df: pd.DataFrame) -> go.Figure:
    st = df.groupby(["store_id", "city"], as_index=False).agg(orders=("orders", "sum"), official_cm=("official_cm", "sum"))
    st["cm_per_order"] = st["official_cm"] / st["orders"]
    st = st.sort_values("cm_per_order", ascending=True)
    colors = [POS_GREEN if v >= 0 else NIGHT_CORAL for v in st["cm_per_order"]]
    fig = go.Figure(
        go.Bar(
            x=st["store_id"],
            y=st["cm_per_order"],
            marker_color=colors,
            customdata=st[["city", "orders", "official_cm"]],
            hovertemplate="<b>%{x}</b> (%{customdata[0]})<br>CM/order: ₹%{y:,.2f}<br>Orders: %{customdata[1]:,.0f}<br>Total CM: ₹%{customdata[2]:,.0f}<extra></extra>",
        )
    )
    _apply_clean_layout(fig, "Official Contribution Margin per Order by Store (₹)", height=380)
    fig.update_layout(hovermode="closest")
    fig.add_hline(y=0, line_color=NAVY, line_width=1)
    fig.update_xaxes(tickangle=-45)
    fig.update_yaxes(title="₹ per Order")
    return fig


def chart_weekly_cm(df: pd.DataFrame) -> go.Figure:
    wk = df.groupby(["week_num", "day_night"], as_index=False).agg(orders=("orders", "sum"), official_cm=("official_cm", "sum"))
    wk["cm_per_order"] = wk["official_cm"] / wk["orders"]
    fig = go.Figure()
    for dn, name, color in [("day", "Day CM/Order", DAY_TEAL), ("night", "Night CM/Order", NIGHT_CORAL)]:
        sub = wk.loc[wk["day_night"] == dn].sort_values("week_num")
        if not sub.empty:
            fig.add_trace(go.Scatter(x=sub["week_num"], y=sub["cm_per_order"], mode="lines+markers", name=name, line=dict(color=color, width=2.5)))
    _apply_clean_layout(fig, "Weekly Official Contribution Margin per Order (₹)", height=340)
    fig.add_hline(y=0, line_color=NAVY, line_width=1, line_dash="dot")
    fig.update_xaxes(title="Week Number (W9 = Launch)", dtick=1)
    fig.update_yaxes(title="₹ per Order")
    return fig


def chart_experiment_forest(effects_df: pd.DataFrame) -> go.Figure:
    focus_metrics = [
        "night_cm_variable",
        "night_cm",
        "night_net_revenue",
        "total_cm_variable",
        "total_cm",
    ]
    sub = effects_df.loc[effects_df["metric"].isin(focus_metrics)].copy()
    short_labels = {
        "night_cm_variable": "Night Variable CM / User (Causal)",
        "night_cm": "Night Official CM / User (Allocated)",
        "night_net_revenue": "Night Net Revenue / User",
        "total_cm_variable": "Total Variable CM / User (N+D)",
        "total_cm": "Total Official CM / User (N+D)",
    }
    sub["short"] = sub["metric"].map(short_labels)
    sub = sub.sort_values("abs_diff")
    colors = [NIGHT_CORAL if p < 0.05 and d < 0 else (POS_GREEN if p < 0.05 else MUTED_GRAY) for p, d in zip(sub["p_value"], sub["abs_diff"])]
    fig = go.Figure(
        go.Scatter(
            x=sub["abs_diff"],
            y=sub["short"],
            mode="markers",
            marker=dict(size=10, color=colors),
            error_x=dict(
                type="data",
                symmetric=False,
                array=sub["ci95_high"] - sub["abs_diff"],
                arrayminus=sub["abs_diff"] - sub["ci95_low"],
                thickness=2,
                color=SLATE,
            ),
            hovertemplate="%{y}<br>Diff: ₹%{x:+.2f}<br>95% CI: [₹%{customdata[0]:+.2f}, ₹%{customdata[1]:+.2f}]<br>p=%{customdata[2]:.3e}<extra></extra>",
            customdata=sub[["ci95_low", "ci95_high", "p_value"]],
        )
    )
    _apply_clean_layout(fig, "Causal Monetary Treatment Effects (₹ / Assigned User, 95% CI)", height=320)
    fig.update_layout(hovermode="closest")
    fig.add_vline(x=0, line_color=NAVY, line_dash="dash", line_width=1)
    fig.update_xaxes(title="Free Delivery minus Control (₹ per Assigned User)")
    return fig


def chart_experiment_cm_bridge(bridge: dict[str, float]) -> go.Figure:
    labels = [
        "Goods Margin<br>(0.22 × ΔNet GMV)",
        "Delivery Fee<br>Subsidy",
        "Incremental<br>Rider Cost",
        "Incremental<br>Packaging",
        "Causal Variable<br>CM Impact",
        "Allocated Fixed<br>Cost Shift*",
        "Official CM<br>Impact",
    ]
    vals = [
        bridge["delta_goods_margin_per_user"],
        bridge["delta_delivery_fee_per_user"],
        bridge["delta_rider_cost_per_user"],
        bridge["delta_packaging_cost_per_user"],
        0,
        bridge["delta_allocated_night_store_cost_per_user"],
        0,
    ]
    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=["relative", "relative", "relative", "relative", "total", "relative", "total"],
            x=labels,
            y=vals,
            text=[
                f"₹{bridge['delta_goods_margin_per_user']:+.2f}",
                f"₹{bridge['delta_delivery_fee_per_user']:+.2f}",
                f"₹{bridge['delta_rider_cost_per_user']:+.2f}",
                f"₹{bridge['delta_packaging_cost_per_user']:+.2f}",
                f"₹{bridge['sum_variable_delta_per_user']:+.2f}",
                f"₹{bridge['delta_allocated_night_store_cost_per_user']:+.2f}",
                f"₹{bridge['sum_official_delta_per_user']:+.2f}",
            ],
            textposition="outside",
            increasing=dict(marker=dict(color=POS_GREEN)),
            decreasing=dict(marker=dict(color=NIGHT_CORAL)),
            totals=dict(marker=dict(color=NAVY)),
            connector=dict(line=dict(color=LIGHT_GRID)),
        )
    )
    _apply_clean_layout(fig, "Night CM Bridge: Free Delivery − Control (₹ / Assigned User)", height=360)
    fig.update_layout(hovermode="closest")
    fig.update_yaxes(range=[-24, 15], title="Δ ₹ per Assigned User")
    return fig


def chart_weekly_novelty(wk_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=[f"W{int(w)}" for w in wk_df["week_num"]],
            y=wk_df["orders_pct_lift"],
            marker_color=[TREAT_AMBER if v > 15 else (CTRL_BLUE if v > 5 else MUTED_GRAY) for v in wk_df["orders_pct_lift"]],
            text=[f"{v:+.1f}%" for v in wk_df["orders_pct_lift"]],
            textposition="outside",
            hovertemplate="%{x}: %{y:+.2f}% lift<extra></extra>",
        )
    )
    _apply_clean_layout(fig, "Weekly Free-Delivery Lift in Night Orders / User (Novelty Decay)", height=340)
    fig.update_layout(hovermode="closest")
    fig.add_hline(y=0, line_color=NAVY, line_width=1)
    fig.update_yaxes(range=[-6, 46], title="% Lift vs Control")
    return fig


def chart_refund_attribution_comparison(ref_audit: dict) -> go.Figure:
    cats = ["Night Refund Rate (%)", "Day Refund Rate (%)"]
    parent_vals = [ref_audit["parent_night_refund_pct"], ref_audit["parent_day_refund_pct"]]
    wrong_vals = [ref_audit["wrong_night_refund_pct"], ref_audit["wrong_day_refund_pct"]]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=cats, y=parent_vals, name="Correct: Parent Order Timestamp", marker_color=DAY_TEAL, text=[f"{v:.2f}%" for v in parent_vals], textposition="outside"))
    fig.add_trace(go.Bar(x=cats, y=wrong_vals, name="Incorrect: Refund Event Timestamp (+6h lag)", marker_color=NIGHT_CORAL, text=[f"{v:.2f}%" for v in wrong_vals], textposition="outside"))
    fig.update_layout(barmode="group")
    _apply_clean_layout(fig, "Impact of Correct Parent-Order Refund Attribution", height=340)
    fig.update_layout(hovermode="closest")
    fig.update_yaxes(range=[0, 4.5], title="Refunded GMV as % of GMV")
    return fig
