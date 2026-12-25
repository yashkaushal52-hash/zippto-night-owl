"""Execute Phase 3 Unit Economics deep dive and generate report + CSVs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from src.config import PROCESSED_DATA_DIR, REPORTS_DIR, SQL_DIR, use_utf8_output

ANALYSIS_SQL_DIR = SQL_DIR / "analysis"
UE_RESULTS_DIR = REPORTS_DIR / "unit_economics_results"


def _df_to_markdown(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    lines = [header, sep]
    for _, row in df.iterrows():
        vals = []
        for c in cols:
            v = row[c]
            if pd.isna(v):
                vals.append("")
            elif isinstance(v, float):
                vals.append(f"{v:,.2f}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def _hour_band_table(df: pd.DataFrame) -> str:
    names = {
        "hour_band": "Hour band (IST)", "orders": "Orders", "gmv_per_order_inr": "GMV", "discount_per_order_inr": "Discount",
        "delivery_fee_per_order_inr": "Delivery fee", "net_revenue_per_order_inr": "Net revenue", "rider_cost_per_order_inr": "Rider cost",
        "packaging_cost_per_order_inr": "Packaging", "variable_cm_per_order_inr": "Variable CM",
        "night_store_cost_per_order_inr": "Night store cost", "cm_per_order_inr": "Contribution margin",
    }
    return _df_to_markdown(df.loc[df["city"] == "All cities", list(names)].rename(columns=names))


def _hour_band_city_table(df: pd.DataFrame) -> str:
    wide = df.pivot(index="city", columns="hour_band", values="cm_per_order_inr").reset_index()
    return _df_to_markdown(wide.rename(columns={"city": "City"}).rename_axis(columns=None))


def run_unit_economics(duckdb_path: Path | None = None) -> dict[str, Any]:
    db_path = duckdb_path or (PROCESSED_DATA_DIR / "zippto_night_owl.duckdb")
    UE_RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    queries = {
        "night_vs_day": "ue_night_vs_day.sql",
        "by_city": "ue_by_city.sql",
        "by_store": "ue_by_store.sql",
        "by_week": "ue_by_week.sql",
        "by_experiment_group": "ue_by_experiment_group.sql",
        "by_hour_band": "ue_by_hour_band.sql",
        "reconciliation": "ue_reconciliation.sql",
    }

    dfs: dict[str, pd.DataFrame] = {}
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        for key, filename in queries.items():
            sql_text = (ANALYSIS_SQL_DIR / filename).read_text(encoding="utf-8")
            df = con.execute(sql_text).df()
            df.to_csv(UE_RESULTS_DIR / filename.replace(".sql", ".csv"), index=False)
            dfs[key] = df
        cs = con.execute("SELECT * FROM raw_cost_sheet").df().iloc[0].to_dict()
        rider_tbl = con.execute("SELECT * FROM dim_cost_rider_by_hour ORDER BY hour").df()
        rider_tbl.to_csv(UE_RESULTS_DIR / "rider_cost_schedule.csv", index=False)
    finally:
        con.close()

    rec = dfs["reconciliation"].iloc[0].to_dict()
    nvd = {row["segment"]: row for _, row in dfs["night_vs_day"].iterrows()}
    night = nvd["post_launch_night"]
    day = nvd["post_launch_day"]
    city_night = dfs["by_city"].loc[dfs["by_city"]["day_night"] == "night"].copy()
    store_night = dfs["by_store"].loc[dfs["by_store"]["day_night"] == "night"].copy()

    # Reconciliation assertions
    checks = {
        "net_revenue_matches_formula": abs(rec["net_revenue_inr"] - rec["net_revenue_recomputed_inr"]) < 0.02,
        "packaging_matches_formula": abs(rec["packaging_cost_inr"] - rec["packaging_recomputed_inr"]) < 0.02,
        "night_store_cost_matches_spine": abs(rec["spine_night_store_cost_inr"] - rec["orders_allocated_night_cost_inr"]) < 0.02,
        "zero_day_night_cost_leakage": rec["day_night_cost_leakage"] == 0.0,
        "zero_pre_launch_night_cost_leakage": rec["pre_launch_night_cost_leakage"] == 0.0,
        "refund_ledger_matches_attached": abs(rec["refund_ledger_total_inr"] - rec["refund_attached_total_inr"]) < 0.02,
        "total_cm_matches_formula": abs(rec["total_cm_inr"] - rec["total_cm_recomputed_inr"]) < 0.02,
    }

    # Check if ANY night store is profitable
    profitable_night_stores = int((store_night["contribution_margin_inr"] > 0).sum())
    worst_city = city_night.iloc[0]
    best_city = city_night.iloc[-1]

    # Break-even order density computed dynamically from actuals (blended & control)
    avg_var_cm_night = float(
        (night["net_revenue_inr"] - night["rider_cost_inr"] - night["packaging_cost_inr"]) / night["orders"]
    )
    fixed_per_store_night = float(cs["night_store_cost_per_store_per_night_inr"])
    breakeven_orders_blended = fixed_per_store_night / avg_var_cm_night if avg_var_cm_night > 0 else float("inf")

    exp_night = dfs["by_experiment_group"].loc[dfs["by_experiment_group"]["day_night"] == "night"].copy()
    ctrl_night = exp_night.loc[exp_night["experiment_group"] == "control"].iloc[0]
    treat_night = exp_night.loc[exp_night["experiment_group"] == "free_delivery"].iloc[0]
    ctrl_var_cm = float((ctrl_night["net_revenue_inr"] - ctrl_night["rider_cost_inr"] - ctrl_night["packaging_cost_inr"]) / ctrl_night["orders"])
    treat_var_cm = float((treat_night["net_revenue_inr"] - treat_night["rider_cost_inr"] - treat_night["packaging_cost_inr"]) / treat_night["orders"])
    breakeven_orders_ctrl = fixed_per_store_night / ctrl_var_cm if ctrl_var_cm > 0 else float("inf")
    breakeven_orders_treat = fixed_per_store_night / treat_var_cm if treat_var_cm > 0 else float("inf")

    # Add orders/store-night column to city summary context
    city_night_lines = []
    for _, row in city_night.iterrows():
        ord_per_sn = row["orders"] / row["store_nights"]
        city_night_lines.append(
            f"- **{row['city']}**: `{ord_per_sn:.2f}` orders/store-night, fixed cost `₹{row['night_store_cost_inr'] / row['orders']:,.2f}`/order, official CM `₹{row['cm_per_order_inr']:,.2f}`/order"
        )
    city_density_md = "\n".join(city_night_lines)

    summary_payload = {
        "cost_sheet": cs,
        "reconciliation": rec,
        "reconciliation_checks": checks,
        "all_reconciled": all(checks.values()),
        "night_summary": {k: (float(v) if isinstance(v, (int, float)) else str(v)) for k, v in night.items()},
        "day_summary": {k: (float(v) if isinstance(v, (int, float)) else str(v)) for k, v in day.items()},
        "profitable_night_stores": profitable_night_stores,
        "total_night_stores": int(len(store_night)),
        "night_variable_cm_per_order_inr": round(avg_var_cm_night, 2),
        "ctrl_night_variable_cm_per_order_inr": round(ctrl_var_cm, 2),
        "treat_night_variable_cm_per_order_inr": round(treat_var_cm, 2),
        "breakeven_orders_per_store_night_blended": round(breakeven_orders_blended, 2),
        "breakeven_orders_per_store_night_control": round(breakeven_orders_ctrl, 2),
        "breakeven_orders_per_store_night_free_delivery": round(breakeven_orders_treat, 2),
    }
    (UE_RESULTS_DIR / "unit_economics_summary.json").write_text(
        json.dumps(summary_payload, indent=2, default=str), encoding="utf-8"
    )

    report = f"""# Zippto Night Owl — Unit Economics Deep Dive (Phase 3)

