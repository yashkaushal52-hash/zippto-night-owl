# CFO Executive Memo — Zippto Night Owl

**To:** Chief Financial Officer & Executive Leadership  
**From:** Data Analytics Team (India AI Open, Round 2)  
**Date:** December 2026  
**Subject:** Night Owl Unit Economics, Free-Delivery Experiment Readout & Path to Profitability  
**Data Basis:** 316,981 cleaned delivered orders (16 weeks: 3 Aug – 22 Nov 2026 IST; Night Owl launched 28 Sep 2026; 42,000-customer randomized experiment; all metrics independently audited)

---

## 1. Executive Verdict

**STOP the blanket free-delivery subsidy at night, preserve the ₹25 night delivery fee, and keep Night Owl live first in high-density cities (Bengaluru, then Mumbai once density crosses break-even).**

Night Owl is **not** structurally broken on variable unit economics: the average night order generates **+₹61.99** in variable contribution margin (CM) at the ₹25 delivery fee (**+₹48.71** blended), although some orders lose money before fixed costs (447 of 13,589, or 3.3%, at the ₹25 fee). However, fixed store-night costs (**₹2,300/store-night = ₹20.61 lakh** across 896 store-nights) currently outweigh variable margin, creating a **-₹6.32 lakh** net loss (**-₹21.52/order**). Waiving the ₹25 fee made the problem sharply worse — lifting night orders **+14.85%** overall, fading to **-0.03% by Week 16**, and reducing variable CM by **₹12.48 per assigned user** (**p = 5.5 × 10⁻⁴⁸**), an estimated **₹2.63 lakh** over 8 weeks across the 21,098 users who received free delivery.

---

## 2. Key Financial Findings (Weeks 9–16, Post-Launch)

| Metric | Night (`00:00–03:59 IST`) | Day (`06:00–23:59 IST`) | Implication |
|---|---:|---:|---|
| Delivered Orders (Share) | **29,343** (16.89%) | **144,383** (83.11%) | Material overnight demand |
| AOV (Gross GMV) | **₹475.08** | **₹575.30** | ₹100 smaller night baskets |
| Variable CM / Order *(excl. fixed cost)* | **+₹48.71** *(₹61.99 ctrl / ₹37.26 free)* | **+₹97.17** | Night covers variable rider + pack costs |
| Fixed Night Store Cost / Order | **₹70.23** | **₹0.00** | Density drives profitability |
| **Official CM / Order** | **-₹21.52** | **+₹97.17** | Night loss = 4.50% of day CM |
| **Total Official CM** | **-₹6.32 lakh** | **+₹140.30 lakh** | Combined post-launch CM: +₹133.99 lakh |
| Refund Rate (GMV %) | **2.72%** | **1.81%** | 1.5× higher night refund leakage |
| Official On-Time % *(diff. SLAs)* | 80.31% *(15-min SLA)* | 66.58% *(10-min SLA)* | Night averages **3.39 min slower** (12.51 vs 9.12 min) |

**Break-even order density (`₹2,300 ÷ variable CM/order`):** **37.11 orders/store-night** at ₹25 delivery fee (`control`), **47.22** blended, and **61.73** at ₹0 delivery fee (`free_delivery` raises the break-even hurdle by **+66%**).  
*(Refund-adjusted sensitivity assuming 22% goods-margin loss on refunded GMV: Night CM drops from -₹21.52 to **-₹24.36/order**; full 100%-GMV stress case: **-₹34.44/order**.)*

---

## 3. City-Level Night Profitability

| City | Blended Orders / Store-Night | Control-Scaled Density* | Blended Official CM / Order | Control-Scaled Est. CM / Order* | Total Blended Night CM |
|---|---:|---:|---:|---:|---:|
| **Bengaluru** | 44.96 | **42.64** | -₹1.77 | **+₹7.90** | -₹0.18 lakh |
| **Mumbai** | 40.06 | **36.70** | -₹9.41 | **-₹0.74** | -₹0.84 lakh |
| **Gurugram** | 23.39 | **21.10** | -₹50.65 | **-₹47.92** | -₹2.65 lakh |
| **Hyderabad** | 22.59 | **21.47** | -₹52.14 | **-₹43.85** | -₹2.64 lakh |

*\*Control-scaled density scales each city's ₹25-fee control arm to 100% of users (removing free-delivery lift). Only **1 of 16** stores (`SBEN01`, Bengaluru) is profitable today at blended pricing (+₹0.25/order). Hyderabad and Gurugram generate **84% of total night losses (-₹5.29 lakh of -₹6.32 lakh)**.*

