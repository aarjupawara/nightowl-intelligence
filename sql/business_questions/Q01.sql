-- Q01: How many delivered orders are there after cleaning (all 16 weeks)?
-- Official scope: Deduplicated, non-test DELIVERED orders (2026-08-03 through 2026-11-22 IST).
SELECT
    COUNT(*) AS cleaned_delivered_orders
FROM read_parquet('data/processed/clean_delivered_orders.parquet');
