"""Independent SQL reconciliation verifying raw CSVs against staged/published Parquet outputs."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb


def _parquet(path: Path) -> str:
    return path.resolve().as_posix().replace("'", "''")


def run_independent_reconciliation(
    raw_dir: Path,
    processed_dir: Path,
    quarantine_dir: Path,
    memory_limit: str = "400MB",
    threads: int = 2,
) -> dict[str, Any]:
    """Verify every row-count, cardinality, and DECIMAL financial invariant in a fresh DuckDB session."""
    con = duckdb.connect(":memory:")
    try:
        con.execute(f"SET memory_limit = '{memory_limit}'")
        con.execute(f"SET threads = {int(threads)}")
        con.execute("SET preserve_insertion_order = false")

        orders_csv = _parquet(raw_dir / "orders.csv")
        lineage_pq = _parquet(quarantine_dir / "row_lineage.parquet")
        deliv_pq = _parquet(processed_dir / "clean_delivered_orders.parquet")
        outcomes_pq = _parquet(processed_dir / "clean_order_outcomes.parquet")
        ref_pq = _parquet(processed_dir / "clean_refund_events.parquet")
        ref_tot_pq = _parquet(processed_dir / "refund_totals_by_order.parquet")
        cust_pq = _parquet(processed_dir / "clean_customers.parquet")
        stores_pq = _parquet(processed_dir / "clean_stores.parquet")
        riders_pq = _parquet(processed_dir / "clean_riders.parquet")
        ea_pq = _parquet(processed_dir / "clean_experiment_assignments.parquet")
        spine_pq = _parquet(processed_dir / "experiment_user_spine.parquet")
        sn_pq = _parquet(processed_dir / "eligible_store_nights.parquet")
        rc_pq = _parquet(processed_dir / "rider_cost_dimension.parquet")
        norm_pq = _parquet(processed_dir / "normalized_order_records.parquet")

        raw_orders_cnt = int(
            con.execute(f"SELECT COUNT(*) FROM read_csv('{orders_csv}', header=true, all_varchar=true)").fetchone()[0]
        )
        norm_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{norm_pq}')").fetchone()[0])
        lineage_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{lineage_pq}')").fetchone()[0])
        lineage_uniq_rows = int(
            con.execute(f"SELECT COUNT(DISTINCT raw_row_num) FROM read_parquet('{lineage_pq}')").fetchone()[0]
        )

        # Mutually exclusive disposition breakdown
        disp_rows = con.execute(
            f"SELECT final_disposition, COUNT(*) FROM read_parquet('{lineage_pq}') GROUP BY 1 ORDER BY 1"
        ).fetchall()
        disp = {str(k): int(v) for k, v in disp_rows}
        disp_sum = sum(disp.values())

        deliv_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{deliv_pq}')").fetchone()[0])
        deliv_uniq = int(con.execute(f"SELECT COUNT(DISTINCT order_id) FROM read_parquet('{deliv_pq}')").fetchone()[0])
        outcomes_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{outcomes_pq}')").fetchone()[0])
        cancelled_cnt = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet('{outcomes_pq}') WHERE status = 'CANCELLED'").fetchone()[0]
        )
        ref_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{ref_pq}')").fetchone()[0])
        ref_uniq = int(con.execute(f"SELECT COUNT(DISTINCT refund_order_id) FROM read_parquet('{ref_pq}')").fetchone()[0])
        ref_linked = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet('{ref_pq}') WHERE has_delivered_parent = TRUE").fetchone()[0]
        )
        ref_tot_orders = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{ref_tot_pq}')").fetchone()[0])

        # Exact DECIMAL financial reconciliation
        gross_gmv_all = con.execute(
            f"SELECT CAST(SUM(gmv_inr) AS DECIMAL(18,2)) FROM read_parquet('{deliv_pq}')"
        ).fetchone()[0]
        refund_gmv_all = con.execute(
            f"SELECT CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18,2)) FROM read_parquet('{ref_pq}')"
        ).fetchone()[0]
        refund_gmv_from_agg = con.execute(
            f"SELECT CAST(SUM(total_refund_gmv_abs_inr) AS DECIMAL(18,2)) FROM read_parquet('{ref_tot_pq}')"
        ).fetchone()[0]
        net_gmv_all = Decimal(str(gross_gmv_all)) - Decimal(str(refund_gmv_all))

        # Check join of clean_delivered_orders -> refund_totals_by_order does NOT multiply rows!
        joined_deliv_cnt, joined_net_gmv = con.execute(
            f"""
            SELECT
                COUNT(*),
                CAST(SUM(d.gmv_inr - COALESCE(r.total_refund_gmv_abs_inr, 0)) AS DECIMAL(18,2))
            FROM read_parquet('{deliv_pq}') d
            LEFT JOIN read_parquet('{ref_tot_pq}') r ON d.order_id = r.order_id
            """
        ).fetchone()

        # Post-launch financials (for reconciliation audit only — NOT final Q02 city ranking!)
        post_gross, post_ref = con.execute(
            f"""
            SELECT
                CAST(SUM(d.gmv_inr) AS DECIMAL(18,2)),
                CAST(SUM(COALESCE(r.total_refund_gmv_abs_inr, 0)) AS DECIMAL(18,2))
            FROM read_parquet('{deliv_pq}') d
            LEFT JOIN read_parquet('{ref_tot_pq}') r ON d.order_id = r.order_id
            WHERE d.is_post_launch_ist = TRUE
            """
        ).fetchone()

        # Dimension & spine counts
        cust_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{cust_pq}')").fetchone()[0])
        stores_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{stores_pq}')").fetchone()[0])
        night_stores_cnt = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet('{stores_pq}') WHERE night_enabled = TRUE").fetchone()[0]
        )
        riders_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{riders_pq}')").fetchone()[0])
        ea_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{ea_pq}')").fetchone()[0])
        spine_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{spine_pq}')").fetchone()[0])
        spine_fd = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet('{spine_pq}') WHERE experiment_group = 'free_delivery'").fetchone()[0]
        )
        spine_ctrl = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet('{spine_pq}') WHERE experiment_group = 'control'").fetchone()[0]
        )
        sn_cnt, sn_fixed_total, sn_min_date, sn_max_date = con.execute(
            f"""
            SELECT COUNT(*), CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18,2)), MIN(night_date), MAX(night_date)
            FROM read_parquet('{sn_pq}')
            """
        ).fetchone()
        rc_cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{rc_pq}')").fetchone()[0])

        # Independent raw UTC count check (Q11)
        raw_utc_cnt = int(
            con.execute(
                f"""
                SELECT COUNT(*) FROM read_csv('{orders_csv}', header=true, all_varchar=true)
                WHERE REGEXP_MATCHES(TRIM(created_at), 'Z$')
                """
            ).fetchone()[0]
        )

        # Assertions (each is an explicit pass/fail gate)
        dup_exact = disp.get("REMOVED_DUPLICATE_EXACT", 0)
        dup_sem = disp.get("REMOVED_DUPLICATE_SEMANTIC", 0)
        test_excl = disp.get("REMOVED_TEST_ORDER", 0)
        quarantined = disp.get("QUARANTINED_CONFLICT", 0) + disp.get("QUARANTINED_INVALID", 0)

        assertions = [
            ("RAW_EQ_NORM", raw_orders_cnt == norm_cnt, f"raw={raw_orders_cnt}, norm={norm_cnt}"),
            ("RAW_EQ_LINEAGE", raw_orders_cnt == lineage_cnt == lineage_uniq_rows, f"raw={raw_orders_cnt}, lineage={lineage_cnt}, uniq={lineage_uniq_rows}"),
            ("MUTUALLY_EXCLUSIVE_SUM", raw_orders_cnt == disp_sum, f"raw={raw_orders_cnt}, sum_dispositions={disp_sum}"),
            ("RETAINED_DELIV_MATCH", deliv_cnt == disp.get("RETAINED_DELIVERED", 0) == deliv_uniq, f"parquet={deliv_cnt}, uniq={deliv_uniq}, disp={disp.get('RETAINED_DELIVERED',0)}"),
            ("RETAINED_CANCEL_MATCH", cancelled_cnt == disp.get("RETAINED_CANCELLED", 0), f"parquet={cancelled_cnt}, disp={disp.get('RETAINED_CANCELLED',0)}"),
            ("OUTCOMES_EQ_DELIV_PLUS_CANCEL", outcomes_cnt == (deliv_cnt + cancelled_cnt), f"outcomes={outcomes_cnt}, deliv+cancel={deliv_cnt + cancelled_cnt}"),
            ("RETAINED_REFUND_MATCH", ref_cnt == disp.get("RETAINED_REFUND_EVENT", 0) == ref_uniq == ref_linked, f"parquet={ref_cnt}, uniq={ref_uniq}, linked={ref_linked}"),
            ("REFUND_JOIN_NO_FANOUT", int(joined_deliv_cnt) == deliv_cnt, f"joined={joined_deliv_cnt}, deliv={deliv_cnt}"),
            ("REFUND_SUM_MATCHES_AGG", Decimal(str(refund_gmv_all)) == Decimal(str(refund_gmv_from_agg)), f"events={refund_gmv_all}, agg={refund_gmv_from_agg}"),
            ("NET_GMV_EXACT_MATCH", net_gmv_all == Decimal(str(joined_net_gmv)), f"diff_calc={net_gmv_all}, joined={joined_net_gmv}"),
            ("EXP_SPINE_MATCH", spine_cnt == ea_cnt == cust_cnt == (spine_fd + spine_ctrl), f"spine={spine_cnt}, ea={ea_cnt}, cust={cust_cnt}"),
            ("STORE_NIGHTS_EXACT", int(sn_cnt) == night_stores_cnt * 56, f"sn={sn_cnt}, night_stores*56={night_stores_cnt * 56}"),
            ("RIDER_COST_24H", rc_cnt == 24, f"rows={rc_cnt}"),
        ]

        all_passed = all(ok for _, ok, _ in assertions)
        return {
            "all_assertions_passed": all_passed,
            "assertions": [
                {"check_id": cid, "passed": bool(ok), "detail": det} for cid, ok, det in assertions
            ],
            "row_reconciliation": {
                "raw_orders": raw_orders_cnt,
                "removed_duplicate_exact": dup_exact,
                "removed_duplicate_semantic": dup_sem,
                "total_duplicates_removed": dup_exact + dup_sem,
                "removed_test_orders_after_dedup": test_excl,
                "quarantined_conflict": disp.get("QUARANTINED_CONFLICT", 0),
                "quarantined_invalid": disp.get("QUARANTINED_INVALID", 0),
                "quarantined_total": quarantined,
                "retained_delivered": deliv_cnt,
                "retained_cancelled": cancelled_cnt,
                "retained_refund_events": ref_cnt,
                "retained_total": deliv_cnt + cancelled_cnt + ref_cnt,
                "raw_utc_rows_q11": raw_utc_cnt,
            },
            "financial_reconciliation_inr": {
                "gross_gmv_all_16w": str(gross_gmv_all),
                "refunded_gmv_all_16w": str(refund_gmv_all),
                "net_gmv_all_16w": str(net_gmv_all),
                "post_launch_gross_gmv": str(post_gross),
                "post_launch_refunded_gmv_parent_cohort": str(post_ref),
                "post_launch_net_gmv_parent_cohort": str(Decimal(str(post_gross)) - Decimal(str(post_ref))),
            },
            "dimensions_and_ledgers": {
                "customers": cust_cnt,
                "stores": stores_cnt,
                "night_enabled_stores": night_stores_cnt,
                "riders": riders_cnt,
                "experiment_assignments": ea_cnt,
                "experiment_user_spine": spine_cnt,
                "free_delivery_users": spine_fd,
                "control_users": spine_ctrl,
                "eligible_store_nights": int(sn_cnt),
                "store_night_min_date": str(sn_min_date),
                "store_night_max_date": str(sn_max_date),
                "store_night_fixed_cost_total_inr": str(sn_fixed_total),
                "rider_cost_hours": rc_cnt,
                "refund_orders_with_events": ref_tot_orders,
            },
        }
    finally:
        con.close()
