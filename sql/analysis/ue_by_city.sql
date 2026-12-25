-- Unit Economics by City and Day/Night (since launch)
-- Fixed night store costs come directly from clean_night_store_spine.
WITH spine_city AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        COUNT(*) FILTER (WHERE is_zero_order_store_night) AS zero_order_store_nights,
        SUM(night_store_cost_total) AS fixed_night_cost
    FROM clean_night_store_spine
    GROUP BY city
),
orders_city AS (
    SELECT
        city,
        day_night,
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
    WHERE is_post_launch
    GROUP BY city, day_night
)
SELECT
    o.city,
    o.day_night,
    o.orders,
    o.active_customers,
    CASE WHEN o.day_night = 'night' THEN s.store_nights ELSE 0 END AS store_nights,
    ROUND(o.gross_gmv, 2) AS gross_gmv_inr,
    ROUND(o.gross_gmv / o.orders, 2) AS aov_inr,
    ROUND(o.discount, 2) AS discount_inr,
    ROUND(o.delivery_fee, 2) AS delivery_fee_inr,
    ROUND(o.refunded_gmv, 2) AS refunded_gmv_inr,
    ROUND(o.net_revenue, 2) AS net_revenue_inr,
    ROUND(o.rider_cost, 2) AS rider_cost_inr,
    ROUND(o.packaging_cost, 2) AS packaging_cost_inr,
    ROUND(CASE WHEN o.day_night = 'night' THEN s.fixed_night_cost ELSE 0.0 END, 2) AS night_store_cost_inr,
    ROUND(o.cm, 2) AS contribution_margin_inr,
    ROUND(o.cm / o.orders, 2) AS cm_per_order_inr,
    ROUND(o.cm / o.active_customers, 2) AS cm_per_active_customer_inr,
    ROUND(o.cm_refund_adj, 2) AS cm_refund_adj_inr,
    ROUND(o.cm_refund_adj / o.orders, 2) AS cm_refund_adj_per_order_inr,
    ROUND((o.cm - o.refunded_gmv) / o.orders, 2) AS cm_full_refund_stress_per_order_inr
FROM orders_city o
JOIN spine_city s ON o.city = s.city
ORDER BY o.day_night DESC, cm_per_order_inr ASC, o.city;
