-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
-- Population: Post-launch (>= 2026-09-28 00:00 IST) clean delivered orders.
-- Refunds are linked by parent order_id and attributed to parent order's timestamp and city.
SELECT
    DENSE_RANK() OVER (ORDER BY SUM(gmv - refund_amount_abs) DESC) AS city_rank,
    city,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount_abs), 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv - refund_amount_abs), 2) AS net_gmv_inr,
    ROUND(100.0 * SUM(gmv - refund_amount_abs) / SUM(SUM(gmv - refund_amount_abs)) OVER (), 2) AS share_of_net_gmv_pct
FROM clean_delivered_orders
WHERE is_post_launch
GROUP BY city
ORDER BY city_rank;
