-- Bonus: weekly night orders and variable margin by experiment group, the input to the 4-week forecast
SELECT
    1 + DATEDIFF('day', DATE '2026-08-03', CAST(order_date_ist AS DATE)) // 7 AS week_num,
    experiment_group,
    COUNT(*) AS night_orders,
    SUM(net_revenue - rider_cost - packaging_cost) AS variable_cm_inr
FROM clean_delivered_orders
WHERE is_post_launch AND is_night
GROUP BY 1, 2
ORDER BY 1, 2;
