# Zippto Night Owl — Free-Delivery Experiment Analysis (Phase 3)

Population: **ALL 42,000 assigned customers** from `experiment_assignment.csv` (including zero-order customers).
All statistics are computed directly in `src/experiment_analysis.py` using customer-level inference (`B = 5,000` bootstrap reps, seed `42`).

---

## 1. Experiment Integrity & Sample Ratio Mismatch (SRM)

| Integrity Check | Result |
|---|---:|
| Total assigned customers | 42,000 |
| `control` observed vs expected (50:50) | 20,902 vs 21,000.0 (49.77%) |
| `free_delivery` observed vs expected (50:50) | 21,098 vs 21,000.0 (50.23%) |
| Duplicate customer assignments | 0 |
| Missing/null assignment fields | 0 |
| Customers missing from assignment / extra in assignment | 0 / 0 |
| **SRM Chi-Square Statistic (df = 1)** | **0.9147** |
| **SRM p-value** | **0.3389** |

**Interpretation**: No statistically significant SRM at α = 0.05 (consistent with 50:50 binomial noise). Under a fair coin flip across 42,000 users, `SD = sqrt(42000 × 0.5 × 0.5) ≈ 102.5`, so observing `+98` users in `free_delivery` is `0.96σ` from 50:50.

### City-Level SRM Checks
| city | control | free_delivery | expected_each | chi2 | p_value |
| --- | --- | --- | --- | --- | --- |
| Bengaluru | 7119 | 7255 | 7,187.0000 | 1.2868 | 0.2566 |
| Gurugram | 3798 | 3729 | 3,763.5000 | 0.6325 | 0.4264 |
| Hyderabad | 3731 | 3727 | 3,729.0000 | 0.0021 | 0.9631 |
| Mumbai | 6254 | 6387 | 6,320.5000 | 1.3993 | 0.2368 |

### Pre-Launch Covariate Balance (Weeks 1–8, before `2026-09-28`)
| experiment_group | assigned_users | pre_active_users | pre_active_pct | pre_total_orders | pre_orders_per_user | pre_gmv_per_user_inr | pre_cm_per_user_inr |
| --- | --- | --- | --- | --- | --- | --- | --- |
| control | 20902 | 17927 | 85.7669 | 71,362.0000 | 3.4141 | 1,972.9106 | 333.5692 |
| free_delivery | 21098 | 18317 | 86.8187 | 71,893.0000 | 3.4076 | 1,961.7794 | 331.3982 |

- Pre-launch active rate difference p-value: `0.0017`
- Pre-launch orders/user Welch t-test p-value: `0.8257`
- Pre-launch GMV/user Welch t-test p-value: `0.5337`

Note: pre-launch active % differs slightly (`85.77%` control vs `86.82%` free_delivery, `p = 0.0017`), whereas pre-launch order intensity (`orders/user`, `p = 0.8257`) and spend (`GMV/user`, `p = 0.5337`) show no imbalance. We flag this transparently as a minor baseline nuance; it cannot explain the massive negative CM impact (which runs in the opposite direction).

---

## 2. Customer-Level Group Summary (Zero-Order Users Included)

| experiment_group | assigned_customers | customers_with_1plus_order | any_conversion_pct | customers_with_1plus_night_order | night_conversion_pct | total_orders | orders_per_assigned_customer | night_orders | night_orders_per_assigned_customer | night_order_level_aov_inr | total_order_level_aov_inr | night_net_revenue_per_assigned_customer_inr | total_net_revenue_per_assigned_customer_inr | night_variable_cm_per_assigned_customer_inr | night_official_cm_per_assigned_customer_inr | total_official_cm_per_assigned_customer_inr | night_official_cm_total_inr | total_official_cm_total_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| control | 20902 | 18698 | 89.4556 | 4426 | 21.1750 | 85101 | 4.0714 | 13589 | 0.6501 | 474.5400 | 558.1500 | 82.5568 | 557.1441 | 40.2984 | -5.4058 | 326.1314 | -112,991.4800 | 6,816,799.4000 |
| free_delivery | 21098 | 18882 | 89.4966 | 4542 | 21.5281 | 88625 | 4.2006 | 15754 | 0.7467 | 475.5400 | 558.5900 | 76.3569 | 557.3239 | 27.8211 | -24.5768 | 311.9727 | -518,521.9400 | 6,582,000.9300 |

