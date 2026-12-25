-- Q5: What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?
-- Definition: on-time means delivered_minutes <= promised_minutes (equality counts as on time).
SELECT
    day_night,
    COUNT(*) AS orders,
    COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) AS on_time_orders,
    COUNT(*) FILTER (WHERE delivered_minutes = promised_minutes) AS exact_boundary_orders,
    COUNT(*) FILTER (WHERE delivered_minutes > promised_minutes) AS late_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) / COUNT(*), 4) AS on_time_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes < promised_minutes) / COUNT(*), 4) AS strictly_faster_pct,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_minutes,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_minutes
FROM clean_delivered_orders
WHERE is_post_launch
GROUP BY day_night
ORDER BY CASE WHEN day_night = 'night' THEN 0 ELSE 1 END;
