# Zippto Night Owl — Answers to the 12 Business Questions (Phase 3)

All values are computed directly by executing standalone DuckDB SQL queries in `sql/analysis/` against `data/processed/zippto_night_owl.duckdb`. No numbers are hardcoded.

## Answer Summary Table

| # | Question | Final Answer | SQL Query |
|---|---|---|---|
| Q1 | Delivered orders (all 16 weeks) | **316,981** | `sql/analysis/q01_delivered_orders.sql` |
| Q2 | Net GMV by city since launch (ranked) | **#1 Bengaluru (₹32,123,771.74), #2 Mumbai (₹29,164,027.49), #3 Gurugram (₹17,017,372.66), #4 Hyderabad (₹16,815,852.52)** | `sql/analysis/q02_net_gmv_by_city.sql` |
| Q3 | Night share of orders since launch | **16.8904% (29,343 / 173,726)** | `sql/analysis/q03_night_order_share.sql` |
| Q4 | AOV (GMV) since launch — Night vs Day | **Night: ₹475.08 | Day: ₹575.30** | `sql/analysis/q04_aov_night_vs_day.sql` |
| Q5 | On-time % (delivered <= promised) since launch | **Night: 80.3122% | Day: 66.5840%** | `sql/analysis/q05_on_time_pct.sql` |
| Q6 | Official contribution margin / order since launch | **Night: ₹-21.52 | Day: ₹97.17** | `sql/analysis/q06_contribution_margin_per_order.sql` |
| Q7 | City with most negative CM / night order | **Hyderabad (₹-52.14 / night order)** | `sql/analysis/q07_city_most_negative_night_cm.sql` |
| Q8 | Night repeat rate (2+ of 1+ customers) | **85.7159% (7,687 / 8,968)** | `sql/analysis/q08_night_repeat_rate.sql` |
| Q9 | Refund rate (refunded GMV % of GMV) since launch | **Night: 2.7188% | Day: 1.8104%** | `sql/analysis/q09_refund_rate.sql` |
| Q10 | Duplicate order rows removed | **3,702 (exact: 1,133, semantic: 2,569)** | `sql/analysis/q10_duplicates_removed.sql` |
| Q11 | Raw rows stamped in UTC (`legacy_pos`) | **102,224** | `sql/analysis/q11_raw_utc_rows.sql` |
| Q12 | Night orders / assigned user & % lift | **free_delivery: 0.746706 vs control: 0.650129 (+14.8550%)** | `sql/analysis/q12_experiment_night_orders_per_user.sql` |

---

## Global Definitions Applied
- **Cleaned population**: Non-test, deduplicated `DELIVERED` orders (`316,981` orders, `2026-08-03` to `2026-11-22` IST).
- **Night**: `00:00–03:59:59 IST`. **Day**: all other operating hours (`06:00–23:59:59 IST`; `04:00–05:59 IST` is closed).
- **Since launch**: `created_at_ist >= 2026-09-28 00:00:00` (Weeks 9–16, 56 nights).
- **On-time SLA**: `delivered_minutes <= promised_minutes` (equality counts as on time).
- **Refund attribution**: Linked by stripping `-R` suffix and attributed to the **parent order's** IST timestamp, city, and day/night classification.
- **Costs**: Loaded dynamically from `cost_sheet.json` (`22%` gross margin on goods, `₹7` packaging/order, `₹2,300` per night-enabled store-night) and `cost_rider_by_hour.csv` (joined on `order_hour_ist`).

---

## Q01. How many delivered orders are there after cleaning (all 16 weeks)?

- **SQL**: `sql/analysis/q01_delivered_orders.sql`
- **CSV Result**: `reports/business_question_results/q01_delivered_orders.csv`

| delivered_orders | unique_order_ids | min_created_at_ist | max_created_at_ist | pre_launch_delivered_orders | post_launch_delivered_orders |
| --- | --- | --- | --- | --- | --- |
| 316981 | 316981 | 2026-08-03 06:00:31 | 2026-11-22 23:59:33 | 143255 | 173726 |

