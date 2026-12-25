-- Q11: How many raw rows have timestamps stamped in UTC?
-- Exact 1:1 correspondence between source_system = 'legacy_pos' and trailing 'Z' ISO-8601 timestamps.
SELECT
    status,
    is_test,
    COUNT(*) AS raw_utc_rows,
    COUNT(*) FILTER (WHERE created_at LIKE '%Z') AS rows_with_z_suffix
FROM raw_orders
WHERE source_system = 'legacy_pos'
GROUP BY GROUPING SETS ((status, is_test), (status), ())
ORDER BY status NULLS LAST, is_test NULLS LAST;
