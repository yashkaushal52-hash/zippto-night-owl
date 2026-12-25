"""Bonus analyses: day orders of night users, and a 4-week night demand forecast."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from src.config import PROCESSED_DATA_DIR, REPORTS_DIR, SQL_DIR, use_utf8_output

ANALYSIS_SQL_DIR = SQL_DIR / "analysis"
BONUS_RESULTS_DIR = REPORTS_DIR / "bonus_results"
RECENT_WEEKS = 4
HORIZON_WEEKS = 4


def _welch(a: pd.Series, b: pd.Series) -> dict[str, float]:
    """Difference in means (a - b) with a Welch 95% interval."""
    res = stats.ttest_ind(a, b, equal_var=False)
    ci = res.confidence_interval(0.95)
    return {"diff": float(a.mean() - b.mean()), "ci95_low": float(ci.low), "ci95_high": float(ci.high), "p_value": float(res.pvalue)}


def night_user_habit(users: pd.DataFrame) -> dict[str, Any]:
    """Compare day orders of night users and other customers, before and after launch."""
    night = users.loc[users["is_night_user"]]
    other = users.loc[~users["is_night_user"]]

    def group(frame: pd.DataFrame) -> dict[str, float]:
        before, after = float(frame["day_orders_before"].mean()), float(frame["day_orders_after"].mean())
        return {"customers": int(len(frame)), "before": before, "after": after, "change": after - before}

    change = users["day_orders_after"] - users["day_orders_before"]
    return {
        "night_users": group(night),
        "other_customers": group(other),
        "after_launch": _welch(night["day_orders_after"], other["day_orders_after"]),
        "difference_in_change": _welch(change.loc[night.index], change.loc[other.index]),
    }


# --- Forecast ---------------------------------------------------------------

def _mean_recent(y: np.ndarray, steps: int) -> np.ndarray:
    return np.full(steps, y[-RECENT_WEEKS:].mean())


def _last_value(y: np.ndarray, steps: int) -> np.ndarray:
    return np.full(steps, y[-1])


def _linear_trend(y: np.ndarray, steps: int) -> np.ndarray:
    slope, intercept = np.polyfit(np.arange(len(y)), y, 1)
    return intercept + slope * np.arange(len(y), len(y) + steps)


METHODS = {"Average of last 4 weeks": _mean_recent, "Last week repeated": _last_value, "Straight-line trend": _linear_trend}


def backtest(weekly: np.ndarray) -> dict[str, float]:
    """Average % error when each method forecasts the later weeks from the earlier ones."""
    errors: dict[str, list[float]] = {name: [] for name in METHODS}
    for cut in range(RECENT_WEEKS, len(weekly)):
        train, actual = weekly[:cut], weekly[cut:]
        for name, method in METHODS.items():
            errors[name].extend(np.abs(method(train, len(actual)) / actual - 1.0) * 100.0)
    return {name: float(np.mean(e)) for name, e in errors.items()}


def forecast_scenario(orders: np.ndarray, variable_cm: np.ndarray, fixed_cost_per_week: float) -> dict[str, float]:
    """Forecast the next weeks as the average of the last four, with a 95% prediction interval."""
    recent = orders[-RECENT_WEEKS:]
    weekly = float(recent.mean())
    # Student-t interval for one future week, using the spread of the last four weeks
    margin = float(stats.t.ppf(0.975, RECENT_WEEKS - 1) * recent.std(ddof=1) * np.sqrt(1 + 1 / RECENT_WEEKS))
    cm_per_order = float(variable_cm[-RECENT_WEEKS:].sum() / recent.sum())
    return {
        "weekly_orders": weekly,
        "weekly_low": weekly - margin,
        "weekly_high": weekly + margin,
        "variable_cm_per_order": cm_per_order,
        "horizon_orders": weekly * HORIZON_WEEKS,
        "horizon_margin": HORIZON_WEEKS * (weekly * cm_per_order - fixed_cost_per_week),
    }


def run_bonus_analysis(duckdb_path: Path | None = None) -> dict[str, Any]:
    BONUS_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(duckdb_path or PROCESSED_DATA_DIR / "zippto_night_owl.duckdb"), read_only=True)
    try:
        users = con.execute((ANALYSIS_SQL_DIR / "bonus_night_users_day_orders.sql").read_text(encoding="utf-8")).df()
        weekly = con.execute((ANALYSIS_SQL_DIR / "bonus_weekly_night_orders.sql").read_text(encoding="utf-8")).df()
        fixed_total, nights = con.execute("SELECT SUM(night_store_cost_total), COUNT(DISTINCT night_date_ist) FROM clean_night_store_spine").fetchone()
        assigned, control = con.execute("SELECT COUNT(*), COUNT(*) FILTER (WHERE experiment_group = 'control') FROM dim_experiment_assignment").fetchone()
    finally:
        con.close()

    fixed_per_week = float(fixed_total) / nights * 7
    total = weekly.groupby("week_num")[["night_orders", "variable_cm_inr"]].sum()
    paid = weekly.loc[weekly["experiment_group"] == "control"].set_index("week_num")[["night_orders", "variable_cm_inr"]] * (assigned / control)

    habit = night_user_habit(users)
    errors = backtest(total["night_orders"].to_numpy(float))
    first = int(total.index.max()) + 1
    summary = {
        "habit": habit,
        "forecast": {
            "weeks": list(range(first, first + HORIZON_WEEKS)),
            "history": [
                {"week": int(w), "night_orders": int(total.loc[w, "night_orders"]), "all_pay_estimate": float(paid.loc[w, "night_orders"])}
                for w in total.index
            ],
            "backtest_error_pct": errors,
            "current_mix": forecast_scenario(total["night_orders"].to_numpy(float), total["variable_cm_inr"].to_numpy(float), fixed_per_week),
            "all_pay_fee": forecast_scenario(paid["night_orders"].to_numpy(float), paid["variable_cm_inr"].to_numpy(float), fixed_per_week),
            "fixed_cost_per_week": fixed_per_week,
        },
    }
    (BONUS_RESULTS_DIR / "bonus_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    total.reset_index().round(2).to_csv(BONUS_RESULTS_DIR / "bonus_weekly_night_orders.csv", index=False)
    (REPORTS_DIR / "bonus_analysis.md").write_text(render_report(summary), encoding="utf-8")
    return summary


def _lakh(value: float) -> str:
    return f"{'−' if value < 0 else ''}₹{abs(value) / 1e5:.2f} lakh"


def render_report(s: dict[str, Any]) -> str:
    h, f = s["habit"], s["forecast"]
    n, o, diff, change = h["night_users"], h["other_customers"], h["after_launch"], h["difference_in_change"]
    now, fee = f["current_mix"], f["all_pay_fee"]
    more = diff["p_value"] < 0.05 and diff["diff"] > 0
    errors = "\n".join(f"| {name} | {err:.1f}% |" for name, err in sorted(f["backtest_error_pct"].items(), key=lambda kv: kv[1]))
    history = "\n".join(f"| {r['week']} | {r['night_orders']:,} | {r['all_pay_estimate']:,.0f} |" for r in f["history"])
    weeks = f"{f['weeks'][0]}–{f['weeks'][-1]}"
    return f"""# Bonus Analysis

