"""Mutually exclusive row-level audit disposition & lineage builder."""

from __future__ import annotations

import duckdb


def build_row_disposition_lineage(
    con: duckdb.DuckDBPyConnection,
    run_id: str,
    pipeline_version: str = "2.0.0",
    deduped_table: str = "stg_deduped_orders",
    out_table: str = "audit_row_lineage",
) -> None:
    """Assign exactly ONE mutually exclusive final_disposition to every raw order row.

    Sequence (strictly mutually exclusive — no row double-counted!):
      1. REMOVED_DUPLICATE_EXACT        (exact 15-column duplicate excess row)
      2. REMOVED_DUPLICATE_SEMANTIC     (format/source-variant duplicate excess row)
      3. QUARANTINED_CONFLICT           (same (order_id, status), different business fingerprint)
      4. REMOVED_TEST_ORDER             (surviving rows with is_test = TRUE)
      5. QUARANTINED_INVALID            (missing/contradictory ts, unmapped city, invalid status/bool/FK/financial)
      6. RETAINED_DELIVERED             (clean non-test DELIVERED order)
      7. RETAINED_CANCELLED             (clean non-test CANCELLED order)
      8. RETAINED_REFUND_EVENT          (clean non-test REFUNDED event)
    """
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE {out_table} AS
        SELECT
            d.raw_row_num,
            'orders.csv' AS source_file,
            d.raw_order_id,
            d.order_id AS normalized_order_id,
            d.parent_order_id,
            d.status,
            d.source_system,
            d.exact_raw_fingerprint,
            d.business_event_fingerprint,
            d.survivor_raw_row_num,
            -- Overlapping detected issue flags (informational, NOT additive)
            CONCAT_WS(',',
                CASE WHEN d.is_utc_raw THEN 'UTC_TIMESTAMP' END,
                CASE WHEN d.was_city_normalized THEN 'CITY_VARIANT' END,
                CASE WHEN d.dup_classification = 'EXACT_DUPLICATE' THEN 'EXACT_DUP' END,
                CASE WHEN d.dup_classification = 'SEMANTIC_DUPLICATE' THEN 'SEMANTIC_DUP' END,
                CASE WHEN d.is_conflicting_event THEN 'BUSINESS_CONFLICT' END,
                CASE WHEN d.is_test_bool = TRUE THEN 'TEST_ORDER' END,
                CASE WHEN d.status = 'REFUNDED' AND d.has_terminal_refund_suffix THEN 'REFUND_SUFFIX_R' END,
                CASE WHEN d.is_ts_contradictory_or_unsupported OR d.ist_ts IS NULL THEN 'TS_INVALID' END,
                CASE WHEN d.canonical_city IS NULL THEN 'CITY_UNMAPPED' END,
                CASE WHEN d.status = 'DELIVERED' AND (d.gmv_inr IS NULL OR d.gmv_inr <= 0 OR d.discount_inr IS NULL OR d.discount_inr < 0 OR d.discount_inr > d.gmv_inr OR d.delivery_fee_inr IS NULL OR d.delivery_fee_inr < 0) THEN 'FIN_INVALID' END,
                CASE WHEN d.status = 'REFUNDED' AND (d.gmv_inr IS NULL OR d.gmv_inr >= 0) THEN 'REFUND_SIGN_INVALID' END,
                CASE WHEN d.status = 'DELIVERED' AND (d.promised_minutes IS NULL OR d.promised_minutes <= 0 OR d.delivered_minutes IS NULL OR d.delivered_minutes <= 0) THEN 'DURATION_INVALID' END,
                CASE WHEN s.store_id IS NULL THEN 'MISSING_STORE_FK' END,
                CASE WHEN c.customer_id IS NULL THEN 'MISSING_CUSTOMER_FK' END,
                CASE WHEN r.rider_id IS NULL THEN 'MISSING_RIDER_FK' END
            ) AS detected_issue_flags,
            -- Applied correction flags
            CONCAT_WS(',',
                CASE WHEN d.was_tz_converted THEN 'CONVERTED_UTC_TO_IST' END,
                CASE WHEN d.was_city_normalized THEN 'NORMALIZED_CITY' END,
                CASE WHEN d.status = 'REFUNDED' AND d.has_terminal_refund_suffix THEN 'STRIPPED_TERMINAL_R' END
            ) AS applied_correction_flags,
            -- Final mutually exclusive disposition
            CASE
                WHEN d.dup_classification = 'EXACT_DUPLICATE' THEN 'REMOVED_DUPLICATE_EXACT'
                WHEN d.dup_classification = 'SEMANTIC_DUPLICATE' THEN 'REMOVED_DUPLICATE_SEMANTIC'
                WHEN d.is_conflicting_event THEN 'QUARANTINED_CONFLICT'
                WHEN d.is_test_bool = TRUE THEN 'REMOVED_TEST_ORDER'
                WHEN d.is_ts_contradictory_or_unsupported
                  OR d.ist_ts IS NULL
                  OR d.canonical_city IS NULL
                  OR d.is_test_bool IS NULL
                  OR d.status NOT IN ('DELIVERED', 'CANCELLED', 'REFUNDED')
                  OR s.store_id IS NULL
                  OR c.customer_id IS NULL
                  OR r.rider_id IS NULL
                  OR (d.status = 'DELIVERED' AND (d.gmv_inr IS NULL OR d.gmv_inr <= 0 OR d.discount_inr IS NULL OR d.discount_inr < 0 OR d.discount_inr > d.gmv_inr OR d.delivery_fee_inr IS NULL OR d.delivery_fee_inr < 0 OR d.promised_minutes IS NULL OR d.promised_minutes <= 0 OR d.delivered_minutes IS NULL OR d.delivered_minutes <= 0))
                  OR (d.status = 'CANCELLED' AND (d.gmv_inr IS NULL OR d.gmv_inr <= 0 OR d.discount_inr IS NULL OR d.discount_inr < 0 OR d.discount_inr > d.gmv_inr OR d.delivery_fee_inr IS NULL OR d.delivery_fee_inr < 0))
                  OR (d.status = 'REFUNDED' AND (d.gmv_inr IS NULL OR d.gmv_inr >= 0))
                    THEN 'QUARANTINED_INVALID'
                WHEN d.status = 'DELIVERED' THEN 'RETAINED_DELIVERED'
                WHEN d.status = 'CANCELLED' THEN 'RETAINED_CANCELLED'
                WHEN d.status = 'REFUNDED' THEN 'RETAINED_REFUND_EVENT'
                ELSE 'QUARANTINED_INVALID'
            END AS final_disposition,
            -- Specific reason code for exclusions / quarantines
            CASE
                WHEN d.dup_classification = 'EXACT_DUPLICATE' THEN 'EXACT_RAW_DUPLICATE'
                WHEN d.dup_classification = 'SEMANTIC_DUPLICATE' THEN 'SEMANTIC_FORMAT_OR_SOURCE_DUPLICATE'
                WHEN d.is_conflicting_event THEN 'CONFLICTING_BUSINESS_EVENT'
                WHEN d.is_test_bool = TRUE THEN 'TEST_ORDER'
                WHEN d.is_ts_contradictory_or_unsupported OR d.ist_ts IS NULL THEN 'INVALID_OR_CONTRADICTORY_TIMESTAMP'
                WHEN d.canonical_city IS NULL THEN 'UNMAPPED_CITY'
                WHEN d.is_test_bool IS NULL THEN 'INVALID_IS_TEST_FLAG'
                WHEN d.status NOT IN ('DELIVERED', 'CANCELLED', 'REFUNDED') THEN 'UNSUPPORTED_STATUS'
                WHEN s.store_id IS NULL THEN 'ORPHAN_STORE_ID'
                WHEN c.customer_id IS NULL THEN 'ORPHAN_CUSTOMER_ID'
                WHEN r.rider_id IS NULL THEN 'ORPHAN_RIDER_ID'
                WHEN d.status IN ('DELIVERED', 'CANCELLED') AND (d.gmv_inr IS NULL OR d.gmv_inr <= 0 OR d.discount_inr < 0 OR d.discount_inr > d.gmv_inr OR d.delivery_fee_inr < 0) THEN 'INVALID_FINANCIAL_VALUE'
                WHEN d.status = 'DELIVERED' AND (d.promised_minutes IS NULL OR d.promised_minutes <= 0 OR d.delivered_minutes IS NULL OR d.delivered_minutes <= 0) THEN 'INVALID_DURATION'
                WHEN d.status = 'REFUNDED' AND (d.gmv_inr IS NULL OR d.gmv_inr >= 0) THEN 'INVALID_REFUND_SIGN'
                ELSE NULL
            END AS exclusion_reason,
            '{pipeline_version}' AS pipeline_version,
            '{run_id}' AS run_id
        FROM {deduped_table} d
        LEFT JOIN pub_clean_stores s ON d.store_id = s.store_id
        LEFT JOIN pub_clean_customers c ON d.customer_id = c.customer_id
        LEFT JOIN pub_clean_riders r ON d.rider_id = r.rider_id
        """
    )