**Interpretation**: After removing 3,702 canonical duplicate rows, 900 unique test orders, 8,661 cancelled orders, and separating 10,005 refund rows, **316,981** clean delivered orders remain across `2026-08-03T06:00:31.000` to `2026-11-22T23:59:33.000` IST.

```sql
-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
-- Population: Non-test, deduplicated, DELIVERED orders across 2026-08-03 to 2026-11-22 IST.
SELECT
    COUNT(*) AS delivered_orders,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    MIN(created_at_ist) AS min_created_at_ist,
    MAX(created_at_ist) AS max_created_at_ist,
    COUNT(*) FILTER (WHERE NOT is_post_launch) AS pre_launch_delivered_orders,
    COUNT(*) FILTER (WHERE is_post_launch) AS post_launch_delivered_orders
FROM clean_delivered_orders;
```

---

## Q02. What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.

- **SQL**: `sql/analysis/q02_net_gmv_by_city.sql`
- **CSV Result**: `reports/business_question_results/q02_net_gmv_by_city.csv`

| city_rank | city | orders | gross_gmv_inr | refunded_gmv_inr | net_gmv_inr | share_of_net_gmv_pct |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Bengaluru | 58749 | 32,768,928.70 | 645,156.96 | 32,123,771.74 | 33.77 |
| 2 | Mumbai | 53326 | 29,750,190.00 | 586,162.51 | 29,164,027.49 | 30.66 |
| 3 | Gurugram | 31009 | 17,351,666.92 | 334,294.26 | 17,017,372.66 | 17.89 |
| 4 | Hyderabad | 30642 | 17,133,019.82 | 317,167.30 | 16,815,852.52 | 17.68 |

**Interpretation**: Bengaluru leads post-launch net GMV, followed closely by Mumbai, with Gurugram and Hyderabad each representing roughly one-sixth of total net GMV. Refunds are linked by parent `order_id` and attributed to the parent order's launch window and city.

```sql
-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
-- Population: Post-launch (>= 2026-09-28 00:00 IST) clean delivered orders.
-- Refunds are linked by parent order_id and attributed to parent order's timestamp and city.
SELECT
    DENSE_RANK() OVER (ORDER BY SUM(gmv - refund_amount_abs) DESC) AS city_rank,
    city,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount_abs), 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv - refund_amount_abs), 2) AS net_gmv_inr,
    ROUND(100.0 * SUM(gmv - refund_amount_abs) / SUM(SUM(gmv - refund_amount_abs)) OVER (), 2) AS share_of_net_gmv_pct
FROM clean_delivered_orders
WHERE is_post_launch
GROUP BY city
ORDER BY city_rank;
```

---

## Q03. What share of orders since launch are night orders (%)?

- **SQL**: `sql/analysis/q03_night_order_share.sql`
- **CSV Result**: `reports/business_question_results/q03_night_order_share.csv`

| total_post_launch_orders | night_orders | day_orders | night_order_share_pct | day_order_share_pct |
| --- | --- | --- | --- | --- |
| 173,726.00 | 29,343.00 | 144,383.00 | 16.89 | 83.11 |

**Interpretation**: Night orders (`00:00–03:59 IST`) represent **16.89%** of all post-launch delivered orders, meaning nearly one in six delivered orders since launch arrives during the 4-hour overnight window.

```sql
-- Q3: What share of orders since launch are night orders (%)?
-- Night = 00:00 to 03:59:59 IST. Everything else is day.
SELECT
    COUNT(*) AS total_post_launch_orders,
    COUNT(*) FILTER (WHERE is_night) AS night_orders,
    COUNT(*) FILTER (WHERE NOT is_night) AS day_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 4) AS night_order_share_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE NOT is_night) / COUNT(*), 4) AS day_order_share_pct
FROM clean_delivered_orders
WHERE is_post_launch;
```