Produced by `src/bonus_analysis.py` from `sql/analysis/bonus_night_users_day_orders.sql` and `sql/analysis/bonus_weekly_night_orders.sql`.

## 1. Do night users order more during the day too?

**{'Yes.' if more else 'No.'}** Since launch, night users placed {n['after']:.3f} day orders each and other customers placed {o['after']:.3f}. The difference is {diff['diff']:+.3f} (95% CI {diff['ci95_low']:+.3f} to {diff['ci95_high']:+.3f}, p = {diff['p_value']:.3f}).

| Average day orders per customer | Customers | 8 weeks before launch | 8 weeks after launch | Change |
|---|---:|---:|---:|---:|
| Night users (1+ night order) | {n['customers']:,} | {n['before']:.3f} | {n['after']:.3f} | {n['change']:+.3f} |
| Other customers | {o['customers']:,} | {o['before']:.3f} | {o['after']:.3f} | {o['change']:+.3f} |

Night users' day orders changed by {change['diff']:+.3f} compared with other customers (95% CI {change['ci95_low']:+.3f} to {change['ci95_high']:+.3f}, p = {change['p_value']:.3f}). The data gives no clear sign that night ordering builds a daytime habit, or that it takes orders away from the day.

**Caution:** customers chose to order at night, so this comparison shows a pattern, not cause and effect.

## 2. Night demand for the next 4 weeks (weeks {weeks})

| Scenario | Orders per week | 95% range for one week | Orders in 4 weeks | Margin after store cost, 4 weeks |
|---|---:|---:|---:|---:|
| Today's mix (half get free delivery) | {now['weekly_orders']:,.0f} | {now['weekly_low']:,.0f}–{now['weekly_high']:,.0f} | {now['horizon_orders']:,.0f} | {_lakh(now['horizon_margin'])} |
| Everyone pays ₹25 (estimate) | {fee['weekly_orders']:,.0f} | {fee['weekly_low']:,.0f}–{fee['weekly_high']:,.0f} | {fee['horizon_orders']:,.0f} | {_lakh(fee['horizon_margin'])} |

Charging everyone gives up few orders, because the free-delivery lift has already faded. It cuts the expected loss, but night delivery as a whole still loses money. That is why the memo also recommends fixing the low-volume cities.

### Method

The forecast is the average of the last {RECENT_WEEKS} weeks. The "everyone pays" case scales the control group up to all customers. I compared three simple methods by forecasting later weeks from earlier ones:

| Method | Average error |
|---|---:|
{errors}

Repeating last week scored best, partly because the early tests include the launch surge. I kept the four-week average because a single week is noisy, especially when the control group is scaled up. The choice matters little: last week had {f['history'][-1]['night_orders']:,} orders, {abs(f['history'][-1]['night_orders'] / now['weekly_orders'] - 1) * 100:.1f}% away from the average.

### Weekly history

| Week | Night orders | If everyone paid ₹25 (estimate) |
|---|---:|---:|
{history}

**Caution:** there are only 8 weeks of night data. The forecast cannot account for festivals, new stores, price changes or longer-term growth, and the range assumes the next weeks behave like the last four.
"""


def main() -> None:
    use_utf8_output()
    s = run_bonus_analysis()
    h, f = s["habit"], s["forecast"]
    print(f"Day orders since launch: night users {h['night_users']['after']:.3f}, others {h['other_customers']['after']:.3f} (p = {h['after_launch']['p_value']:.3f})")
    print(f"Forecast per week: today's mix {f['current_mix']['weekly_orders']:,.0f}, everyone pays {f['all_pay_fee']['weekly_orders']:,.0f}")
    print({k: round(v, 2) for k, v in f["backtest_error_pct"].items()})


if __name__ == "__main__":
    main()
