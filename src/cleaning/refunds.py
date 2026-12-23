"""Refund event separation, terminal '-R' linkage, and order-level aggregation."""

from __future__ import annotations

import duckdb


def build_refund_tables(
    con: duckdb.DuckDBPyConnection,
    delivered_table: str = "pub_clean_delivered_orders",
    deduped_table: str = "stg_deduped_orders",
    refund_events_table: str = "pub_clean_refund_events",
    refund_totals_table: str = "pub_refund_totals_by_order",
) -> None:
    """Create validated clean_refund_events and non-multiplying refund_totals_by_order.

    Joins refund parent_order_id (strict terminal '-R' removed) to clean_delivered_orders,
    preserving refund event date/ts separately from parent delivered cohort attributes.
    """
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE {refund_events_table} AS
        SELECT
            r.raw_row_num,
            r.order_id AS refund_order_id,
            r.parent_order_id,
            r.customer_id,
            r.store_id,
            r.rider_id,
            r.canonical_city AS refund_city,
            r.raw_city,
            r.raw_created_at,
            r.source_system,
            r.ist_ts AS refund_ist_ts,
            r.ist_date AS refund_ist_date,
            r.ist_hour AS refund_ist_hour,
            r.is_night_ist AS refund_is_night_ist,
            r.is_post_launch_ist AS refund_is_post_launch_ist,
            r.utc_ts AS refund_utc_ts,
            r.gmv_inr AS refund_gmv_raw_inr,
            CAST(ABS(r.gmv_inr) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
            r.discount_inr AS refund_discount_inr,
            r.delivery_fee_inr AS refund_delivery_fee_inr,
            -- Parent cohort linkage attributes (for Q02/Q09 cohort attribution)
            (p.order_id IS NOT NULL) AS has_delivered_parent,
            p.canonical_city AS parent_city,
            p.ist_ts AS parent_ist_ts,
            p.ist_date AS parent_ist_date,
            p.ist_hour AS parent_ist_hour,
            p.is_night_ist AS parent_is_night_ist,
            p.is_post_launch_ist AS parent_is_post_launch_ist,
            p.gmv_inr AS parent_gmv_inr,
            (p.customer_id = r.customer_id) AS customer_matches_parent,
            (p.store_id = r.store_id) AS store_matches_parent,
            (r.ist_ts >= p.ist_ts) AS refund_after_or_at_parent,
            (r.ist_date > (SELECT MAX(ist_date) FROM {delivered_table})) AS is_trailing_after_order_window,
            CASE
                WHEN p.order_id IS NULL THEN 'ORPHAN'
                WHEN ABS(r.gmv_inr) > p.gmv_inr + 0.01 THEN 'OVER_REFUND'
                WHEN ABS(ABS(r.gmv_inr) - p.gmv_inr) <= 0.01 THEN 'FULL_REFUND'
                ELSE 'PARTIAL_REFUND'
            END AS refund_type,
            r.business_event_fingerprint
        FROM {deduped_table} r
        LEFT JOIN {delivered_table} p
          ON r.parent_order_id = p.order_id
        WHERE r.status = 'REFUNDED'
          AND r.dup_classification = 'UNIQUE_OR_SURVIVOR'
          AND r.is_test_bool = FALSE
          AND r.ist_ts IS NOT NULL
          AND r.canonical_city IS NOT NULL
          AND r.gmv_inr IS NOT NULL
          AND r.gmv_inr < 0
        """
    )

    # Order-level aggregated refund totals — prevents 1-to-many join fan-out!
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE {refund_totals_table} AS
        SELECT
            parent_order_id AS order_id,
            COUNT(*) AS refund_event_count,
            CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS total_refund_gmv_abs_inr,
            CAST(SUM(refund_gmv_raw_inr) AS DECIMAL(18, 2)) AS total_refund_gmv_raw_inr,
            MIN(refund_ist_ts) AS first_refund_ist_ts,
            MAX(refund_ist_ts) AS last_refund_ist_ts,
            MAX(parent_gmv_inr) AS parent_gmv_inr,
            (SUM(refund_gmv_abs_inr) > MAX(parent_gmv_inr) + 0.01) AS is_aggregate_over_refund,
            BOOL_OR(is_trailing_after_order_window) AS has_trailing_refund
        FROM {refund_events_table}
        WHERE has_delivered_parent = TRUE
        GROUP BY parent_order_id
        """
    )
