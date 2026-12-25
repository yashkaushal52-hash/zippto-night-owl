-- Unit Economics by Experiment Group (since launch, night vs day)
-- Note: Fixed night store cost is shared by store-night across all orders in that store-night.
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_customers
    FROM dim_experiment_assignment
    GROUP BY experiment_group
)
SELECT
    o.experiment_group,
    o.day_night,
    a.assigned_customers,
    COUNT(*) AS orders,
    COUNT(DISTINCT o.customer_id) AS active_customers,
    ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(o.gmv) / COUNT(*), 2) AS aov_inr,
    ROUND(SUM(o.discount), 2) AS discount_inr,
    ROUND(SUM(o.delivery_fee), 2) AS delivery_fee_inr,
    ROUND(SUM(o.delivery_fee) / COUNT(*), 2) AS avg_delivery_fee_inr,
    ROUND(SUM(o.refund_amount_abs), 2) AS refunded_gmv_inr,
    ROUND(SUM(o.net_revenue), 2) AS net_revenue_inr,
    ROUND(SUM(o.rider_cost), 2) AS rider_cost_inr,
    ROUND(SUM(o.packaging_cost), 2) AS packaging_cost_inr,
    ROUND(SUM(o.allocated_night_store_cost), 2) AS allocated_night_store_cost_inr,
    ROUND(SUM(o.contribution_margin), 2) AS contribution_margin_inr,
    ROUND(SUM(o.contribution_margin) / COUNT(*), 2) AS cm_per_order_inr,
    ROUND(SUM(o.contribution_margin) / a.assigned_customers, 2) AS cm_per_assigned_customer_inr,
    ROUND(SUM(o.contribution_margin_refund_adj), 2) AS cm_refund_adj_inr,
    ROUND(SUM(o.contribution_margin_refund_adj) / COUNT(*), 2) AS cm_refund_adj_per_order_inr,
    ROUND(SUM(o.contribution_margin_refund_adj) / a.assigned_customers, 2) AS cm_refund_adj_per_assigned_customer_inr
FROM clean_delivered_orders o
JOIN assigned a ON o.experiment_group = a.experiment_group
WHERE o.is_post_launch
GROUP BY o.experiment_group, o.day_night, a.assigned_customers
ORDER BY o.day_night DESC, o.experiment_group;
