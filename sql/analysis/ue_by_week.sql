-- Unit Economics by Week (all 16 weeks, split by day_night)
-- Week 1 starts Monday 2026-08-03 IST; Week 9 starts Monday 2026-09-28 IST (launch).
WITH spine_week AS (
    SELECT
        1 + CAST(FLOOR(DATEDIFF('day', DATE '2026-08-03', CAST(night_date_ist AS DATE)) / 7.0) AS INTEGER) AS week_num,
        COUNT(*) AS store_nights,
        SUM(night_store_cost_total) AS fixed_night_cost
    FROM clean_night_store_spine
    GROUP BY 1
),
orders_week AS (
    SELECT
        1 + CAST(FLOOR(DATEDIFF('day', DATE '2026-08-03', CAST(order_date_ist AS DATE)) / 7.0) AS INTEGER) AS week_num,
        MIN(CAST(order_date_ist AS DATE)) AS week_start_date,
        MAX(CAST(order_date_ist AS DATE)) AS week_end_date,
        day_night,
        is_post_launch,
        COUNT(*) AS orders,
        COUNT(DISTINCT customer_id) AS active_customers,
        SUM(gmv) AS gross_gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,
        SUM(refund_amount_abs) AS refunded_gmv,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(allocated_night_store_cost) AS allocated_night_cost,
        SUM(contribution_margin) AS cm,
        SUM(contribution_margin_refund_adj) AS cm_refund_adj
    FROM clean_delivered_orders
    GROUP BY 1, day_night, is_post_launch
)
SELECT
    o.week_num,
    o.week_start_date,
    o.week_end_date,
    o.is_post_launch,
    o.day_night,
    o.orders,
    o.active_customers,
    ROUND(o.gross_gmv / o.orders, 2) AS aov_inr,
    ROUND(o.net_revenue, 2) AS net_revenue_inr,
    ROUND(o.rider_cost, 2) AS rider_cost_inr,
    ROUND(o.packaging_cost, 2) AS packaging_cost_inr,
    ROUND(CASE WHEN o.day_night = 'night' THEN COALESCE(s.fixed_night_cost, 0.0) ELSE 0.0 END, 2) AS night_store_cost_inr,
    ROUND(o.cm, 2) AS contribution_margin_inr,
    ROUND(o.cm / o.orders, 2) AS cm_per_order_inr,
    ROUND(o.cm_refund_adj / o.orders, 2) AS cm_refund_adj_per_order_inr
FROM orders_week o
LEFT JOIN spine_week s ON o.week_num = s.week_num
ORDER BY o.week_num, o.day_night;
