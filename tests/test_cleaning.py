"""Synthetic regression tests for deduplication, conflicts, city mapping, test flags, and financials."""

from __future__ import annotations

from decimal import Decimal

import duckdb

from src.cleaning.deduplicate import run_semantic_deduplication
from src.cleaning.disposition import build_row_disposition_lineage
from src.cleaning.normalize import build_normalized_orders_table


def _setup_con(rows_sql: str) -> duckdb.DuckDBPyConnection:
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
        CREATE TEMP TABLE pub_clean_customers AS SELECT * FROM (VALUES ('C1','Mumbai',DATE '2026-01-01')) t(customer_id,city,signup_date);
        CREATE TEMP TABLE pub_clean_stores AS SELECT * FROM (VALUES ('S1','Mumbai',TRUE)) t(store_id,city,night_enabled);
        CREATE TEMP TABLE pub_clean_riders AS SELECT * FROM (VALUES ('R1','Mumbai')) t(rider_id,city);
        """
    )
    build_normalized_orders_table(con)
    run_semantic_deduplication(con)
    build_row_disposition_lineage(con, run_id="test_run")
    return con


def test_exact_vs_semantic_duplicates_and_survivor_priority() -> None:
    con = _setup_con(
        """
        ('O1','C1','S1','R1','Bombay','2026-09-27T18:30:00Z','legacy_pos','DELIVERED','200.15','10.05','15','','10','8','False'),
        ('O1','C1','S1','R1','Mumbai','2026-09-28 00:00:00','app','DELIVERED','200.15','10.05','15','','10','8','False'),
        ('O2','C1','S1','R1','Mumbai','2026-09-28 01:00:00','app','DELIVERED','100.00','0','15','','10','8','False'),
        ('O2','C1','S1','R1','Mumbai','2026-09-28 01:00:00','app','DELIVERED','100.00','0','15','','10','8','False')
        """
    )
    try:
        disp = dict(
            con.execute("SELECT final_disposition, COUNT(*) FROM audit_row_lineage GROUP BY 1").fetchall()
        )
        assert disp["RETAINED_DELIVERED"] == 2
        assert disp["REMOVED_DUPLICATE_SEMANTIC"] == 1
        assert disp["REMOVED_DUPLICATE_EXACT"] == 1
        # Survivor for O1 must be the native IST 'app' record
        surv = con.execute(
            "SELECT source_system FROM audit_row_lineage WHERE normalized_order_id='O1' AND final_disposition='RETAINED_DELIVERED'"
        ).fetchone()[0]
        assert surv == "app"
    finally:
        con.close()


def test_conflicting_business_events_quarantined_not_collapsed() -> None:
    con = _setup_con(
        """
        ('O1','C1','S1','R1','Mumbai','2026-09-28 01:00:00','app','DELIVERED','100.00','0','15','','10','8','False'),
        ('O1','C1','S1','R1','Mumbai','2026-09-28 01:00:00','app','DELIVERED','150.00','0','15','','10','8','False')
        """
    )
    try:
        disp = dict(
            con.execute("SELECT final_disposition, COUNT(*) FROM audit_row_lineage GROUP BY 1").fetchall()
        )
        assert disp.get("QUARANTINED_CONFLICT") == 2
        assert disp.get("RETAINED_DELIVERED", 0) == 0
    finally:
        con.close()


def test_duplicate_test_order_overlap_not_double_counted() -> None:
    con = _setup_con(
        """
        ('T1','C_MISSING','S1','R1','Mumbai','2026-09-28 01:00:00','app','DELIVERED','100.00','150.00','15','','10','8','True'),
        ('T1','C_MISSING','S1','R1','Mumbai','2026-09-28 01:00:00','app','DELIVERED','100.00','150.00','15','','10','8','True')
        """
    )
    try:
        disp = dict(
            con.execute("SELECT final_disposition, COUNT(*) FROM audit_row_lineage GROUP BY 1").fetchall()
        )
        assert disp["REMOVED_DUPLICATE_EXACT"] == 1
        assert disp["REMOVED_TEST_ORDER"] == 1
        assert sum(disp.values()) == 2
    finally:
        con.close()


def test_unknown_city_and_decimal_precision_and_cancelled_preserved() -> None:
    con = _setup_con(
        """
        ('O1','C1','S1','R1','Atlantis','2026-09-28 01:00:00','app','DELIVERED','100.00','0','15','','10','8','False'),
        ('O2','C1','S1','R1','Bombay','2026-09-28 01:00:00','app','CANCELLED','99.99','0','15','','10','','False'),
        ('O3','C1','S1','R1','Mumbai','2026-09-28 01:00:00','app','DELIVERED','0.10','0','0.20','','10','8','False'),
        ('O4','C1','S1','R1','Mumbai','2026-09-28 01:00:00','app','DELIVERED','','0','15','','10','8','False')
        """
    )
    try:
        disp = {
            r[0]: r[1]
            for r in con.execute("SELECT normalized_order_id, final_disposition FROM audit_row_lineage").fetchall()
        }
        assert disp["O1"] == "QUARANTINED_INVALID"
        assert disp["O2"] == "RETAINED_CANCELLED"
        assert disp["O3"] == "RETAINED_DELIVERED"
        assert disp["O4"] == "QUARANTINED_INVALID"
        # Exact DECIMAL arithmetic (no binary float drift: 0.10 + 0.20 == Decimal('0.30'))
        total = con.execute(
            "SELECT CAST(gmv_inr + delivery_fee_inr AS DECIMAL(18,2)) FROM stg_normalized_orders WHERE order_id='O3'"
        ).fetchone()[0]
        assert total == Decimal("0.30")
    finally:
        con.close()
