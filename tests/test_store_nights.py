"""Synthetic regression tests for store-night eligibility & experiment spine."""

from __future__ import annotations

import duckdb


def test_zero_order_store_nights_and_refund_only_date_ignored() -> None:
    con = duckdb.connect(":memory:")
    try:
        con.execute(
            """
            CREATE TEMP TABLE stores AS SELECT * FROM (VALUES
                ('S1','Mumbai',TRUE), ('S2','Mumbai',TRUE), ('S3','Mumbai',FALSE)
            ) t(store_id, city, night_enabled);

            CREATE TEMP TABLE delivered AS SELECT * FROM (VALUES
                ('O1','S1',DATE '2026-09-28',TRUE,TRUE),
                ('O2','S1',DATE '2026-09-29',TRUE,TRUE)
            ) t(order_id, store_id, ist_date, is_post_launch_ist, is_night_ist);

            CREATE TEMP TABLE refunds AS SELECT * FROM (VALUES
                ('O1-R','S1',DATE '2026-09-30')
            ) t(refund_order_id, store_id, refund_ist_date);

            CREATE TEMP TABLE eligible_store_nights AS
            WITH bounds AS (SELECT MAX(ist_date) AS max_order_date FROM delivered),
                 date_spine AS (SELECT CAST(d AS DATE) AS night_date FROM bounds, generate_series(DATE '2026-09-28', bounds.max_order_date, INTERVAL 1 DAY) AS t(d)),
                 cnts AS (SELECT store_id, ist_date AS night_date, COUNT(*) AS n FROM delivered WHERE is_post_launch_ist AND is_night_ist GROUP BY 1,2)
            SELECT s.store_id, d.night_date, COALESCE(c.n, 0) AS orders, (COALESCE(c.n, 0) = 0) AS is_zero_order, 2300.0 AS fixed_cost
            FROM stores s CROSS JOIN date_spine d LEFT JOIN cnts c ON s.store_id = c.store_id AND d.night_date = c.night_date
            WHERE s.night_enabled = TRUE;
            """
        )
        total, zero_cnt, cost, max_dt = con.execute(
            "SELECT COUNT(*), COUNT(*) FILTER (WHERE is_zero_order), SUM(fixed_cost), MAX(night_date) FROM eligible_store_nights"
        ).fetchone()
        # 2 eligible stores x 2 operating nights (2026-09-30 refund-only date ignored!)
        assert total == 4
        assert zero_cnt == 2  # S2 had zero orders both nights
        assert cost == 9200.0
        assert str(max_dt) == "2026-09-29"
    finally:
        con.close()


def test_assignment_spine_preserves_zero_order_users() -> None:
    con = duckdb.connect(":memory:")
    try:
        con.execute(
            """
            CREATE TEMP TABLE ea AS SELECT * FROM (VALUES
                ('C1','control'), ('C2','free_delivery'), ('C3','free_delivery')
            ) t(customer_id, experiment_group);
            CREATE TEMP TABLE deliv AS SELECT * FROM (VALUES
                ('O1','C1'), ('O2','C2')
            ) t(order_id, customer_id);
            """
        )
        rows = con.execute(
            """
            SELECT e.experiment_group, COUNT(DISTINCT e.customer_id) AS users, COUNT(d.order_id) AS orders
            FROM ea e LEFT JOIN deliv d ON e.customer_id = d.customer_id
            GROUP BY 1 ORDER BY 1
            """
        ).fetchall()
        assert rows == [("control", 1, 1), ("free_delivery", 2, 1)]
    finally:
        con.close()