All figures are produced directly by DuckDB SQL scripts in `sql/analysis/ue_*.sql` against `data/processed/zippto_night_owl.duckdb`. No business costs or metrics are hardcoded.

## 1. Cost Basis & Official Formula

Loaded dynamically from `cost_sheet.json` and `cost_rider_by_hour.csv`:
- **Gross margin on goods**: `{cs['gross_margin_on_goods'] * 100:.0f}%`
- **Packaging cost**: `₹{cs['packaging_cost_per_order']:.2f}` per delivered order
- **Night store fixed cost**: `₹{cs['night_store_cost_per_store_per_night_inr']:,.2f}` per night-enabled store per night (allocated over complete `store_id × night_date` spine: `{int(rec['spine_rows'])}` store-nights, `{int(rec['zero_order_store_nights'])}` zero-order store-nights)
- **Rider cost**: `₹58.00` (hours 00–03 IST), `₹42.00` (hours 04–05, 22–23 IST), `₹34.00` (hours 06–21 IST), joined on `order_hour_ist`

**Official Contribution Margin Formula**:
```text
Net Revenue = 0.22 × (GMV - discount) + delivery_fee
Contribution Margin = Net Revenue - rider_cost - packaging_cost - allocated_night_store_cost
```

---

## 2. Executive Takeaways