---

## Q04. What is the average order value (GMV) of night orders and of day orders since launch?

- **SQL**: `sql/analysis/q04_aov_night_vs_day.sql`
- **CSV Result**: `reports/business_question_results/q04_aov_night_vs_day.csv`

| day_night | orders | gross_gmv_inr | aov_gmv_inr | median_gmv_inr | avg_gmv_after_discount_inr | avg_net_gmv_after_refund_inr |
| --- | --- | --- | --- | --- | --- | --- |
| night | 29343 | 13,940,154.26 | 475.08 | 429.37 | 464.24 | 462.16 |
| day | 144383 | 83,063,651.18 | 575.30 | 519.79 | 563.57 | 564.89 |

**Interpretation**: Night orders carry a **₹100.22 lower AOV** than day orders (₹475.08 vs ₹575.30), compressing the 22% goods margin available to absorb higher night fulfillment costs.

```sql
-- Q4: What is the average order value (GMV) of night orders and of day orders since launch?
-- AOV = SUM(gmv) / COUNT(*) on clean delivered orders since launch.
SELECT
    day_night,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(AVG(gmv), 2) AS aov_gmv_inr,
    ROUND(MEDIAN(gmv), 2) AS median_gmv_inr,
    ROUND(AVG(gmv - discount), 2) AS avg_gmv_after_discount_inr,
    ROUND(AVG(gmv - refund_amount_abs), 2) AS avg_net_gmv_after_refund_inr
FROM clean_delivered_orders
WHERE is_post_launch
GROUP BY day_night
ORDER BY CASE WHEN day_night = 'night' THEN 0 ELSE 1 END;
```

---

## Q05. What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?

- **SQL**: `sql/analysis/q05_on_time_pct.sql`
- **CSV Result**: `reports/business_question_results/q05_on_time_pct.csv`

| day_night | orders | on_time_orders | exact_boundary_orders | late_orders | on_time_pct | strictly_faster_pct | avg_promised_minutes | avg_delivered_minutes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| night | 29343 | 23566 | 2539 | 5777 | 80.31 | 71.66 | 15.00 | 12.51 |
| day | 144383 | 96136 | 15823 | 48247 | 66.58 | 55.62 | 10.00 | 9.12 |

**Interpretation**: Using `delivered_minutes <= promised_minutes` (equality counts as on time), night SLA attainment is **80.31%** vs day **66.58%**. **Important SLA caveat**: this does **not** mean night operations are objectively faster — night carries a looser **15-minute** promise vs day's **10-minute** promise, and average actual delivery time is slower at night (12.51 min night vs 9.12 min day).

```sql
-- Q5: What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?
-- Definition: on-time means delivered_minutes <= promised_minutes (equality counts as on time).
SELECT
    day_night,
    COUNT(*) AS orders,
    COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) AS on_time_orders,
    COUNT(*) FILTER (WHERE delivered_minutes = promised_minutes) AS exact_boundary_orders,
    COUNT(*) FILTER (WHERE delivered_minutes > promised_minutes) AS late_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) / COUNT(*), 4) AS on_time_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes < promised_minutes) / COUNT(*), 4) AS strictly_faster_pct,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_minutes,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_minutes
FROM clean_delivered_orders
WHERE is_post_launch
GROUP BY day_night
ORDER BY CASE WHEN day_night = 'night' THEN 0 ELSE 1 END;
```

---

## Q06. What is the contribution margin per order for night and for day orders since launch (including store-nights with no orders)?

- **SQL**: `sql/analysis/q06_contribution_margin_per_order.sql`
- **CSV Result**: `reports/business_question_results/q06_contribution_margin_per_order.csv`

