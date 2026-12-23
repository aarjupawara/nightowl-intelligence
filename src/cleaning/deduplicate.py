"""Deterministic semantic duplicate detection & survivor selection (never order_id alone)."""

from __future__ import annotations

import duckdb


def run_semantic_deduplication(
    con: duckdb.DuckDBPyConnection,
    norm_table: str = "stg_normalized_orders",
    out_table: str = "stg_deduped_orders",
) -> None:
    """Classify exact duplicates, semantic duplicates, and conflicting business events.

    Key insight verified in Phase 1: duplicate pairs share (order_id, status) and identical
    normalized business attributes, while scrambling raw city spelling, timestamp format,
    and source_system. True conflicts (same (order_id, status), different business fingerprint)
    are NEVER silently collapsed — they are flagged for quarantine.
    """
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE {out_table} AS
        WITH fingerprinted AS (
            SELECT
                *,
                -- Exact raw 15-column fingerprint
                SHA256(CONCAT_WS('||',
                    COALESCE(raw_order_id, '<NULL>'),
                    COALESCE(raw_customer_id, '<NULL>'),
                    COALESCE(raw_store_id, '<NULL>'),
                    COALESCE(raw_rider_id, '<NULL>'),
                    COALESCE(raw_city, '<NULL>'),
                    COALESCE(raw_created_at, '<NULL>'),
                    COALESCE(raw_source_system, '<NULL>'),
                    COALESCE(raw_status, '<NULL>'),
                    COALESCE(raw_gmv, '<NULL>'),
                    COALESCE(raw_discount, '<NULL>'),
                    COALESCE(raw_delivery_fee, '<NULL>'),
                    COALESCE(raw_promo_code, '<NULL>'),
                    COALESCE(raw_promised_minutes, '<NULL>'),
                    COALESCE(raw_delivered_minutes, '<NULL>'),
                    COALESCE(raw_is_test, '<NULL>')
                )) AS exact_raw_fingerprint,
                -- Normalized business-event fingerprint (excludes raw city spelling, ts format, source_system)
                SHA256(CONCAT_WS('||',
                    COALESCE(order_id, '<NULL>'),
                    COALESCE(customer_id, '<NULL>'),
                    COALESCE(store_id, '<NULL>'),
                    COALESCE(rider_id, '<NULL>'),
                    COALESCE(canonical_city, '<NULL>'),
                    COALESCE(CAST(ist_ts AS VARCHAR), '<NULL>'),
                    COALESCE(status, '<NULL>'),
                    COALESCE(CAST(gmv_inr AS VARCHAR), '<NULL>'),
                    COALESCE(CAST(discount_inr AS VARCHAR), '<NULL>'),
                    COALESCE(CAST(delivery_fee_inr AS VARCHAR), '<NULL>'),
                    COALESCE(promo_code, '<NULL>'),
                    COALESCE(CAST(promised_minutes AS VARCHAR), '<NULL>'),
                    COALESCE(CAST(delivered_minutes AS VARCHAR), '<NULL>'),
                    COALESCE(CAST(is_test_bool AS VARCHAR), '<NULL>')
                )) AS business_event_fingerprint
            FROM {norm_table}
        ),
        group_stats AS (
            SELECT
                *,
                COUNT(*) OVER (PARTITION BY order_id, status) AS oid_status_group_size,
                COUNT(DISTINCT business_event_fingerprint) OVER (PARTITION BY order_id, status) AS distinct_biz_fps_in_group,
                -- Deterministic survivor ranking:
                -- (1) native IST app record, (2) exact canonical raw city, (3) lowest raw_row_num
                ROW_NUMBER() OVER (
                    PARTITION BY order_id, status, business_event_fingerprint
                    ORDER BY
                        CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                        CASE WHEN NOT was_city_normalized AND canonical_city IS NOT NULL THEN 0 ELSE 1 END,
                        raw_row_num
                ) AS biz_rn,
                FIRST_VALUE(raw_row_num) OVER (
                    PARTITION BY order_id, status, business_event_fingerprint
                    ORDER BY
                        CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                        CASE WHEN NOT was_city_normalized AND canonical_city IS NOT NULL THEN 0 ELSE 1 END,
                        raw_row_num
                ) AS biz_survivor_raw_row_num,
                ROW_NUMBER() OVER (
                    PARTITION BY exact_raw_fingerprint
                    ORDER BY raw_row_num
                ) AS exact_rn
            FROM fingerprinted
        )
        SELECT
            *,
            (oid_status_group_size > 1 AND distinct_biz_fps_in_group > 1) AS is_conflicting_event,
            CASE
                WHEN oid_status_group_size > 1 AND distinct_biz_fps_in_group > 1 THEN 'CONFLICTING_EVENT'
                WHEN exact_rn > 1 THEN 'EXACT_DUPLICATE'
                WHEN biz_rn > 1 THEN 'SEMANTIC_DUPLICATE'
                ELSE 'UNIQUE_OR_SURVIVOR'
            END AS dup_classification,
            CASE
                WHEN exact_rn > 1 OR biz_rn > 1 THEN biz_survivor_raw_row_num
                ELSE NULL
            END AS survivor_raw_row_num
        FROM group_stats
        """
    )
