-- Unit Economics by Store (since launch, night orders on night-enabled stores & day orders on all stores)
WITH spine_store AS (
    SELECT
        store_id,
        COUNT(*) AS store_nights,
        COUNT(*) FILTER (WHERE is_zero_order_store_night) AS zero_order_store_nights,
        SUM(night_store_cost_total) AS fixed_night_cost
    FROM clean_night_store_spine
    GROUP BY store_id
),
orders_store AS (
    SELECT
        store_id,
        city,
        night_enabled,
        day_night,
        COUNT(*) AS orders,
        SUM(gmv) AS gross_gmv,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(allocated_night_store_cost) AS allocated_night_cost,
        SUM(refund_amount_abs) AS refunded_gmv,
        SUM(contribution_margin) AS cm,
        SUM(contribution_margin_refund_adj) AS cm_refund_adj
    FROM clean_delivered_orders
    WHERE is_post_launch
    GROUP BY store_id, city, night_enabled, day_night
)
SELECT
    o.store_id,
    o.city,
    o.night_enabled,
    o.day_night,
    o.orders,
    COALESCE(CASE WHEN o.day_night = 'night' THEN s.store_nights ELSE 0 END, 0) AS store_nights,
    ROUND(o.orders / NULLIF(CASE WHEN o.day_night = 'night' THEN s.store_nights ELSE 0 END, 0), 2) AS avg_orders_per_night,
    ROUND(o.gross_gmv / o.orders, 2) AS aov_inr,
    ROUND(o.net_revenue, 2) AS net_revenue_inr,
    ROUND(o.rider_cost, 2) AS rider_cost_inr,
    ROUND(o.packaging_cost, 2) AS packaging_cost_inr,
    ROUND(COALESCE(CASE WHEN o.day_night = 'night' THEN s.fixed_night_cost ELSE 0.0 END, 0.0), 2) AS night_store_cost_inr,
    ROUND(o.cm, 2) AS contribution_margin_inr,
    ROUND(o.cm / o.orders, 2) AS cm_per_order_inr,
    ROUND(o.cm_refund_adj / o.orders, 2) AS cm_refund_adj_per_order_inr
FROM orders_store o
LEFT JOIN spine_store s ON o.store_id = s.store_id
ORDER BY o.day_night DESC, cm_per_order_inr ASC, o.store_id;
