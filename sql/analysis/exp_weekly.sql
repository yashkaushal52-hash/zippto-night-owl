-- Experiment Weekly Metrics (Weeks 9-16 post-launch) for novelty & persistence analysis
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM dim_experiment_assignment
    GROUP BY experiment_group
),
weeks AS (
    SELECT DISTINCT
        1 + CAST(FLOOR(DATEDIFF('day', DATE '2026-08-03', CAST(order_date_ist AS DATE)) / 7.0) AS INTEGER) AS week_num,
        MIN(CAST(order_date_ist AS DATE)) AS week_start_date,
        MAX(CAST(order_date_ist AS DATE)) AS week_end_date
    FROM clean_delivered_orders
    WHERE is_post_launch
    GROUP BY 1
),
weekly_orders AS (
    SELECT
        1 + CAST(FLOOR(DATEDIFF('day', DATE '2026-08-03', CAST(order_date_ist AS DATE)) / 7.0) AS INTEGER) AS week_num,
        experiment_group,
        COUNT(*) FILTER (WHERE is_night) AS night_orders,
        COUNT(*) FILTER (WHERE NOT is_night) AS day_orders,
        COUNT(*) AS total_orders,
        COUNT(DISTINCT customer_id) FILTER (WHERE is_night) AS night_active_users,
        SUM(gmv) FILTER (WHERE is_night) AS night_gmv,
        SUM(discount) FILTER (WHERE is_night) AS night_discount,
        SUM(delivery_fee) FILTER (WHERE is_night) AS night_delivery_fee,
        SUM(net_revenue) FILTER (WHERE is_night) AS night_net_revenue,
        SUM(rider_cost) FILTER (WHERE is_night) AS night_rider_cost,
        SUM(packaging_cost) FILTER (WHERE is_night) AS night_packaging_cost,
        SUM(allocated_night_store_cost) FILTER (WHERE is_night) AS night_allocated_store_cost,
        SUM(contribution_margin) FILTER (WHERE is_night) AS night_cm,
        SUM(contribution_margin) AS total_cm
    FROM clean_delivered_orders
    WHERE is_post_launch
    GROUP BY 1, experiment_group
)
SELECT
    w.week_num,
    w.week_start_date,
    w.week_end_date,
    a.experiment_group,
    a.assigned_users,
    COALESCE(wo.night_orders, 0) AS night_orders,
    COALESCE(wo.day_orders, 0) AS day_orders,
    COALESCE(wo.total_orders, 0) AS total_orders,
    COALESCE(wo.night_active_users, 0) AS night_active_users,
    ROUND(COALESCE(wo.night_orders, 0) * 1.0 / a.assigned_users, 6) AS night_orders_per_assigned_user,
    ROUND(COALESCE(wo.night_active_users, 0) * 100.0 / a.assigned_users, 4) AS night_conversion_pct,
    ROUND(COALESCE(wo.night_gmv, 0.0) / NULLIF(wo.night_orders, 0), 2) AS night_aov_inr,
    ROUND(COALESCE(wo.night_delivery_fee, 0.0) / NULLIF(wo.night_orders, 0), 2) AS night_avg_delivery_fee_inr,
    ROUND(COALESCE(wo.night_net_revenue, 0.0) / a.assigned_users, 4) AS night_net_revenue_per_user_inr,
    ROUND(COALESCE(wo.night_cm, 0.0) / a.assigned_users, 4) AS night_cm_per_user_inr,
    ROUND(COALESCE(wo.night_cm, 0.0) / NULLIF(wo.night_orders, 0), 2) AS night_cm_per_order_inr,
    ROUND(COALESCE(wo.total_cm, 0.0) / a.assigned_users, 4) AS total_cm_per_user_inr
FROM weeks w
CROSS JOIN assigned a
LEFT JOIN weekly_orders wo
    ON w.week_num = wo.week_num
   AND a.experiment_group = wo.experiment_group
ORDER BY w.week_num, a.experiment_group;
