-- Q8: What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM clean_delivered_orders
    WHERE is_post_launch AND is_night
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS customers_with_1plus_night_orders,
    COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_night_customers_2plus,
    COUNT(*) FILTER (WHERE night_orders = 1) AS single_night_order_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*), 4) AS night_repeat_rate_pct,
    ROUND(AVG(night_orders), 4) AS avg_night_orders_per_night_customer,
    MAX(night_orders) AS max_night_orders_single_customer
FROM cust_night;
