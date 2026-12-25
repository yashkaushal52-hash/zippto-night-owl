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
