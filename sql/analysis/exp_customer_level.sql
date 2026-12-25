-- Experiment Customer-Level Table (ALL 42,000 assigned users, including zero-order users)
-- Post-launch period: >= 2026-09-28 00:00 IST.
-- Preserves both NIGHT-only and TOTAL (night + day) metrics to detect cannibalization.
WITH post_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS total_orders,
        COUNT(*) FILTER (WHERE is_night) AS night_orders,
        COUNT(*) FILTER (WHERE NOT is_night) AS day_orders,
        SUM(gmv) AS total_gmv,
        SUM(gmv) FILTER (WHERE is_night) AS night_gmv,
        SUM(discount) AS total_discount,
        SUM(discount) FILTER (WHERE is_night) AS night_discount,
        SUM(delivery_fee) AS total_delivery_fee,
        SUM(delivery_fee) FILTER (WHERE is_night) AS night_delivery_fee,
        SUM(refund_amount_abs) AS total_refund_gmv,
        SUM(refund_amount_abs) FILTER (WHERE is_night) AS night_refund_gmv,
        SUM(net_revenue) AS total_net_revenue,
        SUM(net_revenue) FILTER (WHERE is_night) AS night_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(rider_cost) FILTER (WHERE is_night) AS night_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost,
        SUM(packaging_cost) FILTER (WHERE is_night) AS night_packaging_cost,
        SUM(allocated_night_store_cost) AS total_allocated_night_store_cost,
        SUM(contribution_margin) AS total_cm,
        SUM(contribution_margin) FILTER (WHERE is_night) AS night_cm,
        SUM(contribution_margin_refund_adj) AS total_cm_refund_adj,
        SUM(contribution_margin_refund_adj) FILTER (WHERE is_night) AS night_cm_refund_adj
    FROM clean_delivered_orders
    WHERE is_post_launch
    GROUP BY customer_id
)
SELECT
    e.customer_id,
    e.experiment_group,
    e.assigned_at,
    c.city AS customer_city,
    c.signup_date,
    COALESCE(p.total_orders, 0) AS total_orders,
    COALESCE(p.night_orders, 0) AS night_orders,
    COALESCE(p.day_orders, 0) AS day_orders,
    CASE WHEN COALESCE(p.total_orders, 0) >= 1 THEN 1 ELSE 0 END AS converted_any,
    CASE WHEN COALESCE(p.night_orders, 0) >= 1 THEN 1 ELSE 0 END AS converted_night,
    CASE WHEN COALESCE(p.night_orders, 0) >= 2 THEN 1 ELSE 0 END AS repeat_night,
    COALESCE(p.total_gmv, 0.0) AS total_gmv,
    COALESCE(p.night_gmv, 0.0) AS night_gmv,
    COALESCE(p.total_discount, 0.0) AS total_discount,
    COALESCE(p.night_discount, 0.0) AS night_discount,
    COALESCE(p.total_delivery_fee, 0.0) AS total_delivery_fee,
    COALESCE(p.night_delivery_fee, 0.0) AS night_delivery_fee,
    COALESCE(p.total_refund_gmv, 0.0) AS total_refund_gmv,
    COALESCE(p.night_refund_gmv, 0.0) AS night_refund_gmv,
    COALESCE(p.total_net_revenue, 0.0) AS total_net_revenue,
    COALESCE(p.night_net_revenue, 0.0) AS night_net_revenue,
    COALESCE(p.total_rider_cost, 0.0) AS total_rider_cost,
    COALESCE(p.night_rider_cost, 0.0) AS night_rider_cost,
    COALESCE(p.total_packaging_cost, 0.0) AS total_packaging_cost,
    COALESCE(p.night_packaging_cost, 0.0) AS night_packaging_cost,
    COALESCE(p.total_allocated_night_store_cost, 0.0) AS total_allocated_night_store_cost,
    COALESCE(p.total_cm, 0.0) AS total_cm,
    COALESCE(p.night_cm, 0.0) AS night_cm,
    COALESCE(p.total_cm_refund_adj, 0.0) AS total_cm_refund_adj,
    COALESCE(p.night_cm_refund_adj, 0.0) AS night_cm_refund_adj
FROM dim_experiment_assignment e
JOIN dim_customers c ON e.customer_id = c.customer_id
LEFT JOIN post_orders p ON e.customer_id = p.customer_id
ORDER BY e.customer_id;