### Order-Level AOV & Unit Cost Comparison (Conditionally Among Orders — Not Customer-Level)
| experiment_group | day_night | orders | aov_gmv_inr | avg_discount_inr | avg_delivery_fee_inr | avg_net_revenue_inr | avg_rider_cost_inr | avg_packaging_cost_inr | avg_allocated_night_cost_inr | avg_variable_cm_inr | avg_official_cm_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| control | night | 13589 | 474.5400 | 10.9700 | 25.0000 | 126.9900 | 58.0000 | 7.0000 | 70.3000 | 61.9900 | -8.3100 |
| free_delivery | night | 15754 | 475.5400 | 10.7300 | 0.0000 | 102.2600 | 58.0000 | 7.0000 | 70.1700 | 37.2600 | -32.9100 |
| control | day | 71512 | 574.0300 | 11.6900 | 15.0000 | 138.7200 | 34.8100 | 7.0000 | 0.0000 | 96.9000 | 96.9000 |
| free_delivery | day | 72871 | 576.5400 | 11.7600 | 15.0000 | 139.2500 | 34.8100 | 7.0000 | 0.0000 | 97.4400 | 97.4400 |

---

## 3. Causal Treatment Effects (`free_delivery` vs `control`)

Every metric uses the **customer** as the independent experimental unit (never individual orders). Order value is the one metric measured per order placed rather than per assigned customer.

| label | control | treatment | abs_diff | pct_lift | ci95_low | ci95_high | p_value | method |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Night conversion rate (1+ night order) | 0.2118 | 0.2153 | 0.0035 | +1.67% | -0.0043 | 0.0114 | 0.3773 | two_proportion_z_test |
| Any-order conversion rate (1+ order, night or day) | 0.8946 | 0.8950 | 0.0004 | +0.05% | -0.0055 | 0.0063 | 0.8909 | two_proportion_z_test |
| Repeat night rate (2+ night orders, of ALL assigned users) | 0.1763 | 0.1897 | 0.0134 | +7.59% | 0.0060 | 0.0208 | 0.0004 | two_proportion_z_test |
| Night orders per assigned customer | 0.6501 | 0.7467 | 0.0966 | +14.85% | 0.0678 | 0.1262 | 0.0000 | welch_t_and_customer_bootstrap_B5000 |
| Day orders per assigned customer (cannibalization check) | 3.4213 | 3.4539 | 0.0326 | +0.95% | -0.0248 | 0.0906 | 0.2752 | welch_t_and_customer_bootstrap_B5000 |
| Total orders (night+day) per assigned customer | 4.0714 | 4.2006 | 0.1292 | +3.17% | 0.0652 | 0.1923 | 0.0001 | welch_t_and_customer_bootstrap_B5000 |
| Night net revenue (INR) per assigned customer | 82.5568 | 76.3569 | -6.1999 | -7.51% | -9.7400 | -2.6836 | 0.0005 | welch_t_and_customer_bootstrap_B5000 |
| Night variable CM (excl. fixed store cost, INR) per assigned customer | 40.2984 | 27.8211 | -12.4774 | -30.96% | -14.1411 | -10.7532 | 0.0000 | welch_t_and_customer_bootstrap_B5000 |
| Night official CM (allocated fixed cost, INR) per assigned customer | -5.4058 | -24.5768 | -19.1711 | N/A (loss +354.6%) | -20.5005 | -17.8797 | 0.0000 | welch_t_and_customer_bootstrap_B5000 |
| Night refund-adj CM (allocated fixed cost, INR) per assigned customer | -7.2620 | -26.6898 | -19.4278 | N/A (loss +267.5%) | -20.8017 | -18.0621 | 0.0000 | welch_t_and_customer_bootstrap_B5000 |
| Total variable CM (night+day, INR) per assigned customer | 371.8357 | 364.3706 | -7.4650 | -2.01% | -13.7596 | -1.3196 | 0.0204 | welch_t_and_customer_bootstrap_B5000 |
| Total official CM (night+day, INR) per assigned customer | 326.1314 | 311.9727 | -14.1587 | -4.34% | -20.4133 | -7.9809 | 0.0000 | welch_t_and_customer_bootstrap_B5000 |
| Night order value (GMV per order placed, INR) | 474.5427 | 475.5359 | 0.9932 | +0.21% | -4.1195 | 6.1269 | 0.7081 | customer_clustered_z_and_bootstrap_B5000 |
| Day order value (GMV per order placed, INR) | 574.0347 | 576.5433 | 2.5086 | +0.44% | -0.3303 | 5.3682 | 0.0800 | customer_clustered_z_and_bootstrap_B5000 |

