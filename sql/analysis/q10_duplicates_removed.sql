-- Q10: How many duplicate order rows did you remove?
-- Canonical deduplication after city standardization & UTC->IST conversion (0 conflicts).
-- Exact full-row duplicates are reported alongside semantic duplicates from audit_removed_duplicates.
SELECT
    status,
    is_test,
    COUNT(*) AS duplicate_rows_removed
FROM audit_removed_duplicates
GROUP BY GROUPING SETS ((status, is_test), (status), ())
ORDER BY status NULLS LAST, is_test NULLS LAST;
