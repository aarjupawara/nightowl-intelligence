"""Financial and duration validation using exact DECIMAL arithmetic."""

from __future__ import annotations

from typing import Any

import duckdb


def run_post_clean_financial_checks(
    con: duckdb.DuckDBPyConnection,
    delivered_table: str = "pub_clean_delivered_orders",
    refund_events_table: str = "pub_clean_refund_events",
    rider_cost_table: str = "pub_rider_cost_dimension",
) -> list[dict[str, Any]]:
    """Verify exact decimal financial & duration constraints on curated tables."""
    checks: list[dict[str, Any]] = []

    deliv_bad = con.execute(
        f"""
        SELECT
            COUNT(*) FILTER (WHERE gmv_inr IS NULL OR gmv_inr <= 0) AS bad_gmv,
            COUNT(*) FILTER (WHERE discount_inr IS NULL OR discount_inr < 0 OR discount_inr > gmv_inr) AS bad_discount,
            COUNT(*) FILTER (WHERE delivery_fee_inr IS NULL OR delivery_fee_inr < 0) AS bad_delivery_fee,
            COUNT(*) FILTER (WHERE promised_minutes IS NULL OR promised_minutes <= 0) AS bad_promised,
            COUNT(*) FILTER (WHERE delivered_minutes IS NULL OR delivered_minutes <= 0) AS bad_delivered
        FROM {delivered_table}
        """
    ).fetchone()

    labels = [
        ("FIN_DELIV_GMV", "clean_delivered_orders gmv_inr NULL or <= 0", deliv_bad[0]),
        ("FIN_DELIV_DISCOUNT", "clean_delivered_orders discount_inr NULL, < 0, or > gmv", deliv_bad[1]),
        ("FIN_DELIV_FEE", "clean_delivered_orders delivery_fee_inr NULL or < 0", deliv_bad[2]),
        ("DUR_DELIV_PROMISED", "clean_delivered_orders promised_minutes NULL or <= 0", deliv_bad[3]),
        ("DUR_DELIV_DELIVERED", "clean_delivered_orders delivered_minutes NULL or <= 0", deliv_bad[4]),
    ]
    for cid, desc, cnt in labels:
        checks.append({"check_id": cid, "description": desc, "violations": int(cnt), "passed": int(cnt) == 0})

    # Refund event financial validity (negative raw GMV is legitimate!)
    ref_bad = con.execute(
        f"""
        SELECT
            COUNT(*) FILTER (WHERE refund_gmv_raw_inr IS NULL OR refund_gmv_raw_inr >= 0) AS non_neg_refund,
            COUNT(*) FILTER (WHERE NOT has_delivered_parent) AS orphan_refund,
            COUNT(*) FILTER (WHERE NOT customer_matches_parent OR NOT store_matches_parent) AS parent_mismatch,
            COUNT(*) FILTER (WHERE NOT refund_after_or_at_parent) AS refund_before_parent,
            COUNT(*) FILTER (WHERE refund_type = 'OVER_REFUND') AS over_refund
        FROM {refund_events_table}
        """
    ).fetchone()
    ref_labels = [
        ("FIN_REF_SIGN", "clean_refund_events raw GMV >= 0 (must be negative)", ref_bad[0]),
        ("REF_ORPHAN", "clean_refund_events without delivered parent", ref_bad[1]),
        ("REF_PARENT_MISMATCH", "clean_refund_events customer/store mismatch vs parent", ref_bad[2]),
        ("REF_TIMING", "clean_refund_events timestamp before parent order", ref_bad[3]),
        ("REF_OVER_REFUND", "clean_refund_events single event exceeding parent GMV", ref_bad[4]),
    ]
    for cid, desc, cnt in ref_labels:
        checks.append({"check_id": cid, "description": desc, "violations": int(cnt), "passed": int(cnt) == 0})

    # Rider cost 24-hour coverage check
    rc = con.execute(
        f"""
        SELECT
            COUNT(*) AS rows_cnt,
            COUNT(DISTINCT hour) AS distinct_hours,
            COUNT(*) FILTER (WHERE rider_cost_per_order <= 0 OR rider_cost_per_order IS NULL) AS bad_cost
        FROM {rider_cost_table}
        """
    ).fetchone()
    checks.append(
        {
            "check_id": "COST_RIDER_24H",
            "description": "rider_cost_dimension covers all 24 hours with positive costs",
            "violations": abs(24 - int(rc[1])) + int(rc[2]),
            "passed": int(rc[0]) == 24 and int(rc[1]) == 24 and int(rc[2]) == 0,
        }
    )

    return checks