Key highlights:
- **Night orders per assigned customer**: `0.650129` (control) → `0.746706` (free_delivery), **`+14.85%` lift** (95% bootstrap CI for diff: `[+0.0678, +0.1262]`, `p = 1.661e-10`).
- **Night conversion rate**: `21.18%` → `21.53%` (`+0.35 pp`, `p = 0.3773` — **NOT statistically significant**).
- **Night order value (AOV)**: `₹474.54` → `₹475.54` (`+0.99`, 95% CI `[-4.12, +6.13]`, `p = 0.7081`). No significant change in basket size. Measured among orders placed, with customers resampled as whole units.
- **Day-order cannibalization check**: Day orders per assigned customer moved `+0.0326` (`+0.95%`, `p = 0.2752` — not statistically significant (no evidence of day-order cannibalization)).
- **Night variable CM per assigned customer (TRUE incremental impact, excl. shared fixed cost allocation)**: **`₹-12.48`** (`95% CI: [₹-14.14, ₹-10.75]`, `p = 5.503e-48`).
- **Night official CM per assigned customer (allocated shared fixed store-night cost)**: `₹-19.17` (`95% CI: [₹-20.50, ₹-17.88]`, `p = 4.881e-174`).
- **Total (night+day) variable CM per assigned customer**: `₹-7.47` (`p = 0.0204`).
- **Total (night+day) official CM per assigned customer**: `₹-14.16` (`p = 8.428e-06`).

> **Why variable CM matters here**: The ₹2,300/store-night fixed cost (`₹2,060,800` total) is **fixed** regardless of which users order. In an A/B test where both arms share the same 16 stores, allocating that fixed cost proportionally across orders shifts fixed-cost burden onto the larger arm (`free_delivery`) purely arithmetically. **Variable CM (excluding shared fixed cost) isolates the true causal incremental profit per assigned user** — and it is strongly **negative**.
> **Core economic intuition**: The average night order *is* variable-margin positive (`+₹61.99` in control; `+₹37.26` in free_delivery). However, waiving the ₹25 fee on `0.6501` organic control orders leaks **`-₹16.25/user`** in pure subsidy, which vastly overwhelms the **`+₹3.60/user`** variable margin earned on `0.0966` incremental orders!

---

## 4. Contribution Margin Bridge (`free_delivery` − `control`, Night ₹ / Assigned Customer)

| Driver | Δ ₹ / Assigned Customer |
|---|---:|
| Goods margin: `0.22 × Δ(GMV − discount)` | +10.0533 |
| Delivery fee subsidy (`₹0` vs `₹25` per night order) | -16.2532 |
| Rider cost (`₹58` per incremental night order) | -5.6014 |
| Packaging cost (`₹7` per incremental night order) | -0.6760 |
| **Net causal variable CM impact** | **-12.4773** |
| Allocated shared fixed night store cost (non-causal allocation shift) | -6.6937 |
| **Official allocated CM impact** | **-19.1710** |

---

## 5. Weekly Trajectory & Novelty Analysis (Weeks 9–16)

| week_num | week_start | week_end | ctrl_night_orders_per_user | treat_night_orders_per_user | orders_pct_lift | ctrl_night_conv_pct | treat_night_conv_pct | ctrl_night_aov_inr | treat_night_aov_inr | ctrl_night_cm_per_user_inr | treat_night_cm_per_user_inr | delta_night_cm_per_user_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9 | 2026-09-28 | 2026-10-04 | 0.0794 | 0.1084 | 36.5700 | 6.6118 | 8.5743 | 463.4900 | 472.9000 | -0.3911 | -3.1582 | -2.7671 |
| 10 | 2026-10-05 | 2026-10-11 | 0.0789 | 0.1003 | 27.1900 | 6.7458 | 8.1430 | 481.8900 | 479.8800 | -0.3909 | -3.0210 | -2.6301 |
| 11 | 2026-10-12 | 2026-10-18 | 0.0851 | 0.0954 | 12.0500 | 7.0854 | 7.6690 | 475.0500 | 472.8100 | -0.5087 | -2.9855 | -2.4768 |
| 12 | 2026-10-19 | 2026-10-25 | 0.0790 | 0.0904 | 14.4200 | 6.7458 | 7.4841 | 472.0800 | 475.2600 | -0.9125 | -3.1157 | -2.2032 |
| 13 | 2026-10-26 | 2026-11-01 | 0.0801 | 0.0883 | 10.1900 | 6.7840 | 7.3135 | 474.5900 | 476.5900 | -0.8325 | -3.1533 | -2.3208 |
| 14 | 2026-11-02 | 2026-11-08 | 0.0815 | 0.0917 | 12.5100 | 6.8893 | 7.5410 | 476.8600 | 478.6400 | -0.6982 | -2.9979 | -2.2997 |
| 15 | 2026-11-09 | 2026-11-15 | 0.0819 | 0.0880 | 7.4700 | 6.7697 | 7.1903 | 473.5900 | 472.2000 | -0.8578 | -3.1401 | -2.2823 |
| 16 | 2026-11-16 | 2026-11-22 | 0.0843 | 0.0842 | -0.0300 | 7.1668 | 6.9248 | 478.5100 | 476.1300 | -0.8141 | -3.0052 | -2.1911 |