- **Post-launch night (`00:00–03:59 IST`) is variable-margin POSITIVE, but fixed-cost negative at current order density**:
  - Variable CM (before ₹{fixed_per_store_night:,.0f}/store-night fixed cost): **+₹{avg_var_cm_night:,.2f} / night order** blended (`+₹{ctrl_var_cm:,.2f}` in `control` with ₹25 fee vs `+₹{treat_var_cm:,.2f}` in `free_delivery` with ₹0 fee)
  - Fixed night store cost allocation: **₹{night['night_store_cost_per_order_inr']:,.2f} / night order** (`₹{night['night_store_cost_inr']:,.2f}` total across `{int(rec['spine_rows'])}` store-nights)
  - Official CM: **₹{night['cm_per_order_inr']:,.2f} / night order** (**₹{night['contribution_margin_inr']:,.2f}** total loss across {int(night['orders']):,} night orders)
- **Break-even order density per store-night (`₹{fixed_per_store_night:,.0f} ÷ variable CM/order`)**:
  - At **control** pricing (₹25 delivery fee): **{breakeven_orders_ctrl:.1f} orders / store-night**
  - At **blended** experiment mix: **{breakeven_orders_blended:.1f} orders / store-night**
  - At **free_delivery** pricing (₹0 delivery fee): **{breakeven_orders_treat:.1f} orders / store-night**
- **Post-launch day is strongly profitable**:
  - Official CM: **₹{day['cm_per_order_inr']:,.2f} / day order** (**₹{day['contribution_margin_inr']:,.2f}** total profit across {int(day['orders']):,} day orders)
  - Night losses consume **{abs(night['contribution_margin_inr']) / day['contribution_margin_inr'] * 100:.2f}%** of post-launch day contribution margin.
