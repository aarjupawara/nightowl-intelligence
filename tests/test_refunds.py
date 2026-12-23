"""Synthetic regression tests for refund linkage, partial refunds, orphans, over-refunds & trailing dates."""

from __future__ import annotations

import duckdb

from src.cleaning.deduplicate import run_semantic_deduplication
from src.cleaning.normalize import build_normalized_orders_table
from src.cleaning.refunds import build_refund_tables


def _run_refund_fixture(rows_sql: str) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    con.execute(
        f"""
        CREATE TEMP TABLE raw_orders (
            order_id VARCHAR, customer_id VARCHAR, store_id VARCHAR, rider_id VARCHAR,
            city VARCHAR, created_at VARCHAR, source_system VARCHAR, status VARCHAR,
            gmv VARCHAR, discount VARCHAR, delivery_fee VARCHAR, promo_code VARCHAR,
            promised_minutes VARCHAR, delivered_minutes VARCHAR, is_test VARCHAR
        );
        INSERT INTO raw_orders VALUES {rows_sql};
        """
    )
    build_normalized_orders_table(con)
    run_semantic_deduplication(con)
    con.execute(
        """
        CREATE TEMP TABLE pub_clean_delivered_orders AS
        SELECT order_id, customer_id, store_id, canonical_city, ist_ts, ist_date, ist_hour, is_night_ist, is_post_launch_ist, gmv_inr
        FROM stg_deduped_orders
        WHERE status = 'DELIVERED' AND dup_classification = 'UNIQUE_OR_SURVIVOR' AND is_test_bool = FALSE;
        """
    )
    build_refund_tables(con)
    return con


def test_refund_suffix_removal_partial_duplicate_orphan_over_refund_trailing() -> None:
    con = _run_refund_fixture(
        """
        ('O100','C1','S1','R1','Mumbai','2026-11-22 22:00:00','app','DELIVERED','500.00','0','15','','10','8','False'),
        ('O100-R','C1','S1','R1','Mumbai','2026-11-23 01:00:00','app','REFUNDED','-150.00','0','0','','10','','False'),
        ('O100-R','C1','S1','R1','Bombay','2026-11-22T19:30:00Z','legacy_pos','REFUNDED','-150.00','0','0','','10','','False'),
        ('O200','C2','S1','R1','Mumbai','2026-11-22 10:00:00','app','DELIVERED','200.00','0','15','','10','9','False'),
        ('O200-R','C2','S1','R1','Mumbai','2026-11-22 12:00:00','app','REFUNDED','-250.00','0','0','','10','','False'),
        ('O999-R','C3','S1','R1','Mumbai','2026-11-22 12:00:00','app','REFUNDED','-50.00','0','0','','10','','False')
        """
    )
    try:
        ev = {
            r[0]: r[1:]
            for r in con.execute(
                "SELECT refund_order_id, parent_order_id, has_delivered_parent, refund_type, is_trailing_after_order_window FROM pub_clean_refund_events"
            ).fetchall()
        }
        assert len(ev) == 3  # Duplicate O100-R collapsed!
        assert ev["O100-R"] == ("O100", True, "PARTIAL_REFUND", True)
        assert ev["O200-R"] == ("O200", True, "OVER_REFUND", False)
        assert ev["O999-R"] == ("O999", False, "ORPHAN", False)

        # Delivered join MUST NOT multiply rows!
        joined_cnt = con.execute(
            """
            SELECT COUNT(*) FROM pub_clean_delivered_orders d
            LEFT JOIN pub_refund_totals_by_order r ON d.order_id = r.order_id
            """
        ).fetchone()[0]
        assert joined_cnt == 2
    finally:
        con.close()


def test_legitimate_multiple_partial_refunds_preserved_when_distinct() -> None:
    con = _run_refund_fixture(
        """
        ('O100','C1','S1','R1','Mumbai','2026-10-01 10:00:00','app','DELIVERED','500.00','0','15','','10','8','False'),
        ('O100-R','C1','S1','R1','Mumbai','2026-10-01 11:00:00','app','REFUNDED','-100.00','0','0','','10','','False'),
        ('O100-R','C1','S1','R1','Mumbai','2026-10-01 12:00:00','app','REFUNDED','-50.00','0','0','','10','','False')
        """
    )
    try:
        # Different amounts/timestamps -> conflicting event (NOT collapsed silently)
        cls_rows = con.execute(
            "SELECT dup_classification, COUNT(*) FROM stg_deduped_orders WHERE status='REFUNDED' GROUP BY 1"
        ).fetchall()
        assert cls_rows == [("CONFLICTING_EVENT", 2)]
    finally:
        con.close()