- **Early weeks (W9–W10) avg lift**: `+31.88%`
- **Mid weeks (W11–W14) avg lift**: `+12.29%`
- **Late weeks (W15–W16) avg lift**: `+3.72%`

### City-Level Experiment Breakdown
| city | experiment_group | assigned_users | night_converted_users | night_conversion_pct | night_orders | night_orders_per_user | night_net_rev_per_user_inr | night_cm_per_user_inr | total_cm_per_user_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bengaluru | control | 7119 | 1541 | 21.6463 | 4,731.0000 | 0.6646 | 84.2866 | 7.0341 | 328.0471 |
| Bengaluru | free_delivery | 7255 | 1548 | 21.3370 | 5,339.0000 | 0.7359 | 76.0714 | -9.3579 | 326.3835 |
| Gurugram | control | 3798 | 780 | 20.5371 | 2,385.0000 | 0.6280 | 79.1725 | -23.3227 | 308.3013 |
| Gurugram | free_delivery | 3729 | 803 | 21.5339 | 2,854.0000 | 0.7654 | 77.6771 | -47.4122 | 289.4862 |
| Hyderabad | control | 3731 | 787 | 21.0935 | 2,406.0000 | 0.6449 | 82.7221 | -24.6584 | 312.8984 |
| Hyderabad | free_delivery | 3727 | 773 | 20.7405 | 2,655.0000 | 0.7124 | 72.8824 | -46.1217 | 282.6748 |
| Mumbai | control | 6254 | 1318 | 21.0745 | 4,067.0000 | 0.6503 | 82.5446 | 2.8003 | 342.6734 |
| Mumbai | free_delivery | 6387 | 1418 | 22.2013 | 4,906.0000 | 0.7681 | 77.9379 | -15.9597 | 325.8284 |

---

## 6. Final Recommendation: **STOP Free Delivery at Night**

1. **Did free delivery increase night ordering?** **Yes, initially** — `+14.85%` pooled 8-week lift (`p = 1.661e-10`), driven heavily by repeat orders from existing night buyers (the share of all assigned users placing 2+ night orders rose from `17.63%` to `18.97%`, `p = 3.89e-04`). However, the weekly lift exhibits a **sharp novelty decay**: **`+31.88%` (W9–W10) → `+12.29%` (W11–W14) → `+3.72%` (W15–W16)**, fading to **`-0.03%` by Week 16**.
2. **Did it increase night customer conversion?** **No statistically significant effect** — `21.18%` vs `21.53%` (`+0.35 pp`, `p = 0.3773`).
3. **Did it improve contribution margin?** **No — it severely destroyed contribution margin.** Although the average night order is variable-margin positive (`+₹61.99` in control; `+₹37.26` in free_delivery), giving away ₹25/order on `0.6501` organic orders leaked `₹16.25/user` in pure subsidy while incremental orders contributed only `+₹3.60/user`. Causal night variable CM fell by **₹12.48 per assigned customer** (`95% CI: [₹-14.14, ₹-10.75]`, `p = 5.503e-48`), equivalent to roughly **₹524,050** over 8 weeks at full 42,000-user rollout — and **total (night + day) variable CM also fell significantly (`₹-7.47/user`, `p = 0.0204`)**.
4. **Is the evidence statistically convincing?** **Yes** — SRM is absent (`χ² = 0.9147`, `p = 0.3389`), pre-launch order volume and GMV are balanced, and customer-level bootstrap CIs for CM impact lie entirely far below zero.
5. **Decision**: **STOP** the blanket free-delivery subsidy at night. Focus instead on preserving the ₹25 night delivery fee (under which Bengaluru remains clearly above and Mumbai sits just shy of the `37.1` orders/store-night break-even threshold on a control-scaled basis; see `reports/phase3_final_audit.md`), and test **minimum-order-value (MOV) thresholds** or **targeted non-buyer acquisition incentives** rather than subsidizing existing repeat night orders.