---

## 4. Free-Delivery Experiment Results (42,000 Assigned Users; No SRM: p = 0.3389)

- **Night orders / assigned user**: `0.6501` → `0.7467` (**+14.85%**, 95% CI `[+0.0678, +0.1262]`, `p = 1.7 × 10⁻¹⁰`).
- **Night conversion (1+ night order)**: `21.18%` → `21.53%` (+0.35 pp, `p = 0.377` — **not significant**).
- **Repeat night rate (2+ orders, all users)**: `17.63%` → `18.97%` (+1.34 pp, `p = 0.0004` — subsidy primarily rewarded repeat buyers).
- **Day-order cannibalization**: `+0.95%` (`p = 0.275` — no statistically significant cannibalization).
- **Causal night variable CM / assigned user**: **`₹40.30` → `₹27.82`** (**-₹12.48 / user**, -30.96%, 95% CI `[-₹14.14, -₹10.75]`, `p = 5.5 × 10⁻⁴⁸`).
  - **Why**: Waiving ₹25/order on `0.6501` organic control orders leaked **-₹16.25/user** in pure subsidy, swamping the **+₹3.60/user** variable margin from incremental orders.
- **Total (night + day) variable CM / user**: **-₹7.47 / user** (`p = 0.0204`).
- **Severe novelty decay**: Weekly lift fell **-4.26 pp/week** (`R² = 0.81`, `p = 0.0022`) — from **+36.57% (W9)** to **+7.47% (W15)** and **-0.03% (W16, p = 0.994)**.

---

## 5. Three Recommended Business Actions *(Evidence-Backed Proposals — Not Proven Future Outcomes)*

1. **Immediate (Week 1): Stop blanket free night delivery and preserve the ₹25 fee.** The subsidy lowered variable CM by an estimated **₹2.63 lakh** over the 8-week experiment (21,098 free-delivery users; 95% CI ₹2.27–2.98 lakh). *Projection:* giving free delivery to all 42,000 users would cost about **₹5.24 lakh per 8 weeks** compared with charging everyone (95% CI ₹4.52–5.94 lakh). This is not an actual loss or a realized saving. Charging all users ₹25 lowers break-even from **47.2** orders/store-night at today's mix to **37.1**.
2. **Near-Term (30 Days): Concentrate Night Owl footprint in Bengaluru and optimize Mumbai; pause expansion in Hyderabad/Gurugram.** At control pricing, Bengaluru clears break-even (**42.6 orders/SN**, est. **+₹7.90/order**), and Mumbai sits near break-even (**36.7 orders/SN**). For Hyderabad (**21.5**) and Gurugram (**21.1**), consolidate overnight fulfillment from 4 stores to **2 dark-store hubs per city** (or restrict hours) to push density toward ~40+ orders/store-night before expanding.
3. **Test Next (30–60 Days): Replace blanket subsidies with targeted, margin-gated tests.** Run controlled experiments on: (a) **minimum-order-value (MOV) fee waivers** (e.g., free delivery only on ₹600+ night baskets so incremental 22% goods margin offsets rider cost), and (b) **first-time-night-buyer-only offers** paired with night refund root-cause fixes (stockouts/order accuracy) to narrow the 2.72% vs 1.81% refund gap.

---

## 6. Key Risks & Assumptions

- **Counterfactual density**: Control-scaled city estimates remove free-delivery lift proportionally; post-novelty steady-state demand (after W16) should be monitored once the ₹25 fee is restored across all users.
- **Shared fixed cost (SUTVA)**: Both experiment arms share the same 16 stores, so causal profitability uses **variable CM** rather than allocated fixed store costs.
- **Pre-launch active-rate nuance**: Slight `1.05 pp` imbalance in pre-launch active % (`p = 0.0017`) was post-stratified and altered the variable CM ATE by only `₹0.02/user` (`0.15%`).
- **Missing SKU/reason codes**: Root causes of elevated night refunds (2.72% vs 1.81%) require item-level and customer-complaint logs before prescribing operational fixes.
- **Hub consolidation risk**: Reducing Hyderabad/Gurugram night hubs from 4 to 2 may lengthen delivery distances and push night times (currently 12.51 min avg vs 15-min SLA) past promised SLAs; pilot cautiously.
