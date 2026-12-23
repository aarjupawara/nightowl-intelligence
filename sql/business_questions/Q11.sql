-- Q11: How many raw rows have timestamps stamped in UTC?
-- Official scope: Raw orders.csv rows BEFORE any deduplication or test-order exclusions.
-- Verified in Phase 1: ISO_UTC_Z suffix matches source_system = 'legacy_pos' 1:1 with zero exceptions.
SELECT
    COUNT(*) AS raw_utc_timestamp_rows
FROM read_csv('data/raw/orders.csv', header = true, all_varchar = true)
WHERE REGEXP_MATCHES(TRIM(created_at), '(Z|\+00:?00)$');
