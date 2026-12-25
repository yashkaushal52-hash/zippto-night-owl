# Zippto Night Owl — Unit Economics Deep Dive (Phase 3)

All figures are produced directly by DuckDB SQL scripts in `sql/analysis/ue_*.sql` against `data/processed/zippto_night_owl.duckdb`. No business costs or metrics are hardcoded.

## 1. Cost Basis & Official Formula

Loaded dynamically from `cost_sheet.json` and `cost_rider_by_hour.csv`:
- **Gross margin on goods**: `22%`
- **Packaging cost**: `₹7.00` per delivered order
- **Night store fixed cost**: `₹2,300.00` per night-enabled store per night (allocated over complete `store_id × night_date` spine: `896` store-nights, `0` zero-order store-nights)
- **Rider cost**: `₹58.00` (hours 00–03 IST), `₹42.00` (hours 04–05, 22–23 IST), `₹34.00` (hours 06–21 IST), joined on `order_hour_ist`

**Official Contribution Margin Formula**:
```text
Net Revenue = 0.22 × (GMV - discount) + delivery_fee
Contribution Margin = Net Revenue - rider_cost - packaging_cost - allocated_night_store_cost
```

---

## 2. Executive Takeaways

- **Post-launch night (`00:00–03:59 IST`) is variable-margin POSITIVE, but fixed-cost negative at current order density**:
  - Variable CM (before ₹2,300/store-night fixed cost): **+₹48.71 / night order** blended (`+₹61.99` in `control` with ₹25 fee vs `+₹37.26` in `free_delivery` with ₹0 fee)
  - Fixed night store cost allocation: **₹70.23 / night order** (`₹2,060,800.00` total across `896` store-nights)
  - Official CM: **₹-21.52 / night order** (**₹-631,513.43** total loss across 29,343 night orders)
- **Break-even order density per store-night (`₹2,300 ÷ variable CM/order`)**:
  - At **control** pricing (₹25 delivery fee): **37.1 orders / store-night**
  - At **blended** experiment mix: **47.2 orders / store-night**
  - At **free_delivery** pricing (₹0 delivery fee): **61.7 orders / store-night**
- **Post-launch day is strongly profitable**:
  - Official CM: **₹97.17 / day order** (**₹14,030,313.76** total profit across 144,383 day orders)
  - Night losses consume **4.50%** of post-launch day contribution margin.
