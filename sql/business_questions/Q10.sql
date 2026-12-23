-- Q10: How many duplicate order rows were removed?
-- Official approved scope (CLN-004): Total excess duplicate rows removed across
-- DELIVERED, CANCELLED, and REFUNDED statuses using normalized business-event fingerprinting
-- (exact raw duplicates + format/source-scrambled semantic duplicates), prior to test-order exclusion.
SELECT
    COUNT(*) AS duplicate_rows_removed
FROM read_parquet('data/quarantine/row_lineage.parquet')
WHERE final_disposition IN ('REMOVED_DUPLICATE_EXACT', 'REMOVED_DUPLICATE_SEMANTIC');
