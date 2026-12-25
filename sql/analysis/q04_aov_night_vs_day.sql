-- Q4: What is the average order value (GMV) of night orders and of day orders since launch?
-- AOV = SUM(gmv) / COUNT(*) on clean delivered orders since launch.
SELECT
    day_night,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(AVG(gmv), 2) AS aov_gmv_inr,
    ROUND(MEDIAN(gmv), 2) AS median_gmv_inr,
    ROUND(AVG(gmv - discount), 2) AS avg_gmv_after_discount_inr,
    ROUND(AVG(gmv - refund_amount_abs), 2) AS avg_net_gmv_after_refund_inr
FROM clean_delivered_orders
WHERE is_post_launch
GROUP BY day_night
ORDER BY CASE WHEN day_night = 'night' THEN 0 ELSE 1 END;
