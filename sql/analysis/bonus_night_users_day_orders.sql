-- Bonus: do night users order more during the day too?
-- One row per assigned customer. A night user placed at least one night order since launch.
-- There were no night orders before launch, so every pre-launch order is a day order.
SELECT
    e.customer_id,
    COUNT(*) FILTER (WHERE o.is_night) > 0 AS is_night_user,
    COUNT(*) FILTER (WHERE NOT o.is_night AND NOT o.is_post_launch) AS day_orders_before,
    COUNT(*) FILTER (WHERE NOT o.is_night AND o.is_post_launch) AS day_orders_after
FROM dim_experiment_assignment e
LEFT JOIN clean_delivered_orders o ON o.customer_id = e.customer_id
GROUP BY e.customer_id
ORDER BY e.customer_id;