- **City order density & profitability**:
- **Hyderabad**: `22.59` orders/store-night, fixed cost `₹101.80`/order, official CM `₹-52.14`/order
- **Gurugram**: `23.39` orders/store-night, fixed cost `₹98.34`/order, official CM `₹-50.65`/order
- **Mumbai**: `40.06` orders/store-night, fixed cost `₹57.42`/order, official CM `₹-9.41`/order
- **Bengaluru**: `44.96` orders/store-night, fixed cost `₹51.16`/order, official CM `₹-1.77`/order
- **Store breadth**: **1 / 16** night-enabled stores achieved positive official night CM (`SBEN01` in Bengaluru at `₹0.25`/order, `₹636.62` total). Worst city: **Hyderabad** (`₹-52.14`/order). Least negative city: **Bengaluru** (`₹-1.77`/order).
- **Strategic implication**: Night delivery **can** break even on fixed costs **with positive delivery fees**, though **observed blended density includes `free_delivery` lift** — on a control-scaled basis (removing free delivery's volume lift across the 50% treated arm), **Bengaluru** (`~42.6` orders/store-night) remains clearly above the `37.1` control break-even threshold, while **Mumbai** (`~36.7` orders/store-night) sits *just below* break-even, and Hyderabad (`~21.5`) and Gurugram (`~21.1`) sit far below break-even. Waiving the ₹25 delivery fee raises break-even density by **66%** (from `37.1` to `61.7` orders/store-night).

---

## 3. Night vs Day Unit Economics (Plus Pre-Launch Baseline)

| segment | orders | active_customers | gross_gmv_inr | discount_inr | delivery_fee_inr | refunded_gmv_inr | net_revenue_inr | rider_cost_inr | packaging_cost_inr | night_store_cost_inr | contribution_margin_inr | cm_per_order_inr | cm_per_active_customer_inr | cm_refund_adj_inr | cm_refund_adj_per_order_inr | cm_full_refund_stress_inr | cm_full_refund_stress_per_order_inr | net_revenue_per_order_inr | rider_cost_per_order_inr | packaging_cost_per_order_inr | night_store_cost_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| post_launch_night | 29343 | 8968 | 13,940,154.26 | 318,078.94 | 339,725.00 | 378,998.28 | 3,336,581.57 | 1,701,894.00 | 205,401.00 | 2,060,800.00 | -631,513.43 | -21.52 | -70.42 | -714,893.05 | -24.36 | -1,010,511.71 | -34.44 | 113.71 | 58.00 | 7.00 | 70.23 |
| post_launch_day | 144383 | 36352 | 83,063,651.18 | 1,693,106.82 | 2,165,745.00 | 1,503,782.75 | 20,067,264.76 | 5,026,270.00 | 1,010,681.00 | 0.00 | 14,030,313.76 | 97.17 | 385.96 | 13,699,481.55 | 94.88 | 12,526,531.01 | 86.76 | 138.99 | 34.81 | 7.00 | 0.00 |
| pre_launch_day | 143255 | 36244 | 82,627,400.76 | 1,696,175.05 | 2,148,825.00 | 1,491,772.42 | 19,953,694.66 | 4,986,806.00 | 1,002,785.00 | 0.00 | 13,964,103.66 | 97.48 | 385.28 | 13,635,913.72 | 95.19 | 12,472,331.24 | 87.06 | 139.29 | 34.81 | 7.00 | 0.00 |

### Refund Sensitivity (Assumption-Based — Official CM Unchanged)

| Segment | Official CM / Order | Refund-Adj CM / Order (22% of Refunded GMV) | Alternative Full-Refund Stress CM / Order (100% of Refunded GMV) |
|---|---:|---:|---:|
| `post_launch_night` | ₹-21.52 | ₹-24.36 | ₹-34.44 |
| `post_launch_day` | ₹97.17 | ₹94.88 | ₹86.76 |

- **Refund-adjusted sensitivity**: Assumes Zippto loses only the `22%` goods margin on refunded GMV (`0.22 × (GMV - refund_GMV - discount) + delivery_fee - costs`).
- **Alternative stress scenario**: Assumes Zippto absorbs `100%` of refunded GMV (e.g., non-recoverable spoilage/stock loss). Clearly labeled as a stress case, *not* the official formula.

---

## 4. Unit Economics by Hour Band (Since Launch)

Margin build-up per order: GMV → net revenue after discounts → minus rider, packaging and night store cost.

| Hour band (IST) | Orders | GMV | Discount | Delivery fee | Net revenue | Rider cost | Packaging | Variable CM | Night store cost | Contribution margin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 00:00–03:59 | 29343 | 475.08 | 10.84 | 11.58 | 113.71 | 58.00 | 7.00 | 48.71 | 70.23 | -21.52 |
| 06:00–11:59 | 30545 | 573.51 | 11.63 | 15.00 | 138.61 | 34.00 | 7.00 | 97.61 | 0.00 | 97.61 |
| 12:00–16:59 | 39435 | 579.37 | 11.73 | 15.00 | 139.88 | 34.00 | 7.00 | 98.88 | 0.00 | 98.88 |
| 17:00–21:59 | 59747 | 573.48 | 11.77 | 15.00 | 138.58 | 34.00 | 7.00 | 97.58 | 0.00 | 97.58 |
| 22:00–23:59 | 14656 | 575.48 | 11.74 | 15.00 | 139.02 | 42.00 | 7.00 | 90.02 | 0.00 | 90.02 |

- **Are night orders margin-positive?** Only before the store cost. The `00:00–03:59` band earns `+₹48.71` per order before the night store cost and `-₹21.52` after it. It is the only band that loses money.
- **No orders fall between 04:00 and 05:59**, when stores are closed.

### Margin per Order by Hour Band and City (₹)

| City | 00:00–03:59 | 06:00–11:59 | 12:00–16:59 | 17:00–21:59 | 22:00–23:59 |
| --- | --- | --- | --- | --- | --- |
| All cities | -21.52 | 97.61 | 98.88 | 97.58 | 90.02 |
| Bengaluru | -1.77 | 97.70 | 99.50 | 96.97 | 88.85 |
| Gurugram | -50.65 | 98.12 | 99.33 | 98.04 | 90.26 |
| Hyderabad | -52.14 | 96.94 | 98.11 | 97.99 | 91.37 |
| Mumbai | -9.41 | 97.62 | 98.39 | 97.74 | 90.41 |

---

## 5. Unit Economics by City (Since Launch)

| city | day_night | orders | active_customers | store_nights | gross_gmv_inr | aov_inr | discount_inr | delivery_fee_inr | refunded_gmv_inr | net_revenue_inr | rider_cost_inr | packaging_cost_inr | night_store_cost_inr | contribution_margin_inr | cm_per_order_inr | cm_per_active_customer_inr | cm_refund_adj_inr | cm_refund_adj_per_order_inr | cm_full_refund_stress_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Hyderabad | night | 5061 | 1560 | 224 | 2,420,228.80 | 478.21 | 56,052.32 | 60,150.00 | 58,201.10 | 580,268.83 | 293,538.00 | 35,427.00 | 515,200.00 | -263,896.17 | -52.14 | -169.16 | -276,700.42 | -54.67 | -63.64 |
| Gurugram | night | 5239 | 1583 | 224 | 2,469,618.56 | 471.39 | 57,209.25 | 59,625.00 | 67,463.41 | 590,355.05 | 303,862.00 | 36,673.00 | 515,200.00 | -265,379.95 | -50.65 | -167.64 | -280,221.90 | -53.49 | -63.53 |
| Mumbai | night | 8973 | 2736 | 224 | 4,243,680.65 | 472.94 | 96,642.38 | 101,675.00 | 119,528.61 | 1,014,023.42 | 520,434.00 | 62,811.00 | 515,200.00 | -84,421.58 | -9.41 | -30.86 | -110,717.87 | -12.34 | -22.73 |
| Bengaluru | night | 10070 | 3089 | 224 | 4,806,626.25 | 477.32 | 108,174.99 | 118,275.00 | 133,805.16 | 1,151,934.28 | 584,060.00 | 70,490.00 | 515,200.00 | -17,815.72 | -1.77 | -5.77 | -47,252.86 | -4.69 | -15.06 |
| Bengaluru | day | 48679 | 12393 | 0 | 27,962,302.45 | 574.42 | 569,550.80 | 730,185.00 | 511,351.80 | 6,756,590.36 | 1,694,742.00 | 340,753.00 | 0.00 | 4,721,095.36 | 96.98 | 380.95 | 4,608,597.97 | 94.67 | 86.48 |
| Hyderabad | day | 25581 | 6484 | 0 | 14,712,791.02 | 575.15 | 301,868.26 | 383,715.00 | 258,966.20 | 3,554,118.01 | 890,202.00 | 179,067.00 | 0.00 | 2,484,849.01 | 97.14 | 383.23 | 2,427,876.44 | 94.91 | 87.01 |
| Mumbai | day | 44353 | 10918 | 0 | 25,506,509.35 | 575.08 | 515,594.51 | 665,295.00 | 466,633.90 | 6,163,296.26 | 1,544,258.00 | 310,471.00 | 0.00 | 4,308,567.26 | 97.14 | 394.63 | 4,205,907.81 | 94.83 | 86.62 |
| Gurugram | day | 25770 | 6557 | 0 | 14,882,048.36 | 577.50 | 306,093.25 | 386,550.00 | 266,830.85 | 3,593,260.12 | 897,068.00 | 180,390.00 | 0.00 | 2,515,802.12 | 97.63 | 383.68 | 2,457,099.34 | 95.35 | 87.27 |

---

## 6. Unit Economics by Store (Since Launch — Night-Enabled Night Performance & All Day Stores)

| store_id | city | night_enabled | day_night | orders | store_nights | avg_orders_per_night | aov_inr | net_revenue_inr | rider_cost_inr | packaging_cost_inr | night_store_cost_inr | contribution_margin_inr | cm_per_order_inr | cm_refund_adj_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SHYD02 | Hyderabad | True | night | 1240 | 56 | 22.14 | 479.11 | 142,379.42 | 71,920.00 | 8,680.00 | 128,800.00 | -67,020.58 | -54.05 | -56.10 |
| SHYD00 | Hyderabad | True | night | 1260 | 56 | 22.50 | 469.46 | 142,886.51 | 73,080.00 | 8,820.00 | 128,800.00 | -67,813.49 | -53.82 | -55.89 |
| SGUR00 | Gurugram | True | night | 1269 | 56 | 22.66 | 473.84 | 143,868.37 | 73,602.00 | 8,883.00 | 128,800.00 | -67,416.63 | -53.13 | -55.85 |
| SHYD01 | Hyderabad | True | night | 1263 | 56 | 22.55 | 477.93 | 144,824.85 | 73,254.00 | 8,841.00 | 128,800.00 | -66,070.15 | -52.31 | -54.69 |
| SGUR01 | Gurugram | True | night | 1340 | 56 | 23.93 | 464.15 | 148,463.18 | 77,720.00 | 9,380.00 | 128,800.00 | -67,436.82 | -50.33 | -52.77 |
| SGUR03 | Gurugram | True | night | 1322 | 56 | 23.61 | 469.89 | 148,438.34 | 76,676.00 | 9,254.00 | 128,800.00 | -66,291.66 | -50.14 | -53.33 |
| SGUR02 | Gurugram | True | night | 1308 | 56 | 23.36 | 477.96 | 149,585.16 | 75,864.00 | 9,156.00 | 128,800.00 | -64,234.84 | -49.11 | -52.10 |
| SHYD03 | Hyderabad | True | night | 1298 | 56 | 23.18 | 486.12 | 150,178.05 | 75,284.00 | 9,086.00 | 128,800.00 | -62,991.95 | -48.53 | -52.11 |
| SMUM03 | Mumbai | True | night | 2245 | 56 | 40.09 | 462.40 | 248,664.10 | 130,210.00 | 15,715.00 | 128,800.00 | -26,060.90 | -11.61 | -14.53 |
| SMUM00 | Mumbai | True | night | 2169 | 56 | 38.73 | 479.48 | 247,952.30 | 125,802.00 | 15,183.00 | 128,800.00 | -21,832.70 | -10.07 | -13.02 |
| SMUM01 | Mumbai | True | night | 2248 | 56 | 40.14 | 469.55 | 252,930.26 | 130,384.00 | 15,736.00 | 128,800.00 | -21,989.74 | -9.78 | -12.62 |
| SMUM02 | Mumbai | True | night | 2311 | 56 | 41.27 | 480.34 | 264,476.75 | 134,038.00 | 16,177.00 | 128,800.00 | -14,538.25 | -6.29 | -9.29 |
| SBEN02 | Bengaluru | True | night | 2494 | 56 | 44.54 | 475.77 | 284,054.40 | 144,652.00 | 17,458.00 | 128,800.00 | -6,855.60 | -2.75 | -5.59 |
| SBEN00 | Bengaluru | True | night | 2517 | 56 | 44.95 | 472.90 | 286,452.38 | 145,986.00 | 17,619.00 | 128,800.00 | -5,952.62 | -2.36 | -5.18 |
| SBEN03 | Bengaluru | True | night | 2471 | 56 | 44.13 | 478.32 | 283,770.88 | 143,318.00 | 17,297.00 | 128,800.00 | -5,644.12 | -2.28 | -5.47 |
| SBEN01 | Bengaluru | True | night | 2588 | 56 | 46.21 | 482.17 | 297,656.62 | 150,104.00 | 18,116.00 | 128,800.00 | 636.62 | 0.25 | -2.61 |
| SBEN06 | Bengaluru | False | day | 7007 | 0 |  | 570.60 | 966,031.07 | 244,158.00 | 49,049.00 | 0.00 | 672,824.07 | 96.02 | 93.71 |
| SMUM01 | Mumbai | True | day | 6449 | 0 |  | 570.28 | 889,261.20 | 224,562.00 | 45,143.00 | 0.00 | 619,556.20 | 96.07 | 94.04 |
| SHYD04 | Hyderabad | False | day | 3646 | 0 |  | 571.46 | 503,828.83 | 127,108.00 | 25,522.00 | 0.00 | 351,198.83 | 96.32 | 94.20 |
| SBEN05 | Bengaluru | False | day | 6892 | 0 |  | 572.21 | 953,116.49 | 240,008.00 | 48,244.00 | 0.00 | 664,864.49 | 96.47 | 94.18 |
| SHYD05 | Hyderabad | False | day | 3664 | 0 |  | 572.76 | 506,639.90 | 127,224.00 | 25,648.00 | 0.00 | 353,767.90 | 96.55 | 94.62 |
| SBEN04 | Bengaluru | False | day | 6898 | 0 |  | 572.37 | 954,603.23 | 240,124.00 | 48,286.00 | 0.00 | 666,193.23 | 96.58 | 94.46 |
| SGUR05 | Gurugram | False | day | 3658 | 0 |  | 573.68 | 506,927.50 | 127,524.00 | 25,606.00 | 0.00 | 353,797.50 | 96.72 | 94.07 |
| SMUM06 | Mumbai | False | day | 6438 | 0 |  | 573.01 | 891,989.26 | 224,268.00 | 45,066.00 | 0.00 | 622,655.26 | 96.72 | 94.18 |
| SHYD02 | Hyderabad | True | day | 3696 | 0 |  | 573.87 | 512,627.93 | 128,768.00 | 25,872.00 | 0.00 | 357,987.93 | 96.86 | 94.78 |
| SBEN01 | Bengaluru | True | day | 6974 | 0 |  | 573.85 | 967,495.87 | 242,588.00 | 48,818.00 | 0.00 | 676,089.87 | 96.94 | 94.30 |
| SMUM03 | Mumbai | True | day | 6348 | 0 |  | 574.96 | 881,606.62 | 220,976.00 | 44,436.00 | 0.00 | 616,194.62 | 97.07 | 94.87 |
| SMUM05 | Mumbai | False | day | 6233 | 0 |  | 574.76 | 865,570.94 | 216,930.00 | 43,631.00 | 0.00 | 605,009.94 | 97.07 | 94.48 |
| SHYD01 | Hyderabad | True | day | 3705 | 0 |  | 574.56 | 514,617.65 | 128,802.00 | 25,935.00 | 0.00 | 359,880.65 | 97.13 | 95.07 |
| SGUR03 | Gurugram | True | day | 3628 | 0 |  | 576.22 | 504,413.68 | 126,312.00 | 25,396.00 | 0.00 | 352,705.68 | 97.22 | 94.89 |
| SGUR04 | Gurugram | False | day | 3691 | 0 |  | 576.07 | 513,528.64 | 128,518.00 | 25,837.00 | 0.00 | 359,173.64 | 97.31 | 95.11 |
| SGUR02 | Gurugram | True | day | 3700 | 0 |  | 576.40 | 514,836.57 | 128,776.00 | 25,900.00 | 0.00 | 360,160.57 | 97.34 | 95.23 |
| SBEN02 | Bengaluru | True | day | 6975 | 0 |  | 575.81 | 970,615.99 | 242,646.00 | 48,825.00 | 0.00 | 679,144.99 | 97.37 | 95.28 |
| SHYD06 | Hyderabad | False | day | 3558 | 0 |  | 576.60 | 495,510.88 | 123,940.00 | 24,906.00 | 0.00 | 346,664.88 | 97.43 | 94.74 |
| SBEN03 | Bengaluru | True | day | 6980 | 0 |  | 576.72 | 972,113.82 | 242,912.00 | 48,860.00 | 0.00 | 680,341.82 | 97.47 | 95.08 |
| SMUM00 | Mumbai | True | day | 6249 | 0 |  | 576.94 | 870,434.43 | 217,546.00 | 43,743.00 | 0.00 | 609,145.43 | 97.48 | 95.35 |
| SMUM02 | Mumbai | True | day | 6435 | 0 |  | 577.15 | 897,557.05 | 224,126.00 | 45,045.00 | 0.00 | 628,386.05 | 97.65 | 95.40 |
| SHYD00 | Hyderabad | True | day | 3551 | 0 |  | 578.05 | 495,371.53 | 123,526.00 | 24,857.00 | 0.00 | 346,988.53 | 97.72 | 95.42 |
| SHYD03 | Hyderabad | True | day | 3761 | 0 |  | 578.75 | 525,521.28 | 130,834.00 | 26,327.00 | 0.00 | 368,360.28 | 97.94 | 95.52 |
| SGUR01 | Gurugram | True | day | 3691 | 0 |  | 578.80 | 515,787.27 | 128,374.00 | 25,837.00 | 0.00 | 361,576.27 | 97.96 | 95.71 |
| SMUM04 | Mumbai | False | day | 6201 | 0 |  | 578.64 | 866,876.76 | 215,850.00 | 43,407.00 | 0.00 | 607,619.76 | 97.99 | 95.51 |
| SBEN00 | Bengaluru | True | day | 6953 | 0 |  | 579.36 | 972,613.88 | 242,306.00 | 48,671.00 | 0.00 | 681,636.88 | 98.03 | 95.70 |
| SGUR06 | Gurugram | False | day | 3722 | 0 |  | 579.52 | 520,739.94 | 129,460.00 | 26,054.00 | 0.00 | 365,225.94 | 98.13 | 96.03 |
| SGUR00 | Gurugram | True | day | 3680 | 0 |  | 581.73 | 517,026.52 | 128,104.00 | 25,760.00 | 0.00 | 363,162.52 | 98.69 | 96.36 |

---

## 7. Unit Economics by Week (All 16 Weeks)

| week_num | week_start_date | week_end_date | is_post_launch | day_night | orders | active_customers | aov_inr | net_revenue_inr | rider_cost_inr | packaging_cost_inr | night_store_cost_inr | contribution_margin_inr | cm_per_order_inr | cm_refund_adj_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 2026-08-03 00:00:00 | 2026-08-09 00:00:00 | False | day | 17931 | 13444 | 576.24 | 2,495,641.50 | 624,462.00 | 125,517.00 | 0.00 | 1,745,662.50 | 97.35 | 95.00 |
| 2 | 2026-08-10 00:00:00 | 2026-08-16 00:00:00 | False | day | 17841 | 13467 | 575.33 | 2,479,691.01 | 621,026.00 | 124,887.00 | 0.00 | 1,733,778.01 | 97.18 | 94.58 |
| 3 | 2026-08-17 00:00:00 | 2026-08-23 00:00:00 | False | day | 17889 | 13476 | 577.80 | 2,494,326.22 | 622,322.00 | 125,223.00 | 0.00 | 1,746,781.22 | 97.65 | 95.47 |
| 4 | 2026-08-24 00:00:00 | 2026-08-30 00:00:00 | False | day | 17993 | 13495 | 573.90 | 2,495,165.82 | 625,618.00 | 125,951.00 | 0.00 | 1,743,596.82 | 96.90 | 94.64 |
| 5 | 2026-08-31 00:00:00 | 2026-09-06 00:00:00 | False | day | 17958 | 13461 | 577.05 | 2,502,875.45 | 625,084.00 | 125,706.00 | 0.00 | 1,752,085.45 | 97.57 | 95.37 |
| 6 | 2026-09-07 00:00:00 | 2026-09-13 00:00:00 | False | day | 17813 | 13362 | 577.78 | 2,485,129.33 | 620,162.00 | 124,691.00 | 0.00 | 1,740,276.33 | 97.70 | 95.32 |
| 7 | 2026-09-14 00:00:00 | 2026-09-20 00:00:00 | False | day | 17698 | 13366 | 579.07 | 2,474,083.88 | 616,404.00 | 123,886.00 | 0.00 | 1,733,793.88 | 97.97 | 95.74 |
| 8 | 2026-09-21 00:00:00 | 2026-09-27 00:00:00 | False | day | 18132 | 13555 | 577.15 | 2,526,781.44 | 631,728.00 | 126,924.00 | 0.00 | 1,768,129.44 | 97.51 | 95.37 |
| 9 | 2026-09-28 00:00:00 | 2026-10-04 00:00:00 | True | day | 18008 | 13460 | 577.15 | 2,511,161.62 | 627,368.00 | 126,056.00 | 0.00 | 1,757,737.62 | 97.61 | 95.22 |
| 9 | 2026-09-28 00:00:00 | 2026-10-04 00:00:00 | True | night | 3946 | 3191 | 468.94 | 439,282.60 | 228,868.00 | 27,622.00 | 257,600.00 | -74,807.40 | -18.96 | -21.44 |
| 10 | 2026-10-05 00:00:00 | 2026-10-11 00:00:00 | True | day | 18143 | 13598 | 574.97 | 2,520,257.66 | 631,334.00 | 127,001.00 | 0.00 | 1,761,922.66 | 97.11 | 94.83 |
| 10 | 2026-10-05 00:00:00 | 2026-10-11 00:00:00 | True | night | 3766 | 3128 | 480.76 | 430,482.85 | 218,428.00 | 26,362.00 | 257,600.00 | -71,907.15 | -19.09 | -22.45 |
| 11 | 2026-10-12 00:00:00 | 2026-10-18 00:00:00 | True | day | 18177 | 13587 | 573.89 | 2,520,363.33 | 633,266.00 | 127,239.00 | 0.00 | 1,759,858.33 | 96.82 | 94.58 |
| 11 | 2026-10-12 00:00:00 | 2026-10-18 00:00:00 | True | night | 3791 | 3099 | 473.86 | 430,395.95 | 219,878.00 | 26,537.00 | 257,600.00 | -73,619.05 | -19.42 | -22.05 |
| 12 | 2026-10-19 00:00:00 | 2026-10-25 00:00:00 | True | day | 18097 | 13519 | 575.48 | 2,515,791.00 | 629,754.00 | 126,679.00 | 0.00 | 1,759,358.00 | 97.22 | 94.78 |
| 12 | 2026-10-19 00:00:00 | 2026-10-25 00:00:00 | True | night | 3560 | 2989 | 473.79 | 404,192.23 | 206,480.00 | 24,920.00 | 257,600.00 | -84,807.77 | -23.82 | -26.82 |
| 13 | 2026-10-26 00:00:00 | 2026-11-01 00:00:00 | True | day | 17884 | 13376 | 574.08 | 2,480,003.17 | 622,576.00 | 125,188.00 | 0.00 | 1,732,239.17 | 96.86 | 94.67 |
| 13 | 2026-10-26 00:00:00 | 2026-11-01 00:00:00 | True | night | 3538 | 2961 | 475.65 | 403,640.75 | 205,204.00 | 24,766.00 | 257,600.00 | -83,929.26 | -23.72 | -26.67 |
| 14 | 2026-11-02 00:00:00 | 2026-11-08 00:00:00 | True | day | 18157 | 13644 | 573.02 | 2,512,839.62 | 631,786.00 | 127,099.00 | 0.00 | 1,753,954.62 | 96.60 | 94.42 |
| 14 | 2026-11-02 00:00:00 | 2026-11-08 00:00:00 | True | night | 3637 | 3031 | 477.81 | 416,161.68 | 210,946.00 | 25,459.00 | 257,600.00 | -77,843.32 | -21.40 | -24.31 |
| 15 | 2026-11-09 00:00:00 | 2026-11-15 00:00:00 | True | day | 17981 | 13458 | 578.26 | 2,513,078.98 | 625,578.00 | 125,867.00 | 0.00 | 1,761,633.98 | 97.97 | 95.63 |
| 15 | 2026-11-09 00:00:00 | 2026-11-15 00:00:00 | True | night | 3567 | 2932 | 472.87 | 405,275.38 | 206,886.00 | 24,969.00 | 257,600.00 | -84,179.62 | -23.60 | -26.49 |
| 16 | 2026-11-16 00:00:00 | 2026-11-22 00:00:00 | True | day | 17936 | 13477 | 575.59 | 2,493,769.38 | 624,608.00 | 125,552.00 | 0.00 | 1,743,609.38 | 97.21 | 94.94 |
| 16 | 2026-11-16 00:00:00 | 2026-11-22 00:00:00 | True | night | 3538 | 2959 | 477.31 | 407,150.14 | 205,204.00 | 24,766.00 | 257,600.00 | -80,419.86 | -22.73 | -25.26 |

---

## 8. Unit Economics by Experiment Group (Since Launch)

| experiment_group | day_night | assigned_customers | orders | active_customers | gross_gmv_inr | aov_inr | discount_inr | delivery_fee_inr | avg_delivery_fee_inr | refunded_gmv_inr | net_revenue_inr | rider_cost_inr | packaging_cost_inr | allocated_night_store_cost_inr | contribution_margin_inr | cm_per_order_inr | cm_per_assigned_customer_inr | cm_refund_adj_inr | cm_refund_adj_per_order_inr | cm_refund_adj_per_assigned_customer_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| control | night | 20902 | 13589 | 4426 | 6,448,561.05 | 474.54 | 149,115.64 | 339,725.00 | 25.00 | 176,362.27 | 1,725,602.99 | 788,162.00 | 95,123.00 | 955,309.47 | -112,991.48 | -8.31 | -5.41 | -151,791.18 | -11.17 | -7.26 |
| free_delivery | night | 21098 | 15754 | 4542 | 7,491,593.21 | 475.54 | 168,963.30 | 0.00 | 0.00 | 202,636.01 | 1,610,978.58 | 913,732.00 | 110,278.00 | 1,105,490.53 | -518,521.94 | -32.91 | -24.58 | -563,101.87 | -35.74 | -26.69 |
| control | day | 20902 | 71512 | 18087 | 41,050,366.22 | 574.03 | 836,080.40 | 1,072,680.00 | 15.00 | 746,905.09 | 9,919,822.88 | 2,489,448.00 | 500,584.00 | 0.00 | 6,929,790.88 | 96.90 | 331.54 | 6,765,471.76 | 94.61 | 323.68 |
| free_delivery | day | 21098 | 72871 | 18265 | 42,013,284.96 | 576.54 | 857,026.42 | 1,093,065.00 | 15.00 | 756,877.66 | 10,147,441.88 | 2,536,822.00 | 510,097.00 | 0.00 | 7,100,522.88 | 97.44 | 336.55 | 6,934,009.79 | 95.15 | 328.66 |

> **Analytical caution**: Fixed store-night costs (`₹2,300/store-night`) are shared across all orders in a store-night regardless of experiment group. When evaluating causal experiment profitability in `reports/experiment_analysis.md`, we report **both** allocated official CM and **variable CM** (excluding shared fixed store cost allocation) so order-share dilution cannot masquerade as real fixed-cost savings.

---

## 9. Financial Reconciliation (All 16 Weeks)

| total_orders | gross_gmv_inr | discount_inr | delivery_fee_inr | net_revenue_inr | net_revenue_recomputed_inr | rider_cost_inr | packaging_cost_inr | packaging_recomputed_inr | spine_rows | zero_order_store_nights | spine_night_store_cost_inr | orders_allocated_night_cost_inr | day_night_cost_leakage | pre_launch_night_cost_leakage | refund_ledger_total_inr | refund_attached_total_inr | total_cm_inr | total_cm_recomputed_inr | total_cm_refund_adj_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 316,981.00 | 179,631,206.20 | 3,707,360.81 | 4,654,295.00 | 43,357,540.99 | 43,357,540.99 | 11,714,970.00 | 2,218,867.00 | 2,218,867.00 | 896.00 | 0.00 | 2,060,800.00 | 2,060,800.00 | 0.00 | 0.00 | 3,374,553.45 | 3,374,553.45 | 27,362,903.99 | 27,362,903.99 | 26,620,502.23 |

Reconciliation checks:
- `net_revenue_matches_formula`: **PASS**
- `packaging_matches_formula`: **PASS**
- `night_store_cost_matches_spine`: **PASS**
- `zero_day_night_cost_leakage`: **PASS**
- `zero_pre_launch_night_cost_leakage`: **PASS**
- `refund_ledger_matches_attached`: **PASS**
- `total_cm_matches_formula`: **PASS**
