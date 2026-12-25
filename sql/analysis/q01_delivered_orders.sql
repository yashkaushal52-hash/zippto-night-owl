-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
-- Population: Non-test, deduplicated, DELIVERED orders across 2026-08-03 to 2026-11-22 IST.
SELECT
    COUNT(*) AS delivered_orders,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    MIN(created_at_ist) AS min_created_at_ist,
    MAX(created_at_ist) AS max_created_at_ist,
    COUNT(*) FILTER (WHERE NOT is_post_launch) AS pre_launch_delivered_orders,
    COUNT(*) FILTER (WHERE is_post_launch) AS post_launch_delivered_orders
FROM clean_delivered_orders;
