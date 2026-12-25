-- Q12: Experiment: how many night orders per assigned user did free_delivery and control place since launch, and what is the % lift?
-- Denominator includes ALL 42,000 assigned users (including zero-order users).
WITH user_night AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(COUNT(o.order_id), 0) AS night_orders
    FROM dim_experiment_assignment e
    LEFT JOIN clean_delivered_orders o
        ON e.customer_id = o.customer_id
       AND o.is_post_launch
       AND o.is_night
    GROUP BY e.customer_id, e.experiment_group
),
grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders) AS night_orders_per_assigned_user,
        COUNT(*) FILTER (WHERE night_orders >= 1) AS users_with_night_order,
        100.0 * COUNT(*) FILTER (WHERE night_orders >= 1) / COUNT(*) AS night_conversion_pct
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.total_night_orders,
    g.users_with_night_order,
    ROUND(g.night_conversion_pct, 4) AS night_conversion_pct,
    ROUND(g.night_orders_per_assigned_user, 6) AS night_orders_per_assigned_user,
    ROUND(
        g.night_orders_per_assigned_user - MAX(CASE WHEN g.experiment_group = 'control' THEN g.night_orders_per_assigned_user END) OVER (),
        6
    ) AS abs_diff_vs_control,
    ROUND(
        100.0 * (
            g.night_orders_per_assigned_user
            / MAX(CASE WHEN g.experiment_group = 'control' THEN g.night_orders_per_assigned_user END) OVER ()
            - 1.0
        ),
        6
    ) AS pct_lift_vs_control
FROM grp g
ORDER BY CASE WHEN g.experiment_group = 'control' THEN 0 ELSE 1 END;