| day_night | orders | net_revenue_per_order_inr | rider_cost_per_order_inr | packaging_cost_per_order_inr | night_store_cost_per_order_inr | contribution_margin_per_order_inr | cm_per_order_from_allocated_inr | cm_per_order_refund_adj_sensitivity_inr | store_nights_included | zero_order_store_nights |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| night | 29343 | 113.71 | 58.00 | 7 | 70.23 | -21.52 | -21.52 | -24.36 | 896 | 0 |
| day | 144383 | 138.99 | 34.81 | 7 | 0 | 97.17 | 97.17 | 94.88 | 0 | 0 |

**Interpretation**: Night orders lose **₹21.52 per order** on the official formula (vs **+₹97.17 per order** for day). The gap is driven by ₹58 night rider cost (vs ₹34–42 day), ₹70.23 allocated fixed store-night cost across 896 store-nights, and lower night AOV. Zero-order store-nights are included via `clean_night_store_spine` (0 empty store-nights occurred in this dataset).

```sql
-- Q6: What is the contribution margin per order for night and for day orders since launch?
-- Official formula (cost_sheet.json):
--   Net Revenue = gross_margin_on_goods * (GMV - discount) + delivery_fee
--   CM = Net Revenue - rider_cost - packaging_cost - allocated_night_store_cost
-- Includes complete store_id x night_date spine (including zero-order store-nights) for night fixed cost.
WITH spine_total AS (
    SELECT
        COUNT(*) AS total_store_nights,
        COUNT(*) FILTER (WHERE is_zero_order_store_night) AS zero_order_store_nights,
        SUM(night_store_cost_total) AS total_fixed_night_cost
    FROM clean_night_store_spine
),
agg AS (
    SELECT
        day_night,
        COUNT(*) AS orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost,
        SUM(allocated_night_store_cost) AS total_allocated_night_cost,
        SUM(contribution_margin) AS total_cm_from_orders,
        SUM(contribution_margin_refund_adj) AS total_cm_refund_adj
    FROM clean_delivered_orders
    WHERE is_post_launch
    GROUP BY day_night
)
SELECT
    a.day_night,
    a.orders,
    ROUND(a.total_net_revenue / a.orders, 2) AS net_revenue_per_order_inr,
    ROUND(a.total_rider_cost / a.orders, 2) AS rider_cost_per_order_inr,
    ROUND(a.total_packaging_cost / a.orders, 2) AS packaging_cost_per_order_inr,
    ROUND(
        CASE WHEN a.day_night = 'night' THEN s.total_fixed_night_cost ELSE 0.0 END / a.orders,
        2
    ) AS night_store_cost_per_order_inr,
    ROUND(
        (
            a.total_net_revenue
            - a.total_rider_cost
            - a.total_packaging_cost
            - CASE WHEN a.day_night = 'night' THEN s.total_fixed_night_cost ELSE 0.0 END
        ) / a.orders,
        2
    ) AS contribution_margin_per_order_inr,
    ROUND(a.total_cm_from_orders / a.orders, 2) AS cm_per_order_from_allocated_inr,
    ROUND(a.total_cm_refund_adj / a.orders, 2) AS cm_per_order_refund_adj_sensitivity_inr,
    CASE WHEN a.day_night = 'night' THEN s.total_store_nights ELSE 0 END AS store_nights_included,
    CASE WHEN a.day_night = 'night' THEN s.zero_order_store_nights ELSE 0 END AS zero_order_store_nights
FROM agg a
CROSS JOIN spine_total s
ORDER BY CASE WHEN a.day_night = 'night' THEN 0 ELSE 1 END;
```

---

## Q07. Which city has the most negative contribution margin per night order?

- **SQL**: `sql/analysis/q07_city_most_negative_night_cm.sql`
- **CSV Result**: `reports/business_question_results/q07_city_most_negative_night_cm.csv`

