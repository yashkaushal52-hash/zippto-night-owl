-- Pre-launch covariate balance check (Weeks 1-8, before 2026-09-28 00:00 IST)
-- Verifies whether control (20,902) and free_delivery (21,098) differed in baseline behavior prior to launch.
WITH pre_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_orders,
        SUM(gmv) AS pre_gmv,
        SUM(contribution_margin) AS pre_cm
    FROM clean_delivered_orders
    WHERE NOT is_post_launch
    GROUP BY customer_id
)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    COUNT(*) FILTER (WHERE COALESCE(p.pre_orders, 0) >= 1) AS pre_active_users,
    ROUND(100.0 * COUNT(*) FILTER (WHERE COALESCE(p.pre_orders, 0) >= 1) / COUNT(*), 4) AS pre_active_pct,
    SUM(COALESCE(p.pre_orders, 0)) AS pre_total_orders,
    ROUND(AVG(COALESCE(p.pre_orders, 0)), 6) AS pre_orders_per_user,
    ROUND(AVG(COALESCE(p.pre_gmv, 0.0)), 4) AS pre_gmv_per_user_inr,
    ROUND(AVG(COALESCE(p.pre_cm, 0.0)), 4) AS pre_cm_per_user_inr
FROM dim_experiment_assignment e
LEFT JOIN pre_orders p ON e.customer_id = p.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group;
