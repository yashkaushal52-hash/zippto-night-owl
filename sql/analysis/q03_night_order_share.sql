-- Q3: What share of orders since launch are night orders (%)?
-- Night = 00:00 to 03:59:59 IST. Everything else is day.
SELECT
    COUNT(*) AS total_post_launch_orders,
    COUNT(*) FILTER (WHERE is_night) AS night_orders,
    COUNT(*) FILTER (WHERE NOT is_night) AS day_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 4) AS night_order_share_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE NOT is_night) / COUNT(*), 4) AS day_order_share_pct
FROM clean_delivered_orders
WHERE is_post_launch;