| most_negative_rank | city | night_orders | store_nights | zero_order_store_nights | aov_inr | net_revenue_per_order_inr | rider_cost_per_order_inr | packaging_cost_per_order_inr | night_store_cost_per_order_inr | contribution_margin_per_night_order_inr | total_night_cm_inr | cm_per_night_order_refund_adj_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Hyderabad | 5061 | 224 | 0 | 478.21 | 114.65 | 58.00 | 7 | 101.80 | -52.14 | -263,896.17 | -54.67 |
| 2 | Gurugram | 5239 | 224 | 0 | 471.39 | 112.68 | 58.00 | 7 | 98.34 | -50.65 | -265,379.95 | -53.49 |
| 3 | Mumbai | 8973 | 224 | 0 | 472.94 | 113.01 | 58.00 | 7 | 57.42 | -9.41 | -84,421.58 | -12.34 |
| 4 | Bengaluru | 10070 | 224 | 0 | 477.32 | 114.39 | 58.00 | 7 | 51.16 | -1.77 | -17,815.72 | -4.69 |

**Interpretation**: **Hyderabad** has the most negative contribution margin per night order at **₹-52.14**, followed by Gurugram (₹-50.65). With 4 night-enabled stores per city incurring identical fixed store-night costs, lower order density pushes fixed cost per order to ₹101.80 in Hyderabad.

```sql
-- Q7: Which city has the most negative contribution margin per night order?
-- Uses complete store_id x night_date spine grouped by city so zero-order store-nights are included.
WITH spine_city AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        COUNT(*) FILTER (WHERE is_zero_order_store_night) AS zero_order_store_nights,
        SUM(night_store_cost_total) AS fixed_night_store_cost
    FROM clean_night_store_spine
    GROUP BY city
),
orders_city AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(gmv) AS gross_gmv,
        SUM(discount) AS total_discount,
        SUM(delivery_fee) AS total_delivery_fee,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost,
        SUM(contribution_margin_refund_adj) AS total_cm_refund_adj
    FROM clean_delivered_orders
    WHERE is_post_launch AND is_night
    GROUP BY city
)
SELECT
    DENSE_RANK() OVER (
        ORDER BY (o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - s.fixed_night_store_cost) / o.night_orders ASC
    ) AS most_negative_rank,
    o.city,
    o.night_orders,
    s.store_nights,
    s.zero_order_store_nights,
    ROUND(o.gross_gmv / o.night_orders, 2) AS aov_inr,
    ROUND(o.total_net_revenue / o.night_orders, 2) AS net_revenue_per_order_inr,
    ROUND(o.total_rider_cost / o.night_orders, 2) AS rider_cost_per_order_inr,
    ROUND(o.total_packaging_cost / o.night_orders, 2) AS packaging_cost_per_order_inr,
    ROUND(s.fixed_night_store_cost / o.night_orders, 2) AS night_store_cost_per_order_inr,
    ROUND(
        (o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - s.fixed_night_store_cost) / o.night_orders,
        2
    ) AS contribution_margin_per_night_order_inr,
    ROUND(o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - s.fixed_night_store_cost, 2) AS total_night_cm_inr,
    ROUND(o.total_cm_refund_adj / o.night_orders, 2) AS cm_per_night_order_refund_adj_inr
FROM orders_city o
JOIN spine_city s ON o.city = s.city
ORDER BY contribution_margin_per_night_order_inr ASC;
```

---

## Q08. What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?

- **SQL**: `sql/analysis/q08_night_repeat_rate.sql`
- **CSV Result**: `reports/business_question_results/q08_night_repeat_rate.csv`

| customers_with_1plus_night_orders | repeat_night_customers_2plus | single_night_order_customers | night_repeat_rate_pct | avg_night_orders_per_night_customer | max_night_orders_single_customer |
| --- | --- | --- | --- | --- | --- |
| 8,968.00 | 7,687.00 | 1,281.00 | 85.72 | 3.272 | 11.00 |

**Interpretation**: Of 8,968 customers placing at least one night order since launch, **7,687 (85.72%)** placed 2 or more night orders (mean 3.27 night orders per night customer).