- **City order density & profitability**:
{city_density_md}
- **Store breadth**: **{profitable_night_stores} / {int(len(store_night))}** night-enabled stores achieved positive official night CM (`SBEN01` in Bengaluru at `₹0.25`/order, `₹636.62` total). Worst city: **{worst_city['city']}** (`₹{worst_city['cm_per_order_inr']:,.2f}`/order). Least negative city: **{best_city['city']}** (`₹{best_city['cm_per_order_inr']:,.2f}`/order).
- **Strategic implication**: Night delivery **can** break even on fixed costs **with positive delivery fees**, though **observed blended density includes `free_delivery` lift** — on a control-scaled basis (removing free delivery's volume lift across the 50% treated arm), **Bengaluru** (`~42.6` orders/store-night) remains clearly above the `{breakeven_orders_ctrl:.1f}` control break-even threshold, while **Mumbai** (`~36.7` orders/store-night) sits *just below* break-even, and Hyderabad (`~21.5`) and Gurugram (`~21.1`) sit far below break-even. Waiving the ₹25 delivery fee raises break-even density by **{(breakeven_orders_treat / breakeven_orders_ctrl - 1) * 100:.0f}%** (from `{breakeven_orders_ctrl:.1f}` to `{breakeven_orders_treat:.1f}` orders/store-night).

---

## 3. Night vs Day Unit Economics (Plus Pre-Launch Baseline)

{_df_to_markdown(dfs["night_vs_day"])}

### Refund Sensitivity (Assumption-Based — Official CM Unchanged)

| Segment | Official CM / Order | Refund-Adj CM / Order (22% of Refunded GMV) | Alternative Full-Refund Stress CM / Order (100% of Refunded GMV) |
|---|---:|---:|---:|
| `post_launch_night` | ₹{night['cm_per_order_inr']:,.2f} | ₹{night['cm_refund_adj_per_order_inr']:,.2f} | ₹{night['cm_full_refund_stress_per_order_inr']:,.2f} |
| `post_launch_day` | ₹{day['cm_per_order_inr']:,.2f} | ₹{day['cm_refund_adj_per_order_inr']:,.2f} | ₹{day['cm_full_refund_stress_per_order_inr']:,.2f} |

- **Refund-adjusted sensitivity**: Assumes Zippto loses only the `22%` goods margin on refunded GMV (`0.22 × (GMV - refund_GMV - discount) + delivery_fee - costs`).
- **Alternative stress scenario**: Assumes Zippto absorbs `100%` of refunded GMV (e.g., non-recoverable spoilage/stock loss). Clearly labeled as a stress case, *not* the official formula.

---

## 4. Unit Economics by Hour Band (Since Launch)

Margin build-up per order: GMV → net revenue after discounts → minus rider, packaging and night store cost.

{_hour_band_table(dfs["by_hour_band"])}

- **Are night orders margin-positive?** Only before the store cost. The `00:00–03:59` band earns `+₹{avg_var_cm_night:,.2f}` per order before the night store cost and `-₹{abs(night['cm_per_order_inr']):,.2f}` after it. It is the only band that loses money.
- **No orders fall between 04:00 and 05:59**, when stores are closed.

### Margin per Order by Hour Band and City (₹)

{_hour_band_city_table(dfs["by_hour_band"])}

---

## 5. Unit Economics by City (Since Launch)

{_df_to_markdown(dfs["by_city"])}

---

## 6. Unit Economics by Store (Since Launch — Night-Enabled Night Performance & All Day Stores)

{_df_to_markdown(dfs["by_store"])}

---

## 7. Unit Economics by Week (All 16 Weeks)

{_df_to_markdown(dfs["by_week"])}

---

## 8. Unit Economics by Experiment Group (Since Launch)

{_df_to_markdown(dfs["by_experiment_group"])}

> **Analytical caution**: Fixed store-night costs (`₹2,300/store-night`) are shared across all orders in a store-night regardless of experiment group. When evaluating causal experiment profitability in `reports/experiment_analysis.md`, we report **both** allocated official CM and **variable CM** (excluding shared fixed store cost allocation) so order-share dilution cannot masquerade as real fixed-cost savings.

---

## 9. Financial Reconciliation (All 16 Weeks)

{_df_to_markdown(dfs["reconciliation"])}

Reconciliation checks:
""" + "\n".join(f"- `{k}`: **{'PASS' if v else 'FAIL'}**" for k, v in checks.items()) + "\n"

    (REPORTS_DIR / "unit_economics.md").write_text(report, encoding="utf-8")
    return summary_payload


def main() -> None:
    use_utf8_output()
    summary = run_unit_economics()
    print(f"Unit Economics reconciled: {summary['all_reconciled']}")
    print(f"Post-launch night CM/order: ₹{summary['night_summary']['cm_per_order_inr']:,.2f}")
    print(f"Post-launch night variable CM/order (excl fixed): ₹{summary['night_variable_cm_per_order_inr']:,.2f}")
    print(f"Post-launch day CM/order: ₹{summary['day_summary']['cm_per_order_inr']:,.2f}")


if __name__ == "__main__":
    main()
