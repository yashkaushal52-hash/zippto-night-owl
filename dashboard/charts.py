"""Plotly visualization builders for the Zippto Night Owl executive dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from dashboard.formatting import inr, inr_short, num, p_value

INK = "#0F1B3D"
MUTED_INK = "#5B6785"
GRID = "#E6EAF2"
SURFACE = "#FFFFFF"

# Day and night keep the same colour everywhere (checked for colour-blind separation)
NIGHT_COLOR = "#3B4FD8"
DAY_COLOR = "#0E9FBF"
# Green and red are reserved for profit and loss
PROFIT_GREEN = "#15803D"
LOSS_RED = "#C62828"
COST_GRAY = "#A3AEC4"
NEUTRAL_GRAY = "#8A96B0"

FONT = '"Source Sans", "Source Sans Pro", "Source Sans 3", "Segoe UI", sans-serif'
_GAP = dict(line=dict(color=SURFACE, width=1.5), cornerradius=4)


def _apply_clean_layout(fig: go.Figure, title: str, height: int = 360, legend: bool = False) -> go.Figure:
    fig.update_layout(
        title=dict(
            text=f"<b>{title}</b>",
            font=dict(size=16, color=INK, family=FONT),
            x=0, xref="container", xanchor="left", y=1, yref="container", yanchor="top",
            pad=dict(l=18, t=18),
        ),
        height=height,
        margin=dict(l=18, r=22, t=84 if legend else 62, b=26),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT, size=13, color=MUTED_INK),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None, font=dict(color=INK, size=13)),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=GRID, font=dict(family=FONT, size=13, color=INK)),
        hovermode="closest",
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=GRID, automargin=True, title=dict(font=dict(size=13), standoff=10))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True)
    return fig


def _profit_colors(values) -> list[str]:
    return [PROFIT_GREEN if v >= 0 else LOSS_RED for v in values]


def _zero_line(fig: go.Figure) -> None:
    fig.add_hline(y=0, line_color=NEUTRAL_GRAY, line_width=1)


def _padded_range(low: float, high: float, pad: float = 0.16) -> list[float]:
    """Axis range that always includes zero and leaves room for outside labels."""
    low, high = min(low, 0.0), max(high, 0.0)
    span = (high - low) or 1.0
    return [low - span * pad if low < 0 else 0, high + span * pad if high > 0 else 0]


def _waterfall(steps: list[tuple[str, float, str]], signed: bool = False) -> go.Figure:
    """Waterfall from (label, value, kind); kind is 'start', 'step' or 'total'."""
    running, bases, heights, colors, edges = 0.0, [], [], [], [0.0]
    for _, value, kind in steps:
        if kind == "step":
            bases.append(running)
            heights.append(value)
            running += value
            colors.append(COST_GRAY if value <= 0 else NIGHT_COLOR)
        else:
            running = value
            bases.append(0.0)
            heights.append(value)
            colors.append(NIGHT_COLOR if kind == "start" else _profit_colors([value])[0])
        edges.append(running)
    labels = [s[0] for s in steps]
    text = [inr(s[1], signed=signed) for s in steps]
    fig = go.Figure(
        go.Bar(
            x=labels, y=heights, base=bases, width=0.62,
            marker=dict(color=colors, cornerradius=3),
            text=text, textposition="outside", textfont=dict(color=INK, size=13), cliponaxis=False,
            customdata=[[label.replace("<br>", " "), t] for label, t in zip(labels, text)],
            hovertemplate="%{customdata[0]}: %{customdata[1]}<extra></extra>",
        )
    )
    # Thin connectors show where each step starts
    for i, level in enumerate(edges[1:-1]):
        fig.add_shape(type="line", x0=i + 0.31, x1=i + 0.69, y0=level, y1=level, line=dict(color=NEUTRAL_GRAY, width=1))
    fig.update_yaxes(range=_padded_range(min(edges), max(edges)))
    return fig


def chart_cm_comparison_bar(night_var: float | None, night_off: float | None, day_off: float | None) -> go.Figure:
    """Margin per order; pass None to leave out a segment that has no orders."""
    labels = ["Night, before<br>fixed store cost", "Night, after<br>fixed store cost", "Day"]
    pairs = [(label, v) for label, v in zip(labels, [night_var, night_off, day_off]) if v is not None]
    labels, vals = [p[0] for p in pairs], [p[1] for p in pairs]
    fig = go.Figure(
        go.Bar(
            x=labels, y=vals, width=0.5,
            marker=dict(color=_profit_colors(vals), cornerradius=4),
            text=[inr(v, signed=True) for v in vals],
            textposition="outside", textfont=dict(color=INK, size=14), cliponaxis=False,
            customdata=[[label.replace("<br>", " "), inr(v, signed=True)] for label, v in zip(labels, vals)],
            hovertemplate="%{customdata[0]}: %{customdata[1]} per order<extra></extra>",
        )
    )
    _apply_clean_layout(fig, "Contribution margin per order (₹)", height=350)
    _zero_line(fig)
    fig.update_yaxes(range=_padded_range(min(vals), max(vals)))
    return fig


def chart_weekly_orders_and_share(df: pd.DataFrame) -> go.Figure:
    wk = df.groupby(["week_num", "day_night"], as_index=False)["orders"].sum()
    pivot = wk.pivot(index="week_num", columns="day_night", values="orders").fillna(0).reset_index()
    for col in ("day", "night"):
        if col not in pivot.columns:
            pivot[col] = 0
    fig = go.Figure()
    for col, name, color in [("day", "Day orders", DAY_COLOR), ("night", "Night orders", NIGHT_COLOR)]:
        fig.add_trace(
            go.Bar(
                x=pivot["week_num"], y=pivot[col], name=name, width=0.6,
                marker=dict(color=color, **_GAP),
                hovertemplate=f"Week %{{x}}<br>{name}: %{{y:,.0f}}<extra></extra>",
            )
        )
    _apply_clean_layout(fig, "Delivered orders per week", height=350, legend=True)
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title_text="Week (night delivery launched in week 9)", dtick=1)
    fig.update_yaxes(tickformat="~s")
    return fig


def chart_delivery_time_histogram(hist_df: pd.DataFrame) -> go.Figure:
    agg = hist_df.groupby(["day_night", "delivered_minutes"], as_index=False)["orders"].sum()
    totals = agg.groupby("day_night")["orders"].transform("sum")
    agg["pct"] = 100.0 * agg["orders"] / totals
    fig = go.Figure()
    for dn, name, color in [("day", "Day", DAY_COLOR), ("night", "Night", NIGHT_COLOR)]:
        sub = agg.loc[agg["day_night"] == dn]
        if not sub.empty:
            fig.add_trace(
                go.Bar(
                    x=sub["delivered_minutes"], y=sub["pct"], name=name,
                    marker=dict(color=color, cornerradius=3),
                    hovertemplate=f"{name}<br>%{{x}} min: %{{y:.2f}}% of orders<extra></extra>",
                )
            )
    _apply_clean_layout(fig, "How long deliveries take (% of orders)", height=370, legend=True)
    fig.update_layout(barmode="group", bargap=0.18, bargroupgap=0)
    for minutes, label, side in [(10, "Day promise: 10 min", "top left"), (15, "Night promise: 15 min", "top right")]:
        fig.add_vline(
            x=minutes + 0.5, line_dash="dash", line_color=MUTED_INK, line_width=1.5,
            annotation_text=label, annotation_position=side, annotation_font=dict(color=INK, size=12),
        )
    top = float(agg["pct"].max()) if not agg.empty else 10.0
    fig.update_xaxes(title_text="Delivery time (minutes)", dtick=2)
    fig.update_yaxes(ticksuffix="%", range=[0, top * 1.16])
    return fig


def chart_sla_common_threshold(day_kpis: dict[str, float], night_kpis: dict[str, float]) -> go.Figure:
    cats = ["Own promise<br>(day 10, night 15)", "Within<br>10 minutes", "Within<br>15 minutes"]
    fig = go.Figure()
    for name, k, color in [("Day", day_kpis, DAY_COLOR), ("Night", night_kpis, NIGHT_COLOR)]:
        if not k["orders"]:
            continue
        vals = [k["on_time_pct"], k["le_10_pct"], k["le_15_pct"]]
        fig.add_trace(
            go.Bar(
                x=cats, y=vals, name=name, marker=dict(color=color, **_GAP),
                text=[f"{v:.1f}%" for v in vals], textposition="outside", textfont=dict(color=INK), cliponaxis=False,
                hovertemplate=f"{name}: %{{y:.2f}}%<extra></extra>",
            )
        )
    _apply_clean_layout(fig, "Orders delivered in time (%)", height=370, legend=True)
    fig.update_layout(barmode="group", bargap=0.38)
    fig.update_yaxes(range=[0, 112], ticksuffix="%", tickvals=[0, 25, 50, 75, 100])
    return fig


def chart_unit_economics_waterfall(kpis: dict[str, float], label: str = "Selected Segment", include_fixed_cost: bool = True) -> go.Figure:
    """Per-order waterfall; leave out the shared fixed cost when showing one experiment group."""
    o = kpis["orders"]
    if o == 0:
        return go.Figure()
    nr = kpis["net_revenue"] / o
    rc = -kpis["rider_cost"] / o
    pc = -kpis["packaging_cost"] / o
    fc = -kpis["allocated_night_store_cost"] / o
    steps = [
        ("Net<br>revenue", nr, "start"),
        ("Rider<br>cost", rc, "step"),
        ("Packaging", pc, "step"),
        ("Variable<br>CM", nr + rc + pc, "total"),
    ]
    if include_fixed_cost:
        steps += [("Fixed night<br>store cost", fc, "step"), ("Official<br>CM", nr + rc + pc + fc, "total")]
    fig = _waterfall(steps)
    _apply_clean_layout(fig, f"{label}: from revenue to margin (₹ per order)", height=370)
    _zero_line(fig)
    fig.update_xaxes(tickangle=0)
    return fig


def chart_city_breakeven(city_audit: list[dict], be_ctrl: float, be_blended: float, be_free: float) -> go.Figure:
    cdf = pd.DataFrame(city_audit).sort_values("blended_orders_per_sn", ascending=True)
    fig = go.Figure()
    for col, name, color in [
        ("control_scaled_orders_per_sn", "If everyone paid ₹25 (estimate)", NIGHT_COLOR),
        ("blended_orders_per_sn", "Today's mix (observed)", COST_GRAY),
    ]:
        fig.add_trace(
            go.Bar(
                y=cdf["city"], x=cdf[col], name=name, orientation="h",
                marker=dict(color=color, **_GAP),
                text=[f"{v:.1f}" for v in cdf[col]], textposition="inside", insidetextanchor="end",
                textfont=dict(color=INK if color == COST_GRAY else SURFACE),
                hovertemplate=f"%{{y}}<br>{name}: %{{x:.2f}} orders per store-night<extra></extra>",
            )
        )
    _apply_clean_layout(fig, "Night orders per store vs break-even", height=430, legend=True)
    fig.update_layout(barmode="group", bargap=0.34, margin_t=132)
    fig.update_layout(legend=dict(y=1.17, traceorder="normal"))
    for x, text in [(be_ctrl, f"₹25 fee<br><b>{be_ctrl:.1f}</b>"), (be_blended, f"Today's mix<br><b>{be_blended:.1f}</b>"), (be_free, f"Free delivery<br><b>{be_free:.1f}</b>")]:
        fig.add_vline(x=x, line_dash="dash", line_color=MUTED_INK, line_width=1.5)
        fig.add_annotation(x=x, y=1.0, yref="paper", yanchor="bottom", showarrow=False, text=text, font=dict(color=INK, size=12))
    fig.update_xaxes(range=[0, max(be_free, float(cdf["blended_orders_per_sn"].max())) + 6], title_text="Orders per store per night (dashed lines = break-even)", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=INK, size=14))
    return fig


def chart_store_cm(df: pd.DataFrame) -> go.Figure:
    st = df.groupby(["store_id", "city"], as_index=False).agg(orders=("orders", "sum"), official_cm=("official_cm", "sum"))
    st["cm_per_order"] = st["official_cm"] / st["orders"]
    st = st.sort_values("cm_per_order", ascending=True)
    st["cm_label"] = st["cm_per_order"].map(lambda v: inr(v, signed=True))
    st["total_label"] = st["official_cm"].map(inr_short)
    fig = go.Figure(
        go.Bar(
            x=st["store_id"], y=st["cm_per_order"],
            marker=dict(color=_profit_colors(st["cm_per_order"]), cornerradius=4),
            customdata=st[["city", "orders", "cm_label", "total_label"]],
            hovertemplate="<b>%{x}</b> (%{customdata[0]})<br>CM per order: %{customdata[2]}<br>Orders: %{customdata[1]:,.0f}<br>Total CM: %{customdata[3]}<extra></extra>",
        )
    )
    _apply_clean_layout(fig, "Official CM per Order by Store (₹)", height=370)
    fig.update_layout(bargap=0.42)
    _zero_line(fig)
    fig.update_xaxes(tickangle=-45, tickfont=dict(size=12))
    return fig


def chart_hour_band_cm(bands: pd.DataFrame, title: str = "Margin per order by hour band (₹)") -> go.Figure:
    vals = bands["official_cm_each"]
    labels = [inr(v, signed=True) for v in vals]
    fig = go.Figure(
        go.Bar(
            x=bands["hour_band"], y=vals, width=0.5,
            marker=dict(color=_profit_colors(vals), cornerradius=4),
            text=labels, textposition="outside", textfont=dict(color=INK, size=13), cliponaxis=False,
            customdata=[[label, f"{int(n):,}"] for label, n in zip(labels, bands["orders"])],
            hovertemplate="%{x}<br>%{customdata[0]} per order<br>%{customdata[1]} orders<extra></extra>",
        )
    )
    _apply_clean_layout(fig, title, height=340)
    _zero_line(fig)
    fig.update_xaxes(title_text="Order time (IST)", type="category")
    if len(vals):
        fig.update_yaxes(range=_padded_range(vals.min(), vals.max()))
    return fig


def chart_night_forecast(forecast: dict) -> go.Figure:
    hist, now, fee = forecast["history"], forecast["current_mix"], forecast["all_pay_fee"]
    last = hist[-1]
    ahead = [last["week"], *forecast["weeks"]]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=forecast["weeks"] + forecast["weeks"][::-1],
            y=[now["weekly_high"]] * len(forecast["weeks"]) + [now["weekly_low"]] * len(forecast["weeks"]),
            mode="lines", fill="toself", fillcolor="rgba(59,79,216,0.12)", line=dict(width=0), hoverinfo="skip", name="95% range, today's mix",
        )
    )
    for key, scenario, name, color in [("all_pay_estimate", fee, "Everyone pays ₹25 (estimate)", DAY_COLOR), ("night_orders", now, "Today's mix", NIGHT_COLOR)]:
        fig.add_trace(
            go.Scatter(
                x=[h["week"] for h in hist], y=[h[key] for h in hist], mode="lines+markers", name=name,
                line=dict(color=color, width=2), marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                hovertemplate=f"Week %{{x}}<br>{name}: %{{y:,.0f}} orders<extra></extra>",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=ahead, y=[last[key]] + [scenario["weekly_orders"]] * len(forecast["weeks"]), mode="lines", showlegend=False,
                line=dict(color=color, width=2, dash="dash"),
                hovertemplate=f"Week %{{x}} forecast<br>{name}: %{{y:,.0f}} orders<extra></extra>",
            )
        )
    _apply_clean_layout(fig, "Night orders per week, with a 4-week forecast (dashed)", height=380, legend=True)
    top = max(max(h["night_orders"] for h in hist), now["weekly_high"])
    fig.update_xaxes(title_text="Week", dtick=1)
    fig.update_yaxes(range=[0, top * 1.12], tickformat=",")
    return fig


def chart_weekly_cm(df: pd.DataFrame, title: str = "Official CM per order by week (₹)") -> go.Figure:
    wk = df.groupby(["week_num", "day_night"], as_index=False).agg(orders=("orders", "sum"), official_cm=("official_cm", "sum"))
    wk["cm_per_order"] = wk["official_cm"] / wk["orders"]
    fig = go.Figure()
    for dn, name, color in [("day", "Day", DAY_COLOR), ("night", "Night", NIGHT_COLOR)]:
        sub = wk.loc[wk["day_night"] == dn].sort_values("week_num")
        if not sub.empty:
            labels = [inr(v, signed=True) for v in sub["cm_per_order"]]
            fig.add_trace(
                go.Scatter(
                    x=sub["week_num"], y=sub["cm_per_order"], mode="lines+markers+text", name=name,
                    line=dict(color=color, width=2), marker=dict(size=9, line=dict(color=SURFACE, width=2)),
                    text=[""] * (len(labels) - 1) + labels[-1:], textposition="top center", textfont=dict(color=INK), cliponaxis=False,
                    customdata=labels, hovertemplate=f"Week %{{x}}<br>{name}: %{{customdata}} per order<extra></extra>",
                )
            )
    _apply_clean_layout(fig, title, height=340, legend=True)
    _zero_line(fig)
    if not wk.empty:
        fig.update_yaxes(range=_padded_range(wk["cm_per_order"].min(), wk["cm_per_order"].max()))
    fig.update_xaxes(title_text="Week (night delivery launched in week 9)", dtick=1)
    return fig


def chart_experiment_forest(effects_df: pd.DataFrame) -> go.Figure:
    short_labels = {
        "night_cm_variable": "<b>Night variable CM</b>",
        "night_cm": "Night official CM*",
        "night_net_revenue": "Night net revenue",
        "total_cm_variable": "Night + day variable CM",
        "total_cm": "Night + day official CM*",
    }
    sub = effects_df.loc[effects_df["metric"].isin(short_labels)].copy()
    sub["short"] = sub["metric"].map(short_labels)
    sub = sub.sort_values("abs_diff")
    sub["hover"] = [
        f"{inr(d, signed=True)} per user<br>95% CI: {inr(lo, signed=True)} to {inr(hi, signed=True)}<br>p = {p_value(p)}"
        for d, lo, hi, p in zip(sub["abs_diff"], sub["ci95_low"], sub["ci95_high"], sub["p_value"])
    ]
    colors = [LOSS_RED if p < 0.05 and d < 0 else (PROFIT_GREEN if p < 0.05 else NEUTRAL_GRAY) for p, d in zip(sub["p_value"], sub["abs_diff"])]
    fig = go.Figure(
        go.Scatter(
            x=sub["abs_diff"], y=sub["short"], mode="markers+text",
            marker=dict(size=11, color=colors, line=dict(color=SURFACE, width=2)),
            error_x=dict(
                type="data", symmetric=False,
                array=sub["ci95_high"] - sub["abs_diff"], arrayminus=sub["abs_diff"] - sub["ci95_low"],
                thickness=2, width=5, color=NEUTRAL_GRAY,
            ),
            text=[inr(v) for v in sub["abs_diff"]], textposition="top center", textfont=dict(color=INK), cliponaxis=False,
            customdata=sub["hover"], hovertemplate="%{y}<br>%{customdata}<extra></extra>",
        )
    )
    _apply_clean_layout(fig, "Effect of free delivery (₹ per user, 95% CI)", height=400)
    fig.add_vline(x=0, line_color=MUTED_INK, line_dash="dash", line_width=1.5)
    fig.update_xaxes(title_text="Free delivery minus control", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=INK), range=[-0.5, len(sub) - 0.35])
    return fig


def chart_experiment_cm_bridge(bridge: dict[str, float]) -> go.Figure:
    fig = _waterfall([
        ("Goods<br>margin", bridge["delta_goods_margin_per_user"], "step"),
        ("Delivery<br>fee", bridge["delta_delivery_fee_per_user"], "step"),
        ("Rider<br>cost", bridge["delta_rider_cost_per_user"], "step"),
        ("Pack-<br>aging", bridge["delta_packaging_cost_per_user"], "step"),
        ("Variable<br>CM", bridge["sum_variable_delta_per_user"], "total"),
        ("Fixed<br>cost*", bridge["delta_allocated_night_store_cost_per_user"], "step"),
        ("Official<br>CM*", bridge["sum_official_delta_per_user"], "total"),
    ], signed=True)
    _apply_clean_layout(fig, "Why margin fell: free delivery vs control (₹ per user)", height=400)
    _zero_line(fig)
    fig.update_xaxes(tickangle=0)
    return fig


def chart_weekly_novelty(wk_df: pd.DataFrame) -> go.Figure:
    lift = wk_df["orders_pct_lift"]
    fig = go.Figure(
        go.Bar(
            x=[f"Week {int(w)}" for w in wk_df["week_num"]], y=lift, width=0.5,
            marker=dict(color=NIGHT_COLOR, cornerradius=4),
            text=[f"{num(v, 2 if abs(v) < 0.1 else 1, signed=True)}%" for v in lift],
            textposition="outside", textfont=dict(color=INK, size=13), cliponaxis=False,
            hovertemplate="%{x}: %{y:+.2f}% more night orders per user<extra></extra>",
        )
    )
    _apply_clean_layout(fig, "Extra night orders from free delivery, by week (% vs control)", height=340)
    _zero_line(fig)
    fig.update_yaxes(range=_padded_range(min(float(lift.min()), -2.0), float(lift.max())), ticksuffix="%")
    return fig


def chart_refund_by_city(city_ref: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for dn, name, color in [("day", "Day", DAY_COLOR), ("night", "Night", NIGHT_COLOR)]:
        sub = city_ref.loc[city_ref["day_night"] == dn]
        if not sub.empty:
            fig.add_trace(
                go.Bar(
                    x=sub["city"], y=sub["refunded_gmv"] / 1e5, name=name, marker=dict(color=color, **_GAP),
                    text=[f"{v / 1e5:.2f}" for v in sub["refunded_gmv"]], textposition="outside", textfont=dict(color=INK), cliponaxis=False,
                    customdata=[[inr_short(v), f"{rate:.2f}%"] for v, rate in zip(sub["refunded_gmv"], sub["refund_rate_pct"])],
                    hovertemplate=f"%{{x}}, {name}<br>Refunded GMV: %{{customdata[0]}}<br>Refund rate: %{{customdata[1]}}<extra></extra>",
                )
            )
    _apply_clean_layout(fig, "Refunded GMV by city (₹ lakh)", height=360, legend=True)
    fig.update_layout(barmode="group", bargap=0.38)
    fig.update_yaxes(range=[0, float(city_ref["refunded_gmv"].max() or 1) / 1e5 * 1.18])
    return fig


def chart_refund_attribution_comparison(ref_audit: dict) -> go.Figure:
    cats = ["Night refund rate", "Day refund rate"]
    fig = go.Figure()
    for name, keys, color in [
        ("By original order time (used here)", ("parent_night_refund_pct", "parent_day_refund_pct"), NIGHT_COLOR),
        ("By refund time (incorrect)", ("wrong_night_refund_pct", "wrong_day_refund_pct"), COST_GRAY),
    ]:
        vals = [ref_audit[k] for k in keys]
        fig.add_trace(
            go.Bar(
                x=cats, y=vals, name=name, marker=dict(color=color, **_GAP),
                text=[f"{v:.2f}%" for v in vals], textposition="outside", textfont=dict(color=INK), cliponaxis=False,
                hovertemplate=f"{name}<br>%{{x}}: %{{y:.2f}}%<extra></extra>",
            )
        )
    _apply_clean_layout(fig, "Why the refund time matters (% of GMV)", height=360, legend=True)
    fig.update_layout(barmode="group", bargap=0.45)
    fig.update_yaxes(range=[0, 4.5], ticksuffix="%")
    return fig
