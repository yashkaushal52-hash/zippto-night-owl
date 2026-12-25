-- Unit Economics: Night vs Day (post-launch, plus pre-launch day context)
WITH spine_total AS (
    SELECT SUM(night_store_cost_total) AS fixed_night_cost
    FROM clean_night_store_spine
),
cs AS (
    SELECT gross_margin_on_goods AS gm_rate
    FROM raw_cost_sheet
)
SELECT
    CASE
        WHEN NOT o.is_post_launch THEN 'pre_launch_day'
        WHEN o.is_night THEN 'post_launch_night'
        ELSE 'post_launch_day'
    END AS segment,
    COUNT(*) AS orders,
    COUNT(DISTINCT o.customer_id) AS active_customers,
    ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(o.discount), 2) AS discount_inr,
    ROUND(SUM(o.delivery_fee), 2) AS delivery_fee_inr,
    ROUND(SUM(o.refund_amount_abs), 2) AS refunded_gmv_inr,
    ROUND(SUM(o.net_revenue), 2) AS net_revenue_inr,
    ROUND(SUM(o.rider_cost), 2) AS rider_cost_inr,
    ROUND(SUM(o.packaging_cost), 2) AS packaging_cost_inr,
    ROUND(
        CASE
            WHEN o.is_post_launch AND o.is_night THEN MAX(s.fixed_night_cost)
            ELSE 0.0
        END,
        2
    ) AS night_store_cost_inr,
    ROUND(SUM(o.contribution_margin), 2) AS contribution_margin_inr,
    ROUND(SUM(o.contribution_margin) / COUNT(*), 2) AS cm_per_order_inr,
    ROUND(SUM(o.contribution_margin) / COUNT(DISTINCT o.customer_id), 2) AS cm_per_active_customer_inr,
    ROUND(SUM(o.contribution_margin_refund_adj), 2) AS cm_refund_adj_inr,
    ROUND(SUM(o.contribution_margin_refund_adj) / COUNT(*), 2) AS cm_refund_adj_per_order_inr,
    ROUND(SUM(o.contribution_margin - o.refund_amount_abs), 2) AS cm_full_refund_stress_inr,
    ROUND(SUM(o.contribution_margin - o.refund_amount_abs) / COUNT(*), 2) AS cm_full_refund_stress_per_order_inr,
    ROUND(SUM(o.net_revenue) / COUNT(*), 2) AS net_revenue_per_order_inr,
    ROUND(SUM(o.rider_cost) / COUNT(*), 2) AS rider_cost_per_order_inr,
    ROUND(SUM(o.packaging_cost) / COUNT(*), 2) AS packaging_cost_per_order_inr,
    ROUND(SUM(o.allocated_night_store_cost) / COUNT(*), 2) AS night_store_cost_per_order_inr
FROM clean_delivered_orders o
CROSS JOIN spine_total s
CROSS JOIN cs
GROUP BY
    CASE
        WHEN NOT o.is_post_launch THEN 'pre_launch_day'
        WHEN o.is_night THEN 'post_launch_night'
        ELSE 'post_launch_day'
    END,
    (o.is_post_launch AND o.is_night)
ORDER BY
    CASE segment
        WHEN 'post_launch_night' THEN 1
        WHEN 'post_launch_day' THEN 2
        ELSE 3
    END;
