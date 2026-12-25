# Phase 3 Final Independent Analytical Audit — Zippto Night Owl

- **Audit Timestamp (UTC)**: `2026-12-24T12:45:03+00:00`
- **Audit Method**: Independent recomputation directly from raw source files (`orders.csv`, `stores.csv`, `customers.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, `cost_sheet.json`) via [phase3_audit.py](../src/phase3_audit.py) without importing Phase 2/3 analytical modules.
- **Independent Bootstrap Seed**: `2026` (`B = 4,000`), vs Phase 3 seed `42` (`B = 5,000`).
- **Automatic check**: `src/phase3_audit.py` compares its results with the saved Phase 3 outputs and stops with an error if any value differs. The latest comparison is saved in `reports/phase3_audit_results.json`.
- **Raw Data Integrity**: Verified untouched (SHA-256 unchanged). No dashboard or Phase 4 work started.

---

## Executive Audit Verdict

**PASS (with 2 minor narrative precision refinements applied).** Every single numerical metric, SQL output, reconciliation total, refund link, and statistical conclusion reproduced independently to rounding tolerance. Two narrative overstatements were tightened based on the audit findings:
1. **Q5 SLA interpretation**: Explicitly states night operations are **slower** in actual delivery time (`12.51 min` vs `9.12 min` day) despite higher headline on-time % (`80.31%` vs `66.58%`), due to looser SLA thresholds (`15 min` vs `10 min`).
2. **Mumbai control-scaled break-even nuance**: Phase 3 initially noted both Bengaluru (`44.96`) and Mumbai (`40.06`) exceed the `control` break-even density (`37.11` orders/store-night). Removing `free_delivery` lift yields control-scaled density of **`42.64`** for Bengaluru (**profitable, est. `+₹7.90`/order**) and **`36.70`** for Mumbai (**marginally below break-even, est. `-₹0.74`/order**). Both `reports/unit_economics.md` and `reports/experiment_analysis.md` were tightened accordingly.

---

## 1. Q5 SLA Verification

| Metric | Night (`00:00–03:59 IST`) | Day (`06:00–23:59 IST`) | Audit Check |
|---|---:|---:|---|
| Orders (post-launch) | 29,343 | 144,383 | PASS |
| Promised SLA (`promised_minutes`) | **15 min** (all rows) | **10 min** (all rows) | PASS |
| On-time (`delivered <= promised`) — Phase 3 | `80.3122%` | `66.5840%` | PASS |
| On-time (`delivered <= promised`) — Independent | `80.3122%` | `66.5840%` | PASS |
| Strictly faster (`delivered < promised`) | `71.6593%` | `55.6250%` | Info |
| Exact boundary rows (`delivered == promised`) | `2,539` | `15,823` | Info |
| Actual **mean** delivery time | **12.51 min** | **9.12 min** | Night slower by **+3.39 min** |
| Actual **median** delivery time | **13.0 min** | **9.0 min** | Night slower by **+4.0 min** |
| Actual **p90** delivery time | **17.0 min** | **14.0 min** | Night slower by **+3.0 min** |
| Common **≤ 10 min** benchmark | `28.3509%` | `66.5840%` | Day outperforms on common SLA |
| Common **≤ 15 min** benchmark | `80.3122%` | `96.7877%` | Day outperforms on common SLA |

**Verdict: PASS.** Equality counts as on time (`<=`). Night's higher headline on-time % (`80.31%` vs `66.58%`) is strictly a consequence of its looser `15-minute` promise vs day's `10-minute` promise — night operations are **not** objectively faster.

---

## 2. Break-Even Economics Verification

Fixed cost spine check: **16 night-enabled stores × 56 post-launch nights = 896 store-nights × ₹2,300 = `₹20,60,800.00`** (`0` zero-order store-nights). Variable CM strictly excludes fixed store costs (`net_revenue - rider_cost - packaging_cost`).

| Pricing Scenario | Variable CM / Order (Phase 3) | Variable CM / Order (Independent) | Break-Even Orders / Store-Night (Phase 3) | Break-Even Orders / Store-Night (Independent) | Status |
|---|---:|---:|---:|---:|---|
| **Control** (`₹25` fee) | `₹61.99` | `₹61.9853` | `37.11` | `37.11` | **PASS** |
| **Blended mix** | `₹48.71` | `₹48.7096` | `47.22` | `47.22` | **PASS** |
| **Free delivery** (`₹0` fee) | `₹37.26` | `₹37.2584` | `61.73` | `61.73` | **PASS** |

### City Store-Night Density: Observed Blended vs Counterfactual Control-Scaled

| City | Store-Nights | Blended Orders | Blended / SN | Control-Scaled / SN (est.) | Blended CM / Order | Control-Scaled Est. CM / Order |
|---|---:|---:|---:|---:|---:|---:|
| **Bengaluru** | 224 | 10,070 | `44.96` | **`42.64`** | `₹-1.77` | **`+₹7.90`** |
| **Mumbai** | 224 | 8,973 | `40.06` | **`36.70`** | `₹-9.41` | **`-₹0.74`** |
| **Gurugram** | 224 | 5,239 | `23.39` | **`21.10`** | `₹-50.65` | **`-₹47.92`** |
| **Hyderabad** | 224 | 5,061 | `22.59` | **`21.47`** | `₹-52.14` | **`-₹43.85`** |

> **Correction applied**: Counterfactual control-scaled orders scale each city's `control` arm orders to 100% of assigned users in that city. Under steady-state `control` pricing (removing `free_delivery`'s volume lift), **Bengaluru** clears break-even (`42.64 > 37.11`), while **Mumbai** (`36.70 < 37.11`) lands marginally below break-even. Note that Week 16 lift had already faded to `-0.03%`, so Mumbai's steady-state density may actually sit near/above `40.06` if post-novelty organic growth continues — both perspectives are documented.

**Verdict: PASS (wording refined).**

---

## 3. Experiment Statistics & Pre-Launch Imbalance Audit

- **Unit of randomization & analysis**: Customer (`42,000` assigned users, 1 row per user: `20,902` control, `21,098` free_delivery; zero-order customers included in every denominator).
- **Resampling level**: Customer-level non-parametric bootstrap (NOT order-level).

### Independent Re-Verification of Treatment Effects (Seed `2026`, `B = 4,000` vs Phase 3 Seed `42`, `B = 5,000`)

| Metric | Phase 3 Diff | Indep. Diff | Phase 3 95% CI | Indep. 95% CI | Phase 3 p-value | Indep. p-value | Status |
|---|---:|---:|---|---|---:|---:|---|
| `converted_night` | `+0.0035` | `+0.0035` | `[-0.0043, +0.0114]` | `[-0.0043, +0.0114]` | `0.3773` | `0.3773` | **PASS** |
| `night_orders` / user | `+0.0966` | `+0.0966` | `[+0.0678, +0.1262]` | `[+0.0671, +0.1266]` | `1.66e-10` | `1.66e-10` | **PASS** |
| `day_orders` / user | `+0.0326` | `+0.0326` | `[-0.0248, +0.0906]` | `[-0.0256, +0.0915]` | `0.2752` | `0.2752` | **PASS** |
| `night_var_cm` / user | `-₹12.48` | `-₹12.48` | `[-₹14.14, -₹10.75]` | `[-₹14.15, -₹10.77]` | `5.50e-48` | `5.50e-48` | **PASS** |
| `night_off_cm` / user | `-₹19.17` | `-₹19.17` | `[-₹20.50, -₹17.88]` | `[-₹20.53, -₹17.86]` | `4.88e-174` | `4.88e-174` | **PASS** |
| `total_var_cm` / user | `-₹7.47` | `-₹7.47` | `[-₹13.76, -₹1.32]` | `[-₹13.74, -₹1.24]` | `0.0204` | `0.0204` | **PASS** |

*(Tiny CI differences in the 3rd–4th decimal place reflect expected Monte Carlo variability between RNG seeds `42` and `2026`.)*

### Weekly Novelty Trend Verification (Consistent `20,902` / `21,098` Denominators Every Week)

| Week | Control | Free Delivery | Lift % | Welch p-value |
|---|---:|---:|---:|---:|
| W9 | `0.079370` | `0.108399` | `+36.57%` | `< 0.0001` |
| W10 | `0.078892` | `0.100341` | `+27.19%` | `< 0.0001` |
| W11 | `0.085111` | `0.095364` | `+12.05%` | `0.0023` |
| W12 | `0.079035` | `0.090435` | `+14.42%` | `0.0004` |
| W13 | `0.080136` | `0.088302` | `+10.19%` | `0.0112` |
| W14 | `0.081475` | `0.091667` | `+12.51%` | `0.0017` |
| W15 | `0.081858` | `0.087970` | `+7.47%` | `0.0620` (n.s.) |
| W16 | `0.084250` | `0.084226` | **`-0.03%`** | **`0.9940` (n.s.)** |

- **Linear trend test on weekly % lift**: slope = **`-4.26 pp / week`**, `R² = 0.8145`, **`p = 0.0022`** — statistically significant novelty decay fading to zero by Week 16.

### Pre-Launch Active-Rate Imbalance (`85.77%` vs `86.82%`, `p = 0.0017`) Sensitivity Check

| Stratum | `n_ctrl` | `n_treat` | Night Orders Diff | Night Orders p | Night Variable CM Diff | Night Var CM p |
|---|---:|---:|---:|---:|---:|---:|
| `pre_active = 0` | 2,975 | 2,781 | `+0.1812` | `1.1e-5` | **`-₹8.19`** | `2.55e-4` |
| `pre_active = 1` | 17,927 | 18,317 | `+0.0831` | `< 1e-6` | **`-₹13.18`** | `< 1e-6` |

- Unadjusted ATE vs **Post-Stratified ATE** (reweighted to overall `pre_active` share):
  - `night_orders`: `+0.096577` unadjusted vs **`+0.096500`** post-stratified (delta `0.000077`)
  - `night_var_cm`: `-₹12.4774` unadjusted vs **`-₹12.4967`** post-stratified (delta `₹0.0193`, **0.15%**)
- Within-control correlation between `pre_active` and post-launch `night_orders` is tiny (`r = 0.0134`), and `night_var_cm` is tiny (`r = 0.0153`).

**Conclusion**: The slight pre-launch `active %` imbalance has **negligible impact** on interpretation and does not alter any business or statistical conclusion. **Verdict: PASS.**

---

## 4. Refund Attribution Verification

| Attribution Method | Post-Launch Night Refunds | Night Refund Rate % | Post-Launch Day Refunds | Day Refund Rate % |
|---|---:|---:|---:|---:|
| **Correct (parent order `order_id`, parent IST date & day/night)** | **`₹378,998.28`** | **`2.7188%`** | **`₹1,503,782.75`** | **`1.8104%`** |
| Incorrect (refund event timestamp, ignoring +6.0h lag) | `₹517,112.52` | `3.7095%` (+36% error) | `₹1,378,884.67` | `1.6600%` (-8% error) |

- Duplicate `(parent_order_id)` refund rows: **`0`**
- Orphan refunds without delivered parent order: **`0`**
- Total refunds (all 16 weeks): **`₹3,374,553.45`** (matches Phase 2 & Phase 3 to `₹0.00`).

**Verdict: PASS.**

---

## 5. Contribution Margin & Delivery Fee Audit

| Metric (All 16 Weeks / Post-Launch) | Phase 3 | Independent Raw Calc | Difference | Status |
|---|---:|---:|---:|---|
| All 16 weeks Variable CM (excl. fixed) | `₹29,423,703.99` | `₹29,423,703.99` | `₹0.00` | **PASS** |
| All 16 weeks Fixed Night Store Cost | `₹2,060,800.00` | `₹2,060,800.00` | `₹0.00` | **PASS** |
| All 16 weeks Official CM | `₹27,362,903.99` | `₹27,362,903.99` | `₹0.00` | **PASS** |
| Post-launch Night Variable CM | `₹1,429,286.57` | `₹1,429,286.57` | `₹0.00` | **PASS** |
| Post-launch Night Official CM | `₹-631,513.43` | `₹-631,513.43` | `₹0.00` | **PASS** |
| Post-launch Day Official CM | `₹14,030,313.76` | `₹14,030,313.76` | `₹0.00` | **PASS** |

- Delivery fee verification (zero crossover):
  - `control` night: **`[₹25.00]`** only | `free_delivery` night: **`[₹0.00]`** only
  - `control` day: **`[₹15.00]`** only | `free_delivery` day: **`[₹15.00]`** only
- Causal inference separation: Fixed night store cost (`₹2,060,800`) is **not** treated as an incremental per-order treatment cost; `night_var_cm` (`-₹12.48/user`) is the primary causal profit metric.

**Verdict: PASS.**

---

## 6. All 12 Business Questions — Side-by-Side Reconciliation & Ambiguity Flags

| # | Phase 3 Answer | Independent Raw Calc | Status | Ambiguity / Alternative Definition Flag |
|---|---|---|---|---|
| **Q1** | `316,981` | `316,981` | **PASS** | None (non-test, deduplicated delivered orders, all 16 weeks). |
| **Q2** | BLR `₹32,123,771.74`, MUM `₹29,164,027.49`, GUR `₹17,017,372.66`, HYD `₹16,815,852.52` | Exact match | **PASS** | Refunds attributed to parent order date/city; using event timestamp shifts ₹12k–₹14k across boundaries. |
| **Q3** | `16.8904%` (`29,343 / 173,726`) | `16.8904%` | **PASS** | None. |
| **Q4** | Night `₹475.08`, Day `₹575.30` | Night `₹475.08`, Day `₹575.30` | **PASS** | Uses gross GMV per brief (`AVG(gmv)`); post-discount or post-refund AOV are also shown as supporting columns. |
| **Q5** | Night `80.3122%`, Day `66.5840%` | Night `80.3122%`, Day `66.5840%` | **PASS** | Strictly `<` yields `71.66%` night / `55.63%` day. Different SLA thresholds (`15` vs `10` min) prevent claiming night is faster. |
| **Q6** | Night `₹-21.52`, Day `₹97.17` | Night `₹-21.52`, Day `₹97.17` | **PASS** | Official formula excludes refunds (`cost_sheet.json`); refund-adjusted night CM is `₹-24.36`/order. |
| **Q7** | Hyderabad (`₹-52.14`/order) | Hyderabad (`₹-52.14`/order) | **PASS** | None (pre-launch has 0 night orders, so all-weeks = post-launch). |
| **Q8** | `85.7159%` (`7,687 / 8,968`) | `85.7159%` | **PASS** | Brief clearly specifies denominator = customers with ≥1 night order (`8,968`), not all `42,000` assigned users. |
| **Q9** | Night `2.7188%`, Day `1.8104%` | Night `2.7188%`, Day `1.8104%` | **PASS** | Order-level % refunded differs from GMV % refunded (partial refunds); brief explicitly specifies refunded GMV as % of GMV. |
| **Q10** | `3,702` | `3,702` (`1,133` exact) | **PASS** | Non-test dupes = `3,685`; delivered-only dupes = `3,477`. Total canonical raw dupes removed = `3,702` (all breakdowns reported). |
| **Q11** | `102,224` | `102,224` | **PASS** | Exact raw row count (`source_system = 'legacy_pos'`, all ending in `'Z'`). Non-test UTC = `101,970`. |
| **Q12** | `0.746706` vs `0.650129` (`+14.85%`) | Exact match | **PASS** | Pooled 8-week lift (`+14.85%`) includes novelty surge; Week 16 steady-state lift is `-0.03%` (`p = 0.9940`). |

---

## Remaining Limitations

1. **Experiment horizon & novelty**: Post-launch covers 8 weeks (56 nights); Week 16 shows near-zero lift (`-0.03%`), so long-term steady-state retention under free delivery appears minimal, though post-W16 data would further confirm stability.
2. **SUTVA / shared store capacity**: Both experiment arms share the same 16 night-enabled stores. Although night rider cost is constant (`₹58`/order), fixed store-night cost cannot be cleanly separated per arm experimentally.
3. **Promo discount on refunds**: Refund rows record `discount = 0.0`, so the refund-adjusted sensitivity leaves original promo discounts unprorated.
4. **No item-level / basket SKU data**: Cannot directly distinguish whether refund spikes at night (`2.72%` vs `1.81%`) stem from stockouts, spoilage, wrong items, or customer behavior.
5. **Pre-launch `active %` nuance**: Small `1.05 pp` imbalance (`p = 0.0017`) checked via post-stratification (`0.15%` effect on `night_var_cm` ATE — negligible).
