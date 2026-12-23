"""Regression tests for source-aware UTC->IST timestamp normalization."""

from __future__ import annotations

from datetime import datetime

import duckdb

from src.cleaning.normalize import build_normalized_orders_table


def _raw_con(rows_sql: str) -> duckdb.DuckDBPyConnection:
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
    return con


def test_utc_midnight_and_launch_boundary_crossing() -> None:
    con = _raw_con(
        """
        ('O1','C1','S1','R1','Mumbai','2026-09-27T18:29:59Z','legacy_pos','DELIVERED','100','0','15','','10','8','False'),
        ('O2','C1','S1','R1','Mumbai','2026-09-27T18:30:00Z','legacy_pos','DELIVERED','100','0','15','','10','8','False'),
        ('O3','C1','S1','R1','Mumbai','2026-09-27T22:29:59Z','legacy_pos','DELIVERED','100','0','15','','10','8','False'),
        ('O4','C1','S1','R1','Mumbai','2026-09-27T22:30:00Z','legacy_pos','DELIVERED','100','0','15','','10','8','False')
        """
    )
    try:
        res = {
            r[0]: r[1:]
            for r in con.execute(
                "SELECT order_id, ist_ts, is_night_ist, is_post_launch_ist, was_tz_converted FROM stg_normalized_orders"
            ).fetchall()
        }
        assert res["O1"] == (datetime(2026, 9, 27, 23, 59, 59), False, False, True)
        assert res["O2"] == (datetime(2026, 9, 28, 0, 0, 0), True, True, True)
        assert res["O3"] == (datetime(2026, 9, 28, 3, 59, 59), True, True, True)
        assert res["O4"] == (datetime(2026, 9, 28, 4, 0, 0), False, True, True)
    finally:
        con.close()


def test_035959_vs_040000_ist_naive_app() -> None:
    con = _raw_con(
        """
        ('O1','C1','S1','R1','Bengaluru','2026-09-28 03:59:59','app','DELIVERED','100','0','15','','10','8','False'),
        ('O2','C1','S1','R1','Bengaluru','2026-09-28 04:00:00','app','DELIVERED','100','0','15','','10','8','False')
        """
    )
    try:
        res = {
            r[0]: r[1:]
            for r in con.execute("SELECT order_id, is_night_ist, is_utc_raw FROM stg_normalized_orders").fetchall()
        }
        assert res["O1"] == (True, False)
        assert res["O2"] == (False, False)
    finally:
        con.close()


def test_contradictory_and_invalid_timestamps_flagged() -> None:
    con = _raw_con(
        """
        ('O1','C1','S1','R1','Mumbai','2026-09-28 10:00:00','legacy_pos','DELIVERED','100','0','15','','10','8','False'),
        ('O2','C1','S1','R1','Mumbai','2026-09-28T10:00:00Z','app','DELIVERED','100','0','15','','10','8','False'),
        ('O3','C1','S1','R1','Mumbai','not-a-timestamp','app','DELIVERED','100','0','15','','10','8','False')
        """
    )
    try:
        rows = con.execute(
            "SELECT order_id, is_ts_contradictory_or_unsupported, ist_ts FROM stg_normalized_orders ORDER BY order_id"
        ).fetchall()
        assert all(flag is True and ts is None for _, flag, ts in rows)
    finally:
        con.close()
