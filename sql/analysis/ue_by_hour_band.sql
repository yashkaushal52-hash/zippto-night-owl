-- Unit economics by IST hour band, for all cities and for each city (since launch)
-- Margin build-up per order: GMV -> net revenue after discounts -> minus rider, packaging and night store cost.
-- The night store cost comes from the full store-night spine, so store-nights with no orders would still be charged.
WITH orders_band AS (
    SELECT
        CASE
            WHEN order_hour_ist < 4 THEN '00:00–03:59'
            WHEN order_hour_ist < 6 THEN '04:00–05:59'
            WHEN order_hour_ist < 12 THEN '06:00–11:59'
            WHEN order_hour_ist < 17 THEN '12:00–16:59'
            WHEN order_hour_ist < 22 THEN '17:00–21:59'
            ELSE '22:00–23:59'
        END AS hour_band,
        *
    FROM clean_delivered_orders
    WHERE is_post_launch
),
agg AS (
    SELECT
        hour_band,
        COALESCE(city, 'All cities') AS city,
        COUNT(*) AS orders,
        SUM(gmv) AS gmv,
        SUM(discount) AS discount,
        SUM(delivery_fee) AS delivery_fee,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM orders_band
    GROUP BY GROUPING SETS ((hour_band), (hour_band, city))
),
night_cost AS (
    SELECT COALESCE(city, 'All cities') AS city, SUM(night_store_cost_total) AS fixed_cost
    FROM clean_night_store_spine
    GROUP BY GROUPING SETS ((), (city))
),
costed AS (
    SELECT
        a.*,
        CASE WHEN a.hour_band = '00:00–03:59' THEN n.fixed_cost ELSE 0.0 END AS night_store_cost
    FROM agg a
    JOIN night_cost n USING (city)
)
SELECT
    hour_band,
    city,
    orders,
    ROUND(gmv / orders, 2) AS gmv_per_order_inr,
    ROUND(discount / orders, 2) AS discount_per_order_inr,
    ROUND(delivery_fee / orders, 2) AS delivery_fee_per_order_inr,
    ROUND(net_revenue / orders, 2) AS net_revenue_per_order_inr,
    ROUND(rider_cost / orders, 2) AS rider_cost_per_order_inr,
    ROUND(packaging_cost / orders, 2) AS packaging_cost_per_order_inr,
    ROUND((net_revenue - rider_cost - packaging_cost) / orders, 2) AS variable_cm_per_order_inr,
    ROUND(night_store_cost / orders, 2) AS night_store_cost_per_order_inr,
    ROUND((net_revenue - rider_cost - packaging_cost - night_store_cost) / orders, 2) AS cm_per_order_inr,
    ROUND(net_revenue - rider_cost - packaging_cost - night_store_cost, 2) AS total_cm_inr
FROM costed
ORDER BY CASE WHEN city = 'All cities' THEN 0 ELSE 1 END, city, hour_band;
