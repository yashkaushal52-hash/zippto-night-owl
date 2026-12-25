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
