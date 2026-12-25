-- Experiment Results by City (post-launch, includes zero-order assigned users)
WITH user_city AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        c.city AS customer_city,
        COUNT(o.order_id) FILTER (WHERE o.is_night) AS night_orders,
        COUNT(o.order_id) AS total_orders,
        COALESCE(SUM(o.contribution_margin) FILTER (WHERE o.is_night), 0.0) AS night_cm,
        COALESCE(SUM(o.contribution_margin), 0.0) AS total_cm,
        COALESCE(SUM(o.net_revenue) FILTER (WHERE o.is_night), 0.0) AS night_net_revenue
    FROM dim_experiment_assignment e
    JOIN dim_customers c ON e.customer_id = c.customer_id
    LEFT JOIN clean_delivered_orders o
        ON e.customer_id = o.customer_id
       AND o.is_post_launch
    GROUP BY e.customer_id, e.experiment_group, c.city
)
SELECT
    customer_city AS city,
    experiment_group,
    COUNT(*) AS assigned_users,
    COUNT(*) FILTER (WHERE night_orders >= 1) AS night_converted_users,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 1) / COUNT(*), 4) AS night_conversion_pct,
    SUM(night_orders) AS night_orders,
    ROUND(AVG(night_orders), 6) AS night_orders_per_user,
    ROUND(SUM(night_net_revenue) / COUNT(*), 4) AS night_net_rev_per_user_inr,
    ROUND(SUM(night_cm) / COUNT(*), 4) AS night_cm_per_user_inr,
    ROUND(SUM(total_cm) / COUNT(*), 4) AS total_cm_per_user_inr
FROM user_city
GROUP BY customer_city, experiment_group
ORDER BY customer_city, experiment_group;