```sql
-- Q8: What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM clean_delivered_orders
    WHERE is_post_launch AND is_night
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS customers_with_1plus_night_orders,
    COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_night_customers_2plus,
    COUNT(*) FILTER (WHERE night_orders = 1) AS single_night_order_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*), 4) AS night_repeat_rate_pct,
    ROUND(AVG(night_orders), 4) AS avg_night_orders_per_night_customer,
    MAX(night_orders) AS max_night_orders_single_customer
FROM cust_night;
```

---

## Q09. What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?

- **SQL**: `sql/analysis/q09_refund_rate.sql`
- **CSV Result**: `reports/business_question_results/q09_refund_rate.csv`

| day_night | orders | refunded_orders | refunded_order_rate_pct | gross_gmv_inr | refunded_gmv_inr | refund_gmv_rate_pct |
| --- | --- | --- | --- | --- | --- | --- |
| night | 29343 | 1357 | 4.6246 | 13,940,154.26 | 378,998.28 | 2.7188 |
| day | 144383 | 4320 | 2.992 | 83,063,651.18 | 1,503,782.75 | 1.8104 |

**Interpretation**: Night orders exhibit a **2.72%** GMV refund rate (4.62% of orders refunded) vs **1.81%** for day orders (2.99% of orders refunded) — more than **1.5×** the day rate. Attributing refunds to parent orders avoids distortion from the +6.0h refund lag.

```sql
-- Q9: What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?
-- Refunds are linked to parent order_id and attributed to parent order's IST date & day/night bucket.
SELECT
    day_night,
    COUNT(*) AS orders,
    COUNT(*) FILTER (WHERE has_refund) AS refunded_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE has_refund) / COUNT(*), 4) AS refunded_order_rate_pct,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount_abs), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount_abs) / SUM(gmv), 4) AS refund_gmv_rate_pct
FROM clean_delivered_orders
WHERE is_post_launch
GROUP BY day_night
ORDER BY CASE WHEN day_night = 'night' THEN 0 ELSE 1 END;
```

---

## Q10. How many duplicate order rows did you remove?

- **SQL**: `sql/analysis/q10_duplicates_removed.sql`
- **CSV Result**: `reports/business_question_results/q10_duplicates_removed.csv`

| status | is_test | duplicate_rows_removed |
| --- | --- | --- |
| CANCELLED | False | 101 |
| CANCELLED | True | 1 |
| CANCELLED | ALL | 102 |
| DELIVERED | False | 3461 |
| DELIVERED | True | 16 |
| DELIVERED | ALL | 3477 |
| REFUNDED | False | 123 |
| REFUNDED | ALL | 123 |
| ALL | ALL | 3702 |

**Interpretation**: Canonical deduplication (after city standardization & UTC→IST conversion) removed **3,702** duplicate rows (1,133 exact full-row duplicates + 2,569 semantic duplicates differing in city spelling and/or UTC-IST representation), with **0** business-field conflicts.

```sql
-- Q10: How many duplicate order rows did you remove?
-- Canonical deduplication after city standardization & UTC->IST conversion (0 conflicts).
-- Exact full-row duplicates are reported alongside semantic duplicates from audit_removed_duplicates.
SELECT
    status,
    is_test,
    COUNT(*) AS duplicate_rows_removed
FROM audit_removed_duplicates
GROUP BY GROUPING SETS ((status, is_test), (status), ())
ORDER BY status NULLS LAST, is_test NULLS LAST;
```

---

## Q11. How many raw rows have timestamps stamped in UTC?

- **SQL**: `sql/analysis/q11_raw_utc_rows.sql`
- **CSV Result**: `reports/business_question_results/q11_raw_utc_rows.csv`

| status | is_test | raw_utc_rows | rows_with_z_suffix |
| --- | --- | --- | --- |
| CANCELLED | False | 2634 | 2634 |
| CANCELLED | True | 10 | 10 |
| CANCELLED | ALL | 2644 | 2644 |
| DELIVERED | False | 96340 | 96340 |
| DELIVERED | True | 244 | 244 |
| DELIVERED | ALL | 96584 | 96584 |
| REFUNDED | False | 2996 | 2996 |
| REFUNDED | ALL | 2996 | 2996 |
| ALL | ALL | 102224 | 102224 |

