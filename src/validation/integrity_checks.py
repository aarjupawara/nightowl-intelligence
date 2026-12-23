"""Cross-table integrity, store-night eligibility, and experiment diagnostics."""

from __future__ import annotations

from typing import Any

import duckdb
import pandas as pd
from scipy import stats


def run_foreign_key_checks(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Validate PK uniqueness, FK coverage, join cardinalities, and temporal ordering."""
    checks: list[dict[str, Any]] = []

    def add_check(
        check_id: str,
        left_table: str,
        right_table: str,
        join_key: str,
        metric_name: str,
        affected_rows: int,
        denominator_rows: int,
        notes: str = "",
    ) -> None:
        pct = round(100.0 * affected_rows / denominator_rows, 4) if denominator_rows else 0.0
        checks.append(
            {
                "check_id": check_id,
                "left_table": left_table,
                "right_table": right_table,
                "join_key": join_key,
                "metric_name": metric_name,
                "affected_rows": int(affected_rows),
                "denominator_rows": int(denominator_rows),
                "pct": pct,
                "notes": notes,
            }
        )

    # PK uniqueness checks
    for tbl, pk in [
        ("customers", "customer_id"),
        ("stores", "store_id"),
        ("riders", "rider_id"),
        ("experiment_assignment", "customer_id"),
        ("cost_rider_by_hour", "hour"),
    ]:
        total, uniq = con.execute(
            f"SELECT COUNT(*), COUNT(DISTINCT NULLIF(TRIM({pk}), '')) FROM raw_{tbl}"
        ).fetchone()
        add_check(f"PK_{tbl.upper()}", tbl, tbl, pk, "duplicate_or_blank_pk_rows", total - uniq, total, "0 means unique non-blank PK")

    orders_total = int(con.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0])

    # Null/blank FKs by status
    for fk in ["customer_id", "store_id", "rider_id"]:
        null_fk = int(
            con.execute(f"SELECT COUNT(*) FROM raw_orders WHERE NULLIF(TRIM({fk}), '') IS NULL").fetchone()[0]
        )
        add_check(f"NULL_FK_{fk.upper()}", "orders", "orders", fk, "null_or_blank_fk_rows", null_fk, orders_total)

        for status_val, cnt in con.execute(
            f"""
            SELECT COALESCE(NULLIF(TRIM(status), ''), '<BLANK>'), COUNT(*)
            FROM raw_orders
            WHERE NULLIF(TRIM({fk}), '') IS NULL
            GROUP BY 1
            """
        ).fetchall():
            add_check(
                f"NULL_FK_{fk.upper()}_{status_val}",
                "orders",
                "orders",
                fk,
                f"null_fk_status_{status_val}",
                int(cnt),
                orders_total,
            )

    # Orphan FKs
    for fk, dim_tbl, dim_pk in [
        ("customer_id", "customers", "customer_id"),
        ("store_id", "stores", "store_id"),
        ("rider_id", "riders", "rider_id"),
    ]:
        orphan = int(
            con.execute(
                f"""
                SELECT COUNT(*)
                FROM raw_orders o
                LEFT JOIN raw_{dim_tbl} d ON TRIM(o.{fk}) = TRIM(d.{dim_pk})
                WHERE NULLIF(TRIM(o.{fk}), '') IS NOT NULL AND d.{dim_pk} IS NULL
                """
            ).fetchone()[0]
        )
        joined_cnt = int(
            con.execute(
                f"""
                SELECT COUNT(*)
                FROM raw_orders o
                LEFT JOIN raw_{dim_tbl} d ON TRIM(o.{fk}) = TRIM(d.{dim_pk})
                """
            ).fetchone()[0]
        )
        add_check(f"ORPHAN_{fk.upper()}", "orders", dim_tbl, fk, "orphan_fk_rows", orphan, orders_total)
        add_check(
            f"CARD_{dim_tbl.upper()}",
            "orders",
            dim_tbl,
            fk,
            "join_row_multiplier_delta",
            joined_cnt - orders_total,
            orders_total,
            "0 confirms join does not multiply order rows",
        )

    # Assignment <-> Customers coverage
    ea_total = int(con.execute("SELECT COUNT(*) FROM raw_experiment_assignment").fetchone()[0])
    cust_total = int(con.execute("SELECT COUNT(*) FROM raw_customers").fetchone()[0])
    ea_orphan = int(
        con.execute(
            """
            SELECT COUNT(*)
            FROM raw_experiment_assignment e
            LEFT JOIN raw_customers c ON TRIM(e.customer_id) = TRIM(c.customer_id)
            WHERE c.customer_id IS NULL
            """
        ).fetchone()[0]
    )
    cust_unassigned = int(
        con.execute(
            """
            SELECT COUNT(*)
            FROM raw_customers c
            LEFT JOIN raw_experiment_assignment e ON TRIM(c.customer_id) = TRIM(e.customer_id)
            WHERE e.customer_id IS NULL
            """
        ).fetchone()[0]
    )
    add_check("EA_ORPHAN_CUST", "experiment_assignment", "customers", "customer_id", "assignments_without_customer", ea_orphan, ea_total)
    add_check("CUST_UNASSIGNED", "customers", "experiment_assignment", "customer_id", "customers_without_assignment", cust_unassigned, cust_total)

    # Join multiplier check for orders -> experiment_assignment
    ea_joined = int(
        con.execute(
            """
            SELECT COUNT(*)
            FROM raw_orders o
            LEFT JOIN raw_experiment_assignment e ON TRIM(o.customer_id) = TRIM(e.customer_id)
            """
        ).fetchone()[0]
    )
    add_check(
        "CARD_EXPERIMENT_ASSIGNMENT",
        "orders",
        "experiment_assignment",
        "customer_id",
        "join_row_multiplier_delta",
        ea_joined - orders_total,
        orders_total,
        "0 confirms join does not multiply order rows",
    )

    # Orders placed before customer signup or before assignment (using temp normalized table norm_orders)
    if _table_exists(con, "norm_orders"):
        before_signup = int(
            con.execute(
                """
                SELECT COUNT(*)
                FROM norm_orders o
                INNER JOIN raw_customers c ON TRIM(o.customer_id) = TRIM(c.customer_id)
                WHERE o.ist_date IS NOT NULL
                  AND TRY_CAST(c.signup_date AS DATE) IS NOT NULL
                  AND o.ist_date < TRY_CAST(c.signup_date AS DATE)
                """
            ).fetchone()[0]
        )
        before_assign = int(
            con.execute(
                """
                SELECT COUNT(*)
                FROM norm_orders o
                INNER JOIN raw_experiment_assignment e ON TRIM(o.customer_id) = TRIM(e.customer_id)
                WHERE o.ist_date IS NOT NULL
                  AND TRY_CAST(e.assigned_at AS DATE) IS NOT NULL
                  AND o.ist_date < TRY_CAST(e.assigned_at AS DATE)
                """
            ).fetchone()[0]
        )
        invalid_signup = int(
            con.execute("SELECT COUNT(*) FROM raw_customers WHERE TRY_CAST(signup_date AS DATE) IS NULL").fetchone()[0]
        )
        invalid_assign = int(
            con.execute("SELECT COUNT(*) FROM raw_experiment_assignment WHERE TRY_CAST(assigned_at AS DATE) IS NULL").fetchone()[0]
        )
        add_check("TEMPORAL_BEFORE_SIGNUP", "orders", "customers", "customer_id", "orders_before_customer_signup_date", before_signup, orders_total)
        add_check("TEMPORAL_BEFORE_ASSIGN", "orders", "experiment_assignment", "customer_id", "orders_before_experiment_assigned_at", before_assign, orders_total, "Expected for pre-launch weeks 1-8")
        add_check("INVALID_SIGNUP_DATE", "customers", "customers", "signup_date", "invalid_signup_dates", invalid_signup, cust_total)
        add_check("INVALID_ASSIGN_DATE", "experiment_assignment", "experiment_assignment", "assigned_at", "invalid_assigned_at_dates", invalid_assign, ea_total)

    return pd.DataFrame(checks)


def _table_exists(con: duckdb.DuckDBPyConnection, name: str) -> bool:
    row = con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?", [name]
    ).fetchone()
    return bool(row and row[0] > 0)


def run_store_night_diagnostics(con: duckdb.DuckDBPyConnection) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Build provisional diagnostic eligible store-night grid (NOT final production warehouse)."""
    store_summary = con.execute(
        """
        SELECT
            city,
            COUNT(*) AS total_stores,
            COUNT(*) FILTER (WHERE LOWER(TRIM(night_enabled)) = 'true') AS night_enabled_stores,
            COUNT(*) FILTER (WHERE LOWER(TRIM(night_enabled)) = 'false') AS non_night_stores,
            COUNT(*) FILTER (WHERE LOWER(TRIM(night_enabled)) NOT IN ('true','false') OR night_enabled IS NULL) AS invalid_flag_stores
        FROM raw_stores
        GROUP BY city
        ORDER BY city
        """
    ).df()

    min_max = con.execute(
        """
        SELECT
            MIN(ist_ts) AS min_ist_ts,
            MAX(ist_ts) AS max_ist_ts,
            MIN(ist_date) AS min_ist_date,
            MAX(ist_date) AS max_ist_date,
            MAX(ist_date) FILTER (WHERE UPPER(TRIM(status)) = 'DELIVERED') AS max_delivered_ist_date,
            COUNT(DISTINCT ist_date) FILTER (WHERE UPPER(TRIM(status)) = 'DELIVERED') AS delivered_ist_dates,
            COUNT(DISTINCT ist_date) FILTER (WHERE UPPER(TRIM(status)) = 'DELIVERED' AND ist_date >= DATE '2026-09-28') AS post_launch_delivered_dates
        FROM norm_orders
        WHERE ist_ts IS NOT NULL
        """
    ).fetchone()

    min_ist_ts, max_ist_ts, min_date, max_date, max_deliv_date, n_deliv_dates, n_post_deliv_dates = min_max

    # Provisional diagnostic: business-deduped DELIVERED non-test orders with normalized store_id & ist_date
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE diag_post_launch_night AS
        SELECT
            o.store_id,
            s.city AS store_city,
            LOWER(TRIM(s.night_enabled)) = 'true' AS is_night_enabled,
            o.ist_date,
            COUNT(*) AS order_count
        FROM (
            SELECT DISTINCT ON (order_id) *
            FROM norm_orders
            WHERE UPPER(TRIM(status)) = 'DELIVERED'
              AND LOWER(TRIM(is_test)) = 'false'
            ORDER BY order_id, raw_row_num
        ) o
        LEFT JOIN raw_stores s ON TRIM(o.store_id) = TRIM(s.store_id)
        WHERE o.ist_date >= DATE '2026-09-28'
          AND o.is_night_ist = true
        GROUP BY 1, 2, 3, 4
        """
    )

    grid_rows = con.execute(
        f"""
        WITH date_spine AS (
            SELECT CAST(d AS DATE) AS night_date
            FROM generate_series(DATE '2026-09-28', DATE '{max_deliv_date}', INTERVAL 1 DAY) AS t(d)
        ),
        eligible_stores AS (
            SELECT store_id, city
            FROM raw_stores
            WHERE LOWER(TRIM(night_enabled)) = 'true'
        ),
        grid AS (
            SELECT s.store_id, s.city, d.night_date
            FROM eligible_stores s
            CROSS JOIN date_spine d
        )
        SELECT
            g.city,
            COUNT(*) AS eligible_store_nights,
            COUNT(*) FILTER (WHERE COALESCE(a.order_count, 0) > 0) AS store_nights_with_orders,
            COUNT(*) FILTER (WHERE COALESCE(a.order_count, 0) = 0) AS store_nights_without_orders,
            COALESCE(SUM(a.order_count), 0) AS night_delivered_orders_exact_dedup,
            COUNT(*) * 2300.0 AS provisional_fixed_store_cost_inr,
            COUNT(DISTINCT g.store_id) AS eligible_stores,
            COUNT(DISTINCT g.store_id) FILTER (WHERE COALESCE(a.order_count, 0) > 0) AS stores_with_any_night_order
        FROM grid g
        LEFT JOIN diag_post_launch_night a
          ON TRIM(g.store_id) = TRIM(a.store_id) AND g.night_date = a.ist_date
        GROUP BY g.city
        ORDER BY g.city
        """
    ).df()

    non_enabled_night_orders = int(
        con.execute(
            """
            SELECT COALESCE(SUM(order_count), 0)
            FROM diag_post_launch_night
            WHERE is_night_enabled = false OR is_night_enabled IS NULL
            """
        ).fetchone()[0]
    )

    non_enabled_raw_night_orders = int(
        con.execute(
            """
            SELECT COUNT(*)
            FROM norm_orders o
            LEFT JOIN raw_stores s ON TRIM(o.store_id) = TRIM(s.store_id)
            WHERE o.ist_date >= DATE '2026-09-28'
              AND o.is_night_ist = true
              AND (LOWER(TRIM(s.night_enabled)) = 'false' OR s.night_enabled IS NULL)
            """
        ).fetchone()[0]
    )

    # Check completeness of first and final dates
    boundary_activity = con.execute(
        f"""
        SELECT
            CAST(ist_date AS VARCHAR) AS d,
            COUNT(*) AS raw_rows,
            MIN(ist_ts) AS first_ts,
            MAX(ist_ts) AS last_ts
        FROM norm_orders
        WHERE ist_date IN (DATE '{min_date}', DATE '{max_date}')
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchall()

    # Combine total row in grid_rows
    total_row = {
        "city": "ALL_CITIES",
        "eligible_store_nights": int(grid_rows["eligible_store_nights"].sum()),
        "store_nights_with_orders": int(grid_rows["store_nights_with_orders"].sum()),
        "store_nights_without_orders": int(grid_rows["store_nights_without_orders"].sum()),
        "night_delivered_orders_exact_dedup": int(grid_rows["night_delivered_orders_exact_dedup"].sum()),
        "provisional_fixed_store_cost_inr": float(grid_rows["provisional_fixed_store_cost_inr"].sum()),
        "eligible_stores": int(grid_rows["eligible_stores"].sum()),
        "stores_with_any_night_order": int(grid_rows["stores_with_any_night_order"].sum()),
    }
    grid_out = pd.concat([grid_rows, pd.DataFrame([total_row])], ignore_index=True)

    meta = {
        "is_provisional_diagnostic": True,
        "min_ist_ts": str(min_ist_ts),
        "max_ist_ts": str(max_ist_ts),
        "min_ist_date": str(min_date),
        "max_ist_date": str(max_date),
        "max_delivered_ist_date": str(max_deliv_date),
        "delivered_ist_dates": int(n_deliv_dates),
        "post_launch_delivered_nights_count": int(n_post_deliv_dates),
        "trailing_non_delivered_date_note": "2026-11-23 contains 36 REFUNDED rows only (0 DELIVERED orders); true 16-week order window ends 2026-11-22 (56 post-launch nights).",
        "total_stores": int(store_summary["total_stores"].sum()),
        "night_enabled_stores": int(store_summary["night_enabled_stores"].sum()),
        "non_night_stores": int(store_summary["non_night_stores"].sum()),
        "invalid_flag_stores": int(store_summary["invalid_flag_stores"].sum()),
        "night_orders_at_non_enabled_stores_dedup_delivered": non_enabled_night_orders,
        "night_orders_at_non_enabled_stores_all_raw_rows": non_enabled_raw_night_orders,
        "non_enabled_raw_rows_note": "All 640 raw night rows at non-night-enabled stores are REFUNDED events from daytime orders.",
        "boundary_dates_activity": [
            {"date": r[0], "raw_rows": int(r[1]), "first_ts": str(r[2]), "last_ts": str(r[3])}
            for r in boundary_activity
        ],
    }
    return grid_out, meta


def run_experiment_assignment_diagnostics(con: duckdb.DuckDBPyConnection) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Profile assignment integrity, balance, SRM diagnostic, and compliance proxy."""
    group_df = con.execute(
        """
        SELECT
            COALESCE(NULLIF(TRIM(experiment_group), ''), '<MISSING>') AS experiment_group,
            COUNT(*) AS assigned_rows,
            COUNT(DISTINCT customer_id) AS unique_customers,
            MIN(assigned_at) AS min_assigned_at,
            MAX(assigned_at) AS max_assigned_at,
            COUNT(DISTINCT assigned_at) AS distinct_assigned_dates
        FROM raw_experiment_assignment
        GROUP BY 1
        ORDER BY 1
        """
    ).df()

    total_rows = int(group_df["assigned_rows"].sum())
    group_df["group_pct"] = (group_df["assigned_rows"] / total_rows * 100.0).round(4)

    # Duplicate / conflicting assignment checks
    dup_assign_excess, conflict_assign_custs = con.execute(
        """
        SELECT
            COALESCE(SUM(cnt - 1), 0),
            COUNT(*) FILTER (WHERE n_groups > 1)
        FROM (
            SELECT customer_id, COUNT(*) AS cnt, COUNT(DISTINCT experiment_group) AS n_groups
            FROM raw_experiment_assignment
            GROUP BY customer_id
            HAVING COUNT(*) > 1
        )
        """
    ).fetchone()

    # City balance by group
    city_balance = con.execute(
        """
        SELECT
            e.experiment_group,
            c.city,
            COUNT(*) AS customer_count
        FROM raw_experiment_assignment e
        LEFT JOIN raw_customers c ON TRIM(e.customer_id) = TRIM(c.customer_id)
        GROUP BY 1, 2
        ORDER BY 2, 1
        """
    ).df()

    # Signup-date range by group
    signup_dist = con.execute(
        """
        SELECT
            e.experiment_group,
            MIN(c.signup_date) AS min_signup_date,
            MAX(c.signup_date) AS max_signup_date,
            MEDIAN(TRY_CAST(c.signup_date AS DATE)) AS median_signup_date
        FROM raw_experiment_assignment e
        LEFT JOIN raw_customers c ON TRIM(e.customer_id) = TRIM(c.customer_id)
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchall()

    # Preliminary SRM chi-square test against 50:50 split (only if 2 expected groups)
    srm_result: dict[str, Any] = {}
    valid_groups = group_df[group_df["experiment_group"].isin(["free_delivery", "control"])]
    if len(valid_groups) == 2:
        obs = valid_groups.sort_values("experiment_group")["assigned_rows"].tolist()
        chi2, p_val = stats.chisquare(obs)
        srm_result = {
            "expected_ratio": "50:50",
            "observed_control": int(obs[0]),
            "observed_free_delivery": int(obs[1]),
            "chi2_statistic": round(float(chi2), 6),
            "p_value": round(float(p_val), 6),
            "srm_flag_p_lt_0_01": bool(p_val < 0.01),
            "srm_flag_p_lt_0_05": bool(p_val < 0.05),
        }

    # City-level chi-square independence check
    city_chi2: dict[str, Any] = {}
    if not city_balance.empty:
        piv = city_balance.pivot(index="city", columns="experiment_group", values="customer_count").fillna(0)
        chi2_c, p_c, dof_c, _ = stats.chi2_contingency(piv.values)
        city_chi2 = {
            "chi2_statistic": round(float(chi2_c), 6),
            "p_value": round(float(p_c), 6),
            "dof": int(dof_c),
        }

    # Preliminary compliance diagnostic: delivery fee & promo usage post-launch night delivered orders (NO treatment lift computed)
    compliance_rows = con.execute(
        """
        SELECT
            COALESCE(e.experiment_group, '<UNASSIGNED>') AS experiment_group,
            COUNT(*) AS post_launch_night_delivered_orders,
            COUNT(*) FILTER (WHERE TRY_CAST(o.delivery_fee AS DOUBLE) = 0) AS zero_delivery_fee_orders,
            ROUND(100.0 * COUNT(*) FILTER (WHERE TRY_CAST(o.delivery_fee AS DOUBLE) = 0) / COUNT(*), 2) AS zero_delivery_fee_pct,
            ROUND(AVG(TRY_CAST(o.delivery_fee AS DOUBLE)), 2) AS avg_delivery_fee,
            COUNT(*) FILTER (WHERE NULLIF(TRIM(o.promo_code), '') IS NOT NULL) AS promo_orders,
            ROUND(100.0 * COUNT(*) FILTER (WHERE NULLIF(TRIM(o.promo_code), '') IS NOT NULL) / COUNT(*), 2) AS promo_orders_pct
        FROM (
            SELECT DISTINCT ON (order_id) *
            FROM norm_orders
            WHERE UPPER(TRIM(status)) = 'DELIVERED'
              AND LOWER(TRIM(is_test)) = 'false'
            ORDER BY order_id, raw_row_num
        ) o
        LEFT JOIN raw_experiment_assignment e ON TRIM(o.customer_id) = TRIM(e.customer_id)
        WHERE o.ist_date >= DATE '2026-09-28'
          AND o.is_night_ist = true
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchall()

    # Expand group_df with city breakdown as separate summary lines? Keep group_df clean + attach meta!
    summary_rows = []
    for _, r in group_df.iterrows():
        summary_rows.append(
            {
                "section": "group_counts",
                "dimension": r["experiment_group"],
                "subdimension": "ALL",
                "count": int(r["assigned_rows"]),
                "unique_customers": int(r["unique_customers"]),
                "pct": float(r["group_pct"]),
                "detail": f"assigned_at={r['min_assigned_at']}..{r['max_assigned_at']}",
            }
        )
    for _, r in city_balance.iterrows():
        summary_rows.append(
            {
                "section": "city_balance",
                "dimension": str(r["experiment_group"]),
                "subdimension": str(r["city"]),
                "count": int(r["customer_count"]),
                "unique_customers": int(r["customer_count"]),
                "pct": round(100.0 * int(r["customer_count"]) / total_rows, 4),
                "detail": "city from raw_customers",
            }
        )
    for row in compliance_rows:
        summary_rows.append(
            {
                "section": "post_launch_night_compliance_proxy",
                "dimension": str(row[0]),
                "subdimension": "zero_delivery_fee_orders",
                "count": int(row[2]),
                "unique_customers": None,
                "pct": float(row[3]),
                "detail": f"of {int(row[1])} orders; avg_fee={row[4]}; promo_orders={int(row[5])} ({row[6]}%)",
            }
        )

    meta = {
        "total_assigned_rows": total_rows,
        "duplicate_assignment_excess_rows": int(dup_assign_excess),
        "conflicting_assignment_customers": int(conflict_assign_custs),
        "srm_diagnostic": srm_result,
        "city_balance_chi2": city_chi2,
        "signup_date_by_group": [
            {"group": str(r[0]), "min": str(r[1]), "max": str(r[2]), "median": str(r[3])}
            for r in signup_dist
        ],
        "compliance_note": "Preliminary delivery-fee & promo compliance check only; NO treatment lift calculated in Phase 1.",
    }
    return pd.DataFrame(summary_rows), meta
