"""Independent Phase 3 analytical audit — recomputes all metrics directly from RAW files.

Does NOT import cleaning, refunds, economics, business_questions, unit_economics,
or experiment_analysis modules, ensuring zero circular verification.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from src.config import PROCESSED_DATA_DIR, REPORTS_DIR, resolve_raw_data_dir

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "mum": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "ggn": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def _load_clean_from_raw(raw_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    raw_orders = pd.read_csv(raw_dir / "orders.csv", dtype={"order_id": str, "customer_id": str, "store_id": str, "city": str, "created_at": str, "source_system": str, "status": str, "promo_code": str})
    raw_stores = pd.read_csv(raw_dir / "stores.csv")
    raw_exp = pd.read_csv(raw_dir / "experiment_assignment.csv")
    raw_rider = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
    cost_sheet = json.loads((raw_dir / "cost_sheet.json").read_text(encoding="utf-8"))

    df = raw_orders.copy()
    df["city_raw"] = df["city"]
    df["city_clean"] = df["city"].str.strip().str.lower().map(CITY_MAP)
    assert df["city_clean"].notna().all(), "Unknown city in raw_orders"

    # Independent IST conversion
    ist_ts = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    utc_mask = df["source_system"] == "legacy_pos"
    app_mask = df["source_system"] == "app"
    ist_ts.loc[utc_mask] = pd.to_datetime(df.loc[utc_mask, "created_at"], utc=True).dt.tz_convert(None) + pd.Timedelta(hours=5, minutes=30)
    ist_ts.loc[app_mask] = pd.to_datetime(df.loc[app_mask, "created_at"], format="%Y-%m-%d %H:%M:%S")
    df["ts_ist"] = ist_ts
    df["date_ist"] = df["ts_ist"].dt.normalize()
    df["hour_ist"] = df["ts_ist"].dt.hour
    df["is_night"] = (df["hour_ist"] >= 0) & (df["hour_ist"] < 4)
    df["is_post"] = df["ts_ist"] >= pd.Timestamp("2026-09-28 00:00:00")
    df["is_utc"] = utc_mask

    # Independent dedup on order_id, counting any duplicates whose business values disagree
    df["promo_norm"] = df["promo_code"].fillna("").str.strip()
    canonical = [
        "customer_id", "store_id", "rider_id", "city_clean", "ts_ist", "status", "gmv", "discount", "delivery_fee",
        "promo_norm", "promised_minutes", "delivered_minutes", "is_test",
    ]
    repeated = df.loc[df.duplicated("order_id", keep=False)]
    dup_conflicts = int((repeated.groupby("order_id")[canonical].nunique(dropna=False) > 1).any(axis=1).sum())
    exact_dups = int(df.duplicated(subset=[c for c in raw_orders.columns], keep="first").sum())
    dedup = df.drop_duplicates(subset=["order_id"], keep="first").copy()
    dups_removed = len(df) - len(dedup)

    # Non-test separation
    nontest = dedup.loc[~dedup["is_test"].astype(bool)].copy()
    deliv = nontest.loc[nontest["status"] == "DELIVERED"].copy()
    refs = nontest.loc[nontest["status"] == "REFUNDED"].copy()

    # Link refunds via -R to parent order
    refs["parent_id"] = refs["order_id"].str[:-2]
    refs["ref_abs"] = refs["gmv"].abs()
    ref_agg = refs.groupby("parent_id", as_index=False)["ref_abs"].sum().rename(columns={"parent_id": "order_id"})

    deliv = deliv.merge(ref_agg, on="order_id", how="left")
    deliv["ref_abs"] = deliv["ref_abs"].fillna(0.0)
    deliv = deliv.merge(raw_stores[["store_id", "night_enabled"]], on="store_id", how="left")
    deliv = deliv.merge(raw_exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    deliv = deliv.merge(raw_rider.rename(columns={"hour": "hour_ist", "rider_cost_per_order": "rider_cost"}), on="hour_ist", how="left")

    # Independent cost calculation
    gm = float(cost_sheet["gross_margin_on_goods"])
    pkg = float(cost_sheet["packaging_cost_per_order"])
    fixed = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    deliv["pkg_cost"] = pkg
    deliv["net_rev"] = gm * (deliv["gmv"] - deliv["discount"]) + deliv["delivery_fee"]
    deliv["var_cm"] = deliv["net_rev"] - deliv["rider_cost"] - deliv["pkg_cost"]

    # Complete store x night spine
    ne_stores = raw_stores.loc[raw_stores["night_enabled"].astype(bool), ["store_id", "city"]]
    night_dates = pd.DataFrame({"date_ist": pd.date_range("2026-09-28", "2026-11-22", freq="D")})
    spine = ne_stores.merge(night_dates, how="cross")
    sn_cnt = deliv.loc[deliv["is_post"] & deliv["is_night"]].groupby(["store_id", "date_ist"], as_index=False)["order_id"].count().rename(columns={"order_id": "n_ord"})
    spine = spine.merge(sn_cnt, on=["store_id", "date_ist"], how="left")
    spine["n_ord"] = spine["n_ord"].fillna(0).astype(int)
    spine["fixed_total"] = fixed
    spine["fixed_per_ord"] = np.where(spine["n_ord"] > 0, fixed / spine["n_ord"], 0.0)

    deliv = deliv.merge(spine[["store_id", "date_ist", "fixed_per_ord"]], on=["store_id", "date_ist"], how="left")
    deliv["alloc_fixed"] = np.where(deliv["is_post"] & deliv["is_night"], deliv["fixed_per_ord"].fillna(0.0), 0.0)
    deliv["official_cm"] = deliv["var_cm"] - deliv["alloc_fixed"]

    meta = {
        "raw_rows": len(raw_orders),
        "exact_dups": exact_dups,
        "dups_removed": dups_removed,
        "dup_conflicts": dup_conflicts,
        "raw_utc_rows": int(utc_mask.sum()),
        "cost_sheet": cost_sheet,
        "spine": spine,
        "refs_raw_clean": refs,
    }
    return deliv, refs, raw_exp, raw_stores, raw_orders, meta


def _indep_two_prop(x1: int, n1: int, x2: int, n2: int) -> dict[str, float]:
    p1, p2 = x1 / n1, x2 / n2
    diff = p1 - p2
    pp = (x1 + x2) / (n1 + n2)
    se_p = np.sqrt(pp * (1 - pp) * (1 / n1 + 1 / n2))
    z = diff / se_p
    pval = float(2 * (1 - stats.norm.cdf(abs(z))))
    se_u = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    return {"diff": diff, "ci_lo": diff - 1.959964 * se_u, "ci_hi": diff + 1.959964 * se_u, "p": pval}


def _indep_boot_welch(t: np.ndarray, c: np.ndarray, seed: int = 2026, n_boot: int = 4000) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    nt, nc = len(t), len(c)
    diffs = np.empty(n_boot)
    for i in range(0, n_boot, 200):
        m = min(200, n_boot - i)
        diffs[i : i + m] = t[rng.integers(0, nt, (m, nt))].mean(1) - c[rng.integers(0, nc, (m, nc))].mean(1)
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    tr = stats.ttest_ind(t, c, equal_var=False)
    return {"c": float(c.mean()), "t": float(t.mean()), "diff": float(t.mean() - c.mean()), "ci_lo": float(lo), "ci_hi": float(hi), "p": float(tr.pvalue)}


def compare_with_saved(payload: dict[str, Any], bq: dict[str, Any], ue: dict[str, Any], exp: dict[str, Any]) -> list[dict[str, Any]]:
    """Compare independent results with the saved Phase 3 outputs, one row per value."""
    rows = {k: v["rows"] for k, v in bq["questions"].items()}
    q, be, cm = payload["q_check"], payload["breakeven"], payload["cm_reconciliation"]
    checks: list[dict[str, Any]] = []

    def check(name: str, independent: Any, saved: Any, tolerance: float = 0.0) -> None:
        if isinstance(independent, str):
            passed = independent == saved
        else:
            passed = abs(float(independent) - float(saved)) <= tolerance
        checks.append({"name": name, "independent": independent, "saved": saved, "tolerance": tolerance, "passed": bool(passed)})

    def by_segment(question: str, column: str) -> dict[str, float]:
        return {r["day_night"]: r[column] for r in rows[question]}

    def grand_total(question: str, column: str) -> int:
        return next(r[column] for r in rows[question] if r["status"] is None and r["is_test"] is None)

    check("Q1 delivered orders", q["Q1_delivered"], rows["q01"][0]["delivered_orders"])
    for r in rows["q02"]:
        check(f"Q2 net GMV {r['city']}", q["Q2_city_net_gmv"][r["city"]], r["net_gmv_inr"], 0.01)
    check("Q3 night share", q["Q3_night_share_pct"], rows["q03"][0]["night_order_share_pct"], 0.0001)
    for seg in ("night", "day"):
        check(f"Q4 order value {seg}", q[f"Q4_aov_{seg}"], by_segment("q04", "aov_gmv_inr")[seg], 0.01)
        check(f"Q5 on time {seg}", q[f"Q5_ontime_{seg}_pct"], by_segment("q05", "on_time_pct")[seg], 0.0001)
        check(f"Q6 CM per order {seg}", q[f"Q6_cm_{seg}"], by_segment("q06", "contribution_margin_per_order_inr")[seg], 0.01)
        check(f"Q9 refund rate {seg}", q[f"Q9_refund_pct_{seg}"], by_segment("q09", "refund_gmv_rate_pct")[seg], 0.0001)
    check("Q7 worst city", q["Q7_worst_city"], rows["q07"][0]["city"])
    check("Q7 worst city CM", q["Q7_worst_city_cm"], rows["q07"][0]["contribution_margin_per_night_order_inr"], 0.01)
    check("Q8 repeat rate", q["Q8_repeat_rate_pct"], rows["q08"][0]["night_repeat_rate_pct"], 0.0001)
    check("Q10 duplicates removed", q["Q10_dups_removed"], grand_total("q10", "duplicate_rows_removed"))
    check("Q10 conflicting duplicates", q["Q10_dup_conflicts"], 0)
    check("Q11 UTC rows", q["Q11_raw_utc"], grand_total("q11", "raw_utc_rows"))
    arms = {r["experiment_group"]: r for r in rows["q12"]}
    check("Q12 control orders per user", q["Q12_ctrl_rate"], arms["control"]["night_orders_per_assigned_user"], 1e-6)
    check("Q12 free delivery orders per user", q["Q12_treat_rate"], arms["free_delivery"]["night_orders_per_assigned_user"], 1e-6)
    check("Q12 lift", q["Q12_lift_pct"], arms["free_delivery"]["pct_lift_vs_control"], 0.0001)

    for arm in ("control", "blended", "free_delivery"):
        check(f"Break-even {arm}", be[f"be_{arm}"], ue[f"breakeven_orders_per_store_night_{arm}"], 0.01)
    check("Fixed night store cost", cm["all_16w_fixed_night"], ue["reconciliation"]["spine_night_store_cost_inr"], 0.01)
    check("Total CM, 16 weeks", cm["all_16w_official_cm"], ue["reconciliation"]["total_cm_inr"], 0.05)
    check("Total refunds", cm["total_refunds_inr"], ue["reconciliation"]["refund_ledger_total_inr"], 0.05)

    saved_effects = {e["metric"]: e for e in exp["effects"]}
    for mine, theirs in (
        ("converted_night", "converted_night"), ("night_orders", "night_orders"), ("day_orders", "day_orders"),
        ("night_var_cm", "night_cm_variable"), ("night_off_cm", "night_cm"), ("total_var_cm", "total_cm_variable"), ("night_aov", "night_aov"),
    ):
        ours, saved = payload["indep_effects"][mine], saved_effects[theirs]
        check(f"Effect {theirs}", ours["diff"], saved["abs_diff"], 1e-6)
        # Bootstrap intervals use different seeds, so allow 5% of the interval's width
        width = saved["ci95_high"] - saved["ci95_low"]
        check(f"Effect {theirs} CI low", ours["ci_lo"], saved["ci95_low"], 0.05 * width)
        check(f"Effect {theirs} CI high", ours["ci_hi"], saved["ci95_high"], 0.05 * width)
    return checks


def _indep_order_value(t: pd.DataFrame, c: pd.DataFrame, seed: int = 2026, n_boot: int = 4000) -> dict[str, float]:
    """Average order value per group, resampling whole customers."""
    rng = np.random.default_rng(seed)
    values, boots = [], []
    for frame in (t, c):
        gmv, orders = frame["night_gmv"].to_numpy(float), frame["night_orders"].to_numpy(float)
        values.append(gmv.sum() / orders.sum())
        weights = [np.bincount(rng.integers(0, len(gmv), len(gmv)), minlength=len(gmv)) for _ in range(n_boot)]
        boots.append(np.array([(w @ gmv) / (w @ orders) for w in weights]))
    lo, hi = np.percentile(boots[0] - boots[1], [2.5, 97.5])
    return {"c": float(values[1]), "t": float(values[0]), "diff": float(values[0] - values[1]), "ci_lo": float(lo), "ci_hi": float(hi)}


def main() -> None:
    raw_dir = resolve_raw_data_dir()
    deliv, refs, raw_exp, raw_stores, raw_orders, meta = _load_clean_from_raw(raw_dir)
    spine = meta["spine"]
    post = deliv.loc[deliv["is_post"]].copy()
    post_night = post.loc[post["is_night"]].copy()
    post_day = post.loc[~post["is_night"]].copy()

    # Load Phase 3 saved outputs for comparison
    bq_answers = json.loads((REPORTS_DIR / "business_question_results" / "all_answers.json").read_text(encoding="utf-8"))
    ue_sum = json.loads((REPORTS_DIR / "unit_economics_results" / "unit_economics_summary.json").read_text(encoding="utf-8"))
    exp_sum = json.loads((REPORTS_DIR / "experiment_results" / "experiment_summary.json").read_text(encoding="utf-8"))

    # --- 1. Q5 SLA DEEP AUDIT ---
    sla = {}
    for label, sub in [("night", post_night), ("day", post_day)]:
        sla[label] = {
            "orders": int(len(sub)),
            "promised_unique": sorted(sub["promised_minutes"].unique().tolist()),
            "on_time_lte_pct": round(float((sub["delivered_minutes"] <= sub["promised_minutes"]).mean() * 100), 4),
            "strictly_lt_pct": round(float((sub["delivered_minutes"] < sub["promised_minutes"]).mean() * 100), 4),
            "exact_eq_count": int((sub["delivered_minutes"] == sub["promised_minutes"]).sum()),
            "mean_delivered_min": round(float(sub["delivered_minutes"].mean()), 4),
            "median_delivered_min": round(float(sub["delivered_minutes"].median()), 4),
            "p90_delivered_min": round(float(sub["delivered_minutes"].quantile(0.90)), 4),
            "pct_delivered_le_10_min": round(float((sub["delivered_minutes"] <= 10).mean() * 100), 4),
            "pct_delivered_le_15_min": round(float((sub["delivered_minutes"] <= 15).mean() * 100), 4),
        }

    # --- 2. BREAK-EVEN ECONOMICS & CITY/STORE DENSITY ---
    fixed_cost = float(meta["cost_sheet"]["night_store_cost_per_store_per_night_inr"])
    var_cm_blended = float(post_night["var_cm"].mean())
    var_cm_ctrl = float(post_night.loc[post_night["experiment_group"] == "control", "var_cm"].mean())
    var_cm_treat = float(post_night.loc[post_night["experiment_group"] == "free_delivery", "var_cm"].mean())

    be = {
        "fixed_store_nights": int(len(spine)),
        "zero_order_store_nights": int((spine["n_ord"] == 0).sum()),
        "total_fixed_cost_inr": round(float(spine["fixed_total"].sum()), 2),
        "var_cm_blended": round(var_cm_blended, 4),
        "var_cm_control": round(var_cm_ctrl, 4),
        "var_cm_free_delivery": round(var_cm_treat, 4),
        "be_blended": round(fixed_cost / var_cm_blended, 2),
        "be_control": round(fixed_cost / var_cm_ctrl, 2),
        "be_free_delivery": round(fixed_cost / var_cm_treat, 2),
    }

    # Check city density: blended vs control-annualized (if ALL 42k users were on control ₹25 pricing!)
    city_audit = []
    for city, sub in post_night.groupby("city_clean"):
        sn = int(len(spine.loc[spine["city"] == city]))
        ctrl_sub = sub.loc[sub["experiment_group"] == "control"]
        # Scale control orders by (total users in city / control users in city) to estimate counterfactual no-free-delivery density!
        # Load customer counts by city
        tot_u = int(raw_exp.merge(pd.read_csv(raw_dir / "customers.csv")[["customer_id", "city"]], on="customer_id").query("city == @city").shape[0])
        ctrl_u = int(raw_exp.merge(pd.read_csv(raw_dir / "customers.csv")[["customer_id", "city"]], on="customer_id").query("city == @city and experiment_group == 'control'").shape[0])
        ctrl_scaled_orders_per_sn = (len(ctrl_sub) * (tot_u / ctrl_u)) / sn
        city_audit.append({
            "city": city,
            "store_nights": sn,
            "blended_orders": int(len(sub)),
            "blended_orders_per_sn": round(len(sub) / sn, 2),
            "control_scaled_orders_per_sn": round(ctrl_scaled_orders_per_sn, 2),
            "blended_fixed_per_order": round(sn * fixed_cost / len(sub), 2),
            "blended_cm_per_order": round(float((sub["var_cm"].sum() - sn * fixed_cost) / len(sub)), 2),
            "control_scaled_cm_per_order_est": round(float(ctrl_sub["var_cm"].mean() - (fixed_cost / ctrl_scaled_orders_per_sn)), 2),
        })

    # --- 3. EXPERIMENT STATS, WEEKLY, & PRE-LAUNCH IMBALANCE SENSITIVITY ---
    # Fast vectorized merge across all 42,000 assigned users (zero-order users included)
    pn_agg = post_night.groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_net_rev=("net_rev", "sum"),
        night_var_cm=("var_cm", "sum"),
        night_off_cm=("official_cm", "sum"),
        night_fee=("delivery_fee", "sum"),
    )
    pt_agg = post.groupby("customer_id", as_index=False).agg(
        total_orders=("order_id", "count"),
        total_var_cm=("var_cm", "sum"),
        total_off_cm=("official_cm", "sum"),
    )
    pre_agg = deliv.loc[~deliv["is_post"]].groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
    )
    exp_u = raw_exp.merge(pn_agg, on="customer_id", how="left").merge(pt_agg, on="customer_id", how="left").merge(pre_agg, on="customer_id", how="left")
    for col in ("night_orders", "night_gmv", "night_net_rev", "night_var_cm", "night_off_cm", "night_fee", "total_orders", "total_var_cm", "total_off_cm", "pre_orders", "pre_gmv"):
        exp_u[col] = exp_u[col].fillna(0.0)
    exp_u["day_orders"] = exp_u["total_orders"] - exp_u["night_orders"]
    exp_u["conv_night"] = (exp_u["night_orders"] >= 1).astype(int)
    exp_u["pre_active"] = (exp_u["pre_orders"] >= 1).astype(int)
    exp_u["treat"] = (exp_u["experiment_group"] == "free_delivery").astype(int)

    t_u = exp_u.loc[exp_u["treat"] == 1]
    c_u = exp_u.loc[exp_u["treat"] == 0]

    # Re-run independent CIs & p-values (seed=2026, B=4000)
    indep_effects = {
        "converted_night": _indep_two_prop(int(t_u["conv_night"].sum()), len(t_u), int(c_u["conv_night"].sum()), len(c_u)),
        "night_orders": _indep_boot_welch(t_u["night_orders"].to_numpy(), c_u["night_orders"].to_numpy()),
        "day_orders": _indep_boot_welch(t_u["day_orders"].to_numpy(), c_u["day_orders"].to_numpy()),
        "night_var_cm": _indep_boot_welch(t_u["night_var_cm"].to_numpy(), c_u["night_var_cm"].to_numpy()),
        "night_off_cm": _indep_boot_welch(t_u["night_off_cm"].to_numpy(), c_u["night_off_cm"].to_numpy()),
        "total_var_cm": _indep_boot_welch(t_u["total_var_cm"].to_numpy(), c_u["total_var_cm"].to_numpy()),
        "night_aov": _indep_order_value(t_u.loc[t_u["night_orders"] > 0], c_u.loc[c_u["night_orders"] > 0]),
    }

    # Pre-launch active-rate imbalance sensitivity:
    # Check stratified difference within pre_active=1 and pre_active=0 separately, + weighted average + OLS (via correlation/residual)
    strat_checks = {}
    for flag in (0, 1):
        sub_t = t_u.loc[t_u["pre_active"] == flag]
        sub_c = c_u.loc[c_u["pre_active"] == flag]
        strat_checks[f"pre_active_{flag}"] = {
            "n_ctrl": int(len(sub_c)),
            "n_treat": int(len(sub_t)),
            "night_orders_ctrl": round(float(sub_c["night_orders"].mean()), 6),
            "night_orders_treat": round(float(sub_t["night_orders"].mean()), 6),
            "night_orders_diff": round(float(sub_t["night_orders"].mean() - sub_c["night_orders"].mean()), 6),
            "night_var_cm_diff": round(float(sub_t["night_var_cm"].mean() - sub_c["night_var_cm"].mean()), 4),
            "night_orders_p": round(float(stats.ttest_ind(sub_t["night_orders"], sub_c["night_orders"], equal_var=False).pvalue), 6),
            "night_var_cm_p": round(float(stats.ttest_ind(sub_t["night_var_cm"], sub_c["night_var_cm"], equal_var=False).pvalue), 6),
        }
    # Direct post-stratified ATE weighting by overall population share of pre_active
    w1 = float(exp_u["pre_active"].mean())
    w0 = 1.0 - w1
    strat_ate_no = w0 * strat_checks["pre_active_0"]["night_orders_diff"] + w1 * strat_checks["pre_active_1"]["night_orders_diff"]
    strat_ate_vcm = w0 * strat_checks["pre_active_0"]["night_var_cm_diff"] + w1 * strat_checks["pre_active_1"]["night_var_cm_diff"]

    # Also check correlation between pre_active and night_orders in control (confounding potential!)
    # AND linear regression trend on weekly lift (W9 -> W16) + Week 16 Welch t-test!
    post_night["week_num"] = 1 + ((post_night["date_ist"] - pd.Timestamp("2026-08-03")).dt.days // 7)
    wk_stats = []
    for wk in range(9, 17):
        wn = post_night.loc[post_night["week_num"] == wk].groupby("customer_id", as_index=False)["order_id"].count().rename(columns={"order_id": "wk_ord"})
        wu = raw_exp.merge(wn, on="customer_id", how="left")
        wu["wk_ord"] = wu["wk_ord"].fillna(0.0)
        wt = wu.loc[wu["experiment_group"] == "free_delivery", "wk_ord"].to_numpy()
        wc = wu.loc[wu["experiment_group"] == "control", "wk_ord"].to_numpy()
        tr = stats.ttest_ind(wt, wc, equal_var=False)
        wk_stats.append({
            "week": wk,
            "ctrl": round(float(wc.mean()), 6),
            "treat": round(float(wt.mean()), 6),
            "lift_pct": round(float((wt.mean() / wc.mean() - 1) * 100), 2),
            "p_value": round(float(tr.pvalue), 6),
        })
    wk_x = np.array([w["week"] for w in wk_stats], dtype=float)
    wk_y = np.array([w["lift_pct"] for w in wk_stats], dtype=float)
    lr = stats.linregress(wk_x, wk_y)

    # --- 4. REFUND ATTRIBUTION AUDIT ---
    # Compare parent-attributed refund rates vs WRONG refund-event-timestamp attribution
    refs_wrong_post_night = refs.loc[(refs["ts_ist"] >= pd.Timestamp("2026-09-28")) & (refs["is_night"])]["ref_abs"].sum()
    refs_wrong_post_day = refs.loc[(refs["ts_ist"] >= pd.Timestamp("2026-09-28")) & (~refs["is_night"])]["ref_abs"].sum()
    refs_right_post_night = float(post_night["ref_abs"].sum())
    refs_right_post_day = float(post_day["ref_abs"].sum())
    ref_audit = {
        "parent_attributed_night_inr": round(refs_right_post_night, 2),
        "parent_attributed_day_inr": round(refs_right_post_day, 2),
        "wrong_event_ts_night_inr": round(float(refs_wrong_post_night), 2),
        "wrong_event_ts_day_inr": round(float(refs_wrong_post_day), 2),
        "parent_night_refund_pct": round(refs_right_post_night / float(post_night["gmv"].sum()) * 100, 4),
        "wrong_night_refund_pct": round(float(refs_wrong_post_night) / float(post_night["gmv"].sum()) * 100, 4),
        "parent_day_refund_pct": round(refs_right_post_day / float(post_day["gmv"].sum()) * 100, 4),
        "wrong_day_refund_pct": round(float(refs_wrong_post_day) / float(post_day["gmv"].sum()) * 100, 4),
        "dup_parent_refund_pairs": int(refs["parent_id"].duplicated().sum()),
        "orphan_refunds": int((~refs["parent_id"].isin(deliv["order_id"])).sum()),
    }

    # --- 5. INDEPENDENT 12-QUESTION RECALCULATION ---
    q_check = {
        "Q1_delivered": int(len(deliv)),
        "Q2_city_net_gmv": {k: round(float(v), 2) for k, v in (post.groupby("city_clean").apply(lambda g: g["gmv"].sum() - g["ref_abs"].sum(), include_groups=False).sort_values(ascending=False)).items()},
        "Q3_night_share_pct": round(len(post_night) / len(post) * 100, 4),
        "Q4_aov_night": round(float(post_night["gmv"].mean()), 2),
        "Q4_aov_day": round(float(post_day["gmv"].mean()), 2),
        "Q5_ontime_night_pct": sla["night"]["on_time_lte_pct"],
        "Q5_ontime_day_pct": sla["day"]["on_time_lte_pct"],
        "Q6_cm_night": round(float(post_night["official_cm"].mean()), 2),
        "Q6_cm_day": round(float(post_day["official_cm"].mean()), 2),
        "Q6_var_cm_night": round(float(post_night["var_cm"].mean()), 2),
        "Q7_worst_city": min(city_audit, key=lambda x: x["blended_cm_per_order"])["city"],
        "Q7_worst_city_cm": min(city_audit, key=lambda x: x["blended_cm_per_order"])["blended_cm_per_order"],
        "Q8_repeat_rate_pct": round(float((post_night.groupby("customer_id")["order_id"].count() >= 2).mean() * 100), 4),
        "Q9_refund_pct_night": ref_audit["parent_night_refund_pct"],
        "Q9_refund_pct_day": ref_audit["parent_day_refund_pct"],
        "Q10_dups_removed": meta["dups_removed"],
        "Q10_exact_dups": meta["exact_dups"],
        "Q10_dup_conflicts": meta["dup_conflicts"],
        "Q11_raw_utc": meta["raw_utc_rows"],
        "Q12_ctrl_rate": round(float(c_u["night_orders"].mean()), 6),
        "Q12_treat_rate": round(float(t_u["night_orders"].mean()), 6),
        "Q12_lift_pct": round(float((t_u["night_orders"].mean() / c_u["night_orders"].mean() - 1) * 100), 4),
    }

    # Additional fee check
    fee_audit = {
        "ctrl_night_fees": sorted(post_night.loc[post_night["experiment_group"] == "control", "delivery_fee"].unique().tolist()),
        "treat_night_fees": sorted(post_night.loc[post_night["experiment_group"] == "free_delivery", "delivery_fee"].unique().tolist()),
        "ctrl_day_fees": sorted(post_day.loc[post_day["experiment_group"] == "control", "delivery_fee"].unique().tolist()),
        "treat_day_fees": sorted(post_day.loc[post_day["experiment_group"] == "free_delivery", "delivery_fee"].unique().tolist()),
    }

    # Total CM reconciliation check
    cm_rec = {
        "all_16w_var_cm": round(float(deliv["var_cm"].sum()), 2),
        "all_16w_fixed_night": round(float(spine["fixed_total"].sum()), 2),
        "all_16w_official_cm": round(float(deliv["official_cm"].sum()), 2),
        "post_night_official_cm": round(float(post_night["official_cm"].sum()), 2),
        "post_day_official_cm": round(float(post_day["official_cm"].sum()), 2),
        "post_night_var_cm": round(float(post_night["var_cm"].sum()), 2),
        "total_refunds_inr": round(float(refs["ref_abs"].sum()), 2),
    }

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sla": sla,
        "breakeven": be,
        "city_audit": city_audit,
        "indep_effects": indep_effects,
        "pre_launch_stratification": {
            "strata": strat_checks,
            "post_stratified_night_orders_ate": round(strat_ate_no, 6),
            "post_stratified_night_var_cm_ate": round(strat_ate_vcm, 4),
            "unadjusted_night_orders_ate": round(indep_effects["night_orders"]["diff"], 6),
            "unadjusted_night_var_cm_ate": round(indep_effects["night_var_cm"]["diff"], 4),
            "corr_pre_active_vs_night_orders_ctrl": round(float(c_u[["pre_active", "night_orders"]].corr().iloc[0, 1]), 4),
            "corr_pre_active_vs_night_var_cm_ctrl": round(float(c_u[["pre_active", "night_var_cm"]].corr().iloc[0, 1]), 4),
        },
        "weekly_novelty": {
            "weeks": wk_stats,
            "linear_trend_slope_pp_per_week": round(float(lr.slope), 4),
            "linear_trend_r2": round(float(lr.rvalue ** 2), 4),
            "linear_trend_p_value": round(float(lr.pvalue), 6),
        },
        "refund_audit": ref_audit,
        "fee_audit": fee_audit,
        "cm_reconciliation": cm_rec,
        "q_check": q_check,
        "phase3_ue_snapshot": {
            "be_control": ue_sum["breakeven_orders_per_store_night_control"],
            "be_blended": ue_sum["breakeven_orders_per_store_night_blended"],
            "be_free_delivery": ue_sum["breakeven_orders_per_store_night_free_delivery"],
            "total_cm": ue_sum["reconciliation"]["total_cm_inr"],
        },
        "phase3_exp_snapshot": {
            "srm_p": exp_sum["integrity"]["srm_p_value"],
            "effects": {e["metric"]: e for e in exp_sum["effects"]},
        },
    }

    checks = compare_with_saved(payload, bq_answers, ue_sum, exp_sum)
    failed = [c for c in checks if not c["passed"]]
    payload["comparison"] = {"passed": len(checks) - len(failed), "total": len(checks), "checks": checks}

    out_json = REPORTS_DIR / "phase3_audit_results.json"
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Independent audit: {len(checks) - len(failed)}/{len(checks)} values match the saved results")
    for c in failed:
        print(f"  MISMATCH {c['name']}: independent {c['independent']}, saved {c['saved']}")
    if failed:
        raise SystemExit("Independent audit found mismatches.")


if __name__ == "__main__":
    main()