**Interpretation**: Exactly **102,224** raw rows in `orders.csv` carry UTC timestamps (`source_system = 'legacy_pos'`, ISO-8601 ending in `'Z'`). This matches the exact raw row count (including duplicates and test orders), not unique orders.

```sql
-- Q11: How many raw rows have timestamps stamped in UTC?
-- Exact 1:1 correspondence between source_system = 'legacy_pos' and trailing 'Z' ISO-8601 timestamps.
SELECT
    status,
    is_test,
    COUNT(*) AS raw_utc_rows,
    COUNT(*) FILTER (WHERE created_at LIKE '%Z') AS rows_with_z_suffix
FROM raw_orders
WHERE source_system = 'legacy_pos'
GROUP BY GROUPING SETS ((status, is_test), (status), ())
ORDER BY status NULLS LAST, is_test NULLS LAST;
```

---

## Q12. Experiment: how many night orders per assigned user did free_delivery and control place since launch, and what is the % lift?

- **SQL**: `sql/analysis/q12_experiment_night_orders_per_user.sql`
- **CSV Result**: `reports/business_question_results/q12_experiment_night_orders_per_user.csv`

| experiment_group | assigned_users | total_night_orders | users_with_night_order | night_conversion_pct | night_orders_per_assigned_user | abs_diff_vs_control | pct_lift_vs_control |
| --- | --- | --- | --- | --- | --- | --- | --- |
| control | 20902 | 13,589.00 | 4426 | 21.18 | 0.6501 | 0 | 0 |
| free_delivery | 21098 | 15,754.00 | 4542 | 21.53 | 0.7467 | 0.0966 | 14.86 |

**Interpretation**: Across all 42,000 assigned users (including zero-order users), `free_delivery` placed **0.746706** night orders/user (15,754 / 21,098) vs `control` **0.650129** (13,589 / 20,902) — a **+14.8550% lift**. See `reports/experiment_analysis.md` for SRM diagnostics, confidence intervals, cannibalization, and profitability.

```sql
-- Q12: Experiment: how many night orders per assigned user did free_delivery and control place since launch, and what is the % lift?
-- Denominator includes ALL 42,000 assigned users (including zero-order users).
WITH user_night AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(COUNT(o.order_id), 0) AS night_orders
    FROM dim_experiment_assignment e
    LEFT JOIN clean_delivered_orders o
        ON e.customer_id = o.customer_id
       AND o.is_post_launch
       AND o.is_night
    GROUP BY e.customer_id, e.experiment_group
),
grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders) AS night_orders_per_assigned_user,
        COUNT(*) FILTER (WHERE night_orders >= 1) AS users_with_night_order,
        100.0 * COUNT(*) FILTER (WHERE night_orders >= 1) / COUNT(*) AS night_conversion_pct
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.total_night_orders,
    g.users_with_night_order,
    ROUND(g.night_conversion_pct, 4) AS night_conversion_pct,
    ROUND(g.night_orders_per_assigned_user, 6) AS night_orders_per_assigned_user,
    ROUND(
        g.night_orders_per_assigned_user - MAX(CASE WHEN g.experiment_group = 'control' THEN g.night_orders_per_assigned_user END) OVER (),
        6
    ) AS abs_diff_vs_control,
    ROUND(
        100.0 * (
            g.night_orders_per_assigned_user
            / MAX(CASE WHEN g.experiment_group = 'control' THEN g.night_orders_per_assigned_user END) OVER ()
            - 1.0
        ),
        4
    ) AS pct_lift_vs_control
FROM grp g
ORDER BY CASE WHEN g.experiment_group = 'control' THEN 0 ELSE 1 END;
```

---
