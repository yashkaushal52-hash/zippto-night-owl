-- Zippto Night Owl: Reusable DuckDB SQL cleaning & reconciliation reference
-- Expects raw tables registered by src.ingestion.register_raw_tables_duckdb():
--   raw_orders, raw_customers, raw_stores, raw_riders,
--   raw_experiment_assignment, raw_cost_rider_by_hour, raw_cost_sheet

-- 1. Standardize city names and convert legacy_pos UTC timestamps to IST (+05:30)
CREATE OR REPLACE VIEW v_orders_normalized AS
SELECT
    row_number() OVER () AS raw_row_num,
    order_id,
    customer_id,
    store_id,
    rider_id,
    city AS city_raw,
    CASE lower(trim(city))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr' THEN 'Bengaluru'
        WHEN 'mumbai' THEN 'Mumbai'
        WHEN 'bombay' THEN 'Mumbai'
        WHEN 'mum' THEN 'Mumbai'
        WHEN 'gurugram' THEN 'Gurugram'
        WHEN 'gurgaon' THEN 'Gurugram'
        WHEN 'ggn' THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd' THEN 'Hyderabad'
        ELSE NULL
    END AS city,
    created_at,
    source_system,
    (source_system = 'legacy_pos') AS is_utc_raw,
    CASE
        WHEN source_system = 'legacy_pos'
            THEN strptime(replace(created_at, 'Z', ''), '%Y-%m-%dT%H:%M:%S') + INTERVAL 330 MINUTE
        WHEN source_system = 'app'
            THEN strptime(created_at, '%Y-%m-%d %H:%M:%S')
        ELSE NULL
    END AS created_at_ist,
    status,
    gmv,
    discount,
    delivery_fee,
    coalesce(trim(promo_code), '') AS promo_code_norm,
    promised_minutes,
    delivered_minutes,
    is_test
FROM raw_orders;

-- 2. Canonical deduplication on order_id (preferring app / native IST & exact city)
CREATE OR REPLACE VIEW v_orders_deduped AS
SELECT * EXCLUDE (rn)
FROM (
    SELECT
        *,
        row_number() OVER (
            PARTITION BY order_id
            ORDER BY
                CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                CASE WHEN city_raw = city THEN 0 ELSE 1 END,
                raw_row_num
        ) AS rn
    FROM v_orders_normalized
)
WHERE rn = 1;

-- 3. Non-test delivered orders with operational time flags
CREATE OR REPLACE VIEW v_sql_delivered_orders AS
SELECT
    o.*,
    CAST(o.created_at_ist AS DATE) AS order_date_ist,
    EXTRACT(hour FROM o.created_at_ist)::INTEGER AS order_hour_ist,
    (EXTRACT(hour FROM o.created_at_ist) >= 0 AND EXTRACT(hour FROM o.created_at_ist) < 4) AS is_night,
    (o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS is_post_launch,
    (o.delivered_minutes <= o.promised_minutes) AS is_on_time,
    s.night_enabled,
    e.experiment_group,
    rc.rider_cost_per_order AS rider_cost
FROM v_orders_deduped o
LEFT JOIN raw_stores s ON o.store_id = s.store_id
LEFT JOIN raw_experiment_assignment e ON o.customer_id = e.customer_id
LEFT JOIN raw_cost_rider_by_hour rc ON EXTRACT(hour FROM o.created_at_ist)::INTEGER = rc.hour
WHERE NOT o.is_test
  AND o.status = 'DELIVERED';

-- 4. Refund ledger linked to parent orders via '-R' removal (aggregated 1:1 per parent)
CREATE OR REPLACE VIEW v_sql_refunds_by_order AS
SELECT
    replace(order_id, '-R', '') AS parent_order_id,
    COUNT(*) AS refund_txn_count,
    SUM(gmv) AS refund_gmv_signed,
    SUM(ABS(gmv)) AS refund_amount_abs
FROM v_orders_deduped
WHERE NOT is_test
  AND status = 'REFUNDED'
GROUP BY 1;

-- 5. Complete store_id x night_date spine (includes zero-order store-nights)
CREATE OR REPLACE VIEW v_sql_night_store_spine AS
WITH bounds AS (
    SELECT
        GREATEST(DATE '2026-09-28', MIN(order_date_ist)) AS min_date,
        MAX(order_date_ist) AS max_date
    FROM v_sql_delivered_orders
    WHERE is_post_launch
),
dates AS (
    SELECT CAST(d.generate_series AS DATE) AS night_date_ist
    FROM bounds, generate_series(bounds.min_date, bounds.max_date, INTERVAL 1 DAY) AS d
),
night_stores AS (
    SELECT store_id, city
    FROM raw_stores
    WHERE night_enabled
),
order_counts AS (
    SELECT store_id, order_date_ist AS night_date_ist, COUNT(*) AS night_order_count
    FROM v_sql_delivered_orders
    WHERE is_post_launch AND is_night
    GROUP BY 1, 2
),
cost AS (
    SELECT night_store_cost_per_store_per_night_inr AS store_night_cost
    FROM raw_cost_sheet
)
SELECT
    ns.store_id,
    ns.city,
    d.night_date_ist,
    COALESCE(oc.night_order_count, 0) AS night_order_count,
    c.store_night_cost,
    CASE
        WHEN COALESCE(oc.night_order_count, 0) > 0
            THEN c.store_night_cost / oc.night_order_count
        ELSE 0.0
    END AS allocated_night_store_cost_per_order
FROM night_stores ns
CROSS JOIN dates d
CROSS JOIN cost c
LEFT JOIN order_counts oc
    ON ns.store_id = oc.store_id
   AND d.night_date_ist = oc.night_date_ist;
