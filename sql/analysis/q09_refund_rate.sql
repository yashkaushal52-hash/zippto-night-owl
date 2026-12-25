-- Q9: What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?
-- Refunds are linked to parent order_id and attributed to parent order's IST date & day/night bucket.
SELECT
    day_night,
    COUNT(*) AS orders,
    COUNT(*) FILTER (WHERE has_refund) AS refunded_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE has_refund) / COUNT(*), 4) AS refunded_order_rate_pct,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount_abs), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount_abs) / SUM(gmv), 4) AS refund_gmv_rate_pct
FROM clean_delivered_orders
WHERE is_post_launch
GROUP BY day_night
ORDER BY CASE WHEN day_night = 'night' THEN 0 ELSE 1 END;
