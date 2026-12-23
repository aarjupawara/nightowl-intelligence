"""Atomic reproducible DuckDB analytical warehouse builder (Phase 3)."""

from __future__ import annotations

import json
import shutil
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb
import psutil

from src.config_loader import PROJECT_ROOT, get_cost_policies_config, get_project_config

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
QUARANTINE_DIR = PROJECT_ROOT / "data" / "quarantine"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
WAREHOUSE_PATH = PROCESSED_DIR / "nightowl.duckdb"
WAREHOUSE_VERSION = "3.0.0"


def _pq(path: Path) -> str:
    return path.resolve().as_posix().replace("'", "''")


def build_warehouse(
    processed_dir: Path = PROCESSED_DIR,
    quarantine_dir: Path = QUARANTINE_DIR,
    db_path: Path = WAREHOUSE_PATH,
    memory_limit: str = "400MB",
    threads: int = 2,
) -> dict[str, Any]:
    """Build staged DuckDB warehouse with dims, facts, experiment spines & marts, then swap atomically."""
    t0 = time.perf_counter()
    proc = psutil.Process()
    vm_start = psutil.virtual_memory()
    peak_rss_mb = proc.memory_info().rss / (1024 ** 2)

    proj_cfg = get_project_config()
    cost_cfg = get_cost_policies_config()
    goods_margin = Decimal(str(cost_cfg["parameters"]["gross_margin_on_goods"]))
    packaging_cost = Decimal(str(cost_cfg["parameters"]["packaging_cost_per_order"]))
    store_night_fixed = Decimal(str(cost_cfg["parameters"]["night_store_cost_per_store_per_night_inr"]))
    launch_date = proj_cfg["time"]["launch_date_ist"]
    week1_start = proj_cfg["time"]["dataset_start_date"]

    run_id = datetime.now(timezone.utc).strftime("wh_%Y%m%dT%H%M%SZ")
    tmp_db = db_path.parent / f".tmp_{run_id}.duckdb"
    spill_dir = db_path.parent / f"_tmp_wh_spill_{run_id}"
    spill_dir.mkdir(parents=True, exist_ok=True)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(tmp_db))
    try:
        con.execute(f"SET memory_limit = '{memory_limit}'")
        con.execute(f"SET threads = {int(threads)}")
        con.execute(f"SET temp_directory = '{_pq(spill_dir)}'")
        con.execute("SET preserve_insertion_order = false")

        # ------------------------------------------------------------------
        # 1. STAGING VIEWS (directly referencing curated Phase 2 Parquet)
        # ------------------------------------------------------------------
        for name in [
            "clean_delivered_orders",
            "clean_order_outcomes",
            "clean_refund_events",
            "refund_totals_by_order",
            "clean_customers",
            "clean_stores",
            "clean_riders",
            "clean_experiment_assignments",
            "experiment_user_spine",
            "eligible_store_nights",
            "rider_cost_dimension",
        ]:
            con.execute(
                f"CREATE OR REPLACE VIEW stg_{name} AS SELECT * FROM read_parquet('{_pq(processed_dir / (name + '.parquet'))}')"
            )
        con.execute(
            f"CREATE OR REPLACE VIEW stg_row_lineage AS SELECT * FROM read_parquet('{_pq(quarantine_dir / 'row_lineage.parquet')}')"
        )

        # ------------------------------------------------------------------
        # 2. DIMENSIONS (9 validated tables)
        # ------------------------------------------------------------------
        con.execute(
            """
            CREATE TABLE dim_city AS
            SELECT DISTINCT city AS city_name, city AS canonical_city
            FROM stg_clean_stores
            ORDER BY city_name
            """
        )
        con.execute(
            """
            CREATE TABLE dim_customer AS
            SELECT
                c.customer_id,
                c.city AS customer_city,
                c.signup_date,
                e.experiment_group,
                e.assigned_at
            FROM stg_clean_customers c
            LEFT JOIN stg_clean_experiment_assignments e ON c.customer_id = e.customer_id
            ORDER BY c.customer_id
            """
        )
        con.execute(
            """
            CREATE TABLE dim_store AS
            SELECT store_id, city AS store_city, night_enabled
            FROM stg_clean_stores
            ORDER BY store_id
            """
        )
        con.execute(
            """
            CREATE TABLE dim_rider AS
            SELECT rider_id, city AS rider_city
            FROM stg_clean_riders
            ORDER BY rider_id
            """
        )
        con.execute(
            f"""
            CREATE TABLE dim_date AS
            WITH bounds AS (
                SELECT MIN(ist_date) AS min_d, MAX(ist_date) AS max_d FROM stg_clean_delivered_orders
            ),
            dates AS (
                SELECT CAST(d AS DATE) AS date_ist
                FROM bounds, generate_series(bounds.min_d, bounds.max_d, INTERVAL 1 DAY) AS t(d)
            )
            SELECT
                date_ist,
                CAST(FLOOR(DATE_DIFF('day', DATE '{week1_start}', date_ist) / 7) + 1 AS INTEGER) AS week_num,
                CAST(DATE '{week1_start}' + CAST(FLOOR(DATE_DIFF('day', DATE '{week1_start}', date_ist) / 7) * 7 AS INTEGER) AS DATE) AS week_start_date,
                STRFTIME(date_ist, '%a') AS day_of_week,
                CAST(EXTRACT(ISODOW FROM date_ist) AS INTEGER) AS iso_dow,
                (EXTRACT(ISODOW FROM date_ist) IN (6, 7)) AS is_weekend,
                (date_ist >= DATE '{launch_date}') AS is_post_launch,
                CASE
                    WHEN date_ist >= DATE '{launch_date}'
                        THEN CAST(FLOOR(DATE_DIFF('day', DATE '{launch_date}', date_ist) / 7) + 1 AS INTEGER)
                    ELSE CAST(FLOOR(DATE_DIFF('day', DATE '{launch_date}', date_ist) / 7) AS INTEGER)
                END AS launch_relative_week
            FROM dates
            ORDER BY date_ist
            """
        )
        con.execute(
            """
            CREATE TABLE dim_rider_cost AS
            SELECT hour AS hour_ist, CAST(rider_cost_per_order AS DECIMAL(10, 2)) AS rider_cost_per_order
            FROM stg_rider_cost_dimension
            ORDER BY hour
            """
        )
        con.execute(
            """
            CREATE TABLE dim_hour AS
            SELECT
                h.hour_ist,
                (h.hour_ist BETWEEN 0 AND 3) AS is_night_ist,
                CASE WHEN h.hour_ist BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS day_night_label,
                CASE
                    WHEN h.hour_ist BETWEEN 0 AND 3 THEN 'night_00_03'
                    WHEN h.hour_ist IN (4, 5) THEN 'early_morning_04_05'
                    WHEN h.hour_ist BETWEEN 6 AND 11 THEN 'morning_06_11'
                    WHEN h.hour_ist BETWEEN 12 AND 17 THEN 'afternoon_12_17'
                    WHEN h.hour_ist BETWEEN 18 AND 21 THEN 'evening_18_21'
                    ELSE 'late_evening_22_23'
                END AS hour_band,
                CASE
                    WHEN h.hour_ist BETWEEN 0 AND 3 THEN 'peak_night_58'
                    WHEN h.hour_ist IN (4, 5, 22, 23) THEN 'shoulder_42'
                    ELSE 'standard_day_34'
                END AS cost_band,
                rc.rider_cost_per_order
            FROM generate_series(0, 23) AS t(h_raw)
            CROSS JOIN LATERAL (SELECT CAST(h_raw AS INTEGER) AS hour_ist) h
            INNER JOIN dim_rider_cost rc ON h.hour_ist = rc.hour_ist
            ORDER BY h.hour_ist
            """
        )
        con.execute(
            """
            CREATE TABLE dim_experiment_group AS
            SELECT * FROM (VALUES
                ('free_delivery', 'Treatment: Free night delivery fee'),
                ('control', 'Control: Standard delivery fee')
            ) AS t(experiment_group, description)
            """
        )
        con.execute(
            """
            CREATE TABLE dim_promotion AS
            SELECT
                COALESCE(promo_code, 'NO_PROMO') AS promo_code,
                (promo_code IS NOT NULL) AS is_promo_applied,
                COUNT(*) AS delivered_orders_all_16w
            FROM stg_clean_delivered_orders
            GROUP BY 1, 2
            ORDER BY 3 DESC
            """
        )

        # ------------------------------------------------------------------
        # 3. FACTS (exact DECIMAL(18,4) intermediate precision — NO early rounding!)
        # ------------------------------------------------------------------
        con.execute(
            f"""
            CREATE TABLE fact_delivered_orders AS
            SELECT
                o.order_id,
                o.customer_id,
                o.store_id,
                o.rider_id,
                o.store_city AS city,
                o.ist_ts,
                o.ist_date,
                o.ist_hour,
                h.hour_band,
                h.day_night_label,
                d.week_num,
                d.launch_relative_week,
                o.is_night_ist,
                o.is_post_launch_ist,
                c.experiment_group,
                COALESCE(o.promo_code, 'NO_PROMO') AS promo_code,
                CAST(o.gmv_inr AS DECIMAL(18, 2)) AS gmv_inr,
                CAST(o.discount_inr AS DECIMAL(18, 2)) AS discount_inr,
                CAST(o.delivery_fee_inr AS DECIMAL(18, 2)) AS delivery_fee_inr,
                CAST(COALESCE(r.total_refund_gmv_abs_inr, 0.00) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
                CAST(o.gmv_inr - COALESCE(r.total_refund_gmv_abs_inr, 0.00) AS DECIMAL(18, 2)) AS net_gmv_inr,
                (r.order_id IS NOT NULL) AS has_refund,
                -- Exact 4-decimal intermediate financials (0.22 * (GMV - discount) + delivery_fee)
                CAST(CAST({goods_margin} AS DECIMAL(10, 4)) * (o.gmv_inr - o.discount_inr) + o.delivery_fee_inr AS DECIMAL(18, 4)) AS net_revenue_inr,
                CAST(rc.rider_cost_per_order AS DECIMAL(18, 4)) AS rider_cost_inr,
                CAST({packaging_cost} AS DECIMAL(18, 4)) AS packaging_cost_inr,
                CAST(
                    (CAST({goods_margin} AS DECIMAL(10, 4)) * (o.gmv_inr - o.discount_inr) + o.delivery_fee_inr)
                    - rc.rider_cost_per_order
                    - CAST({packaging_cost} AS DECIMAL(18, 4))
                    AS DECIMAL(18, 4)
                ) AS variable_contribution_inr,
                o.promised_minutes,
                o.delivered_minutes,
                (o.delivered_minutes <= o.promised_minutes) AS is_on_time,
                CAST(GREATEST(o.delivered_minutes - o.promised_minutes, 0) AS DECIMAL(10, 2)) AS lateness_minutes,
                CASE WHEN o.gmv_inr > 0 THEN CAST(o.discount_inr / o.gmv_inr AS DECIMAL(10, 6)) ELSE NULL END AS discount_rate,
                CASE WHEN c.signup_date IS NOT NULL THEN DATE_DIFF('day', c.signup_date, o.ist_date) ELSE NULL END AS customer_tenure_days
            FROM stg_clean_delivered_orders o
            INNER JOIN dim_customer c ON o.customer_id = c.customer_id
            INNER JOIN dim_date d ON o.ist_date = d.date_ist
            INNER JOIN dim_hour h ON o.ist_hour = h.hour_ist
            INNER JOIN dim_rider_cost rc ON o.ist_hour = rc.hour_ist
            LEFT JOIN stg_refund_totals_by_order r ON o.order_id = r.order_id
            """
        )

        con.execute(
            """
            CREATE TABLE fact_refund_events AS
            SELECT
                r.refund_order_id,
                r.parent_order_id,
                r.customer_id,
                r.store_id,
                r.refund_ist_ts,
                r.refund_ist_date,
                r.is_trailing_after_order_window,
                f.ist_ts AS parent_ist_ts,
                f.ist_date AS parent_ist_date,
                f.city AS parent_city,
                f.hour_band AS parent_hour_band,
                f.is_night_ist AS parent_is_night_ist,
                f.is_post_launch_ist AS parent_is_post_launch_ist,
                f.experiment_group AS parent_experiment_group,
                r.refund_gmv_raw_inr,
                r.refund_gmv_abs_inr,
                r.refund_type
            FROM stg_clean_refund_events r
            INNER JOIN fact_delivered_orders f ON r.parent_order_id = f.order_id
            """
        )

        con.execute(
            """
            CREATE TABLE fact_order_outcomes AS
            SELECT
                o.order_id,
                o.customer_id,
                o.store_id,
                o.rider_id,
                s.store_city AS city,
                o.ist_ts,
                o.ist_date,
                o.ist_hour,
                h.hour_band,
                d.week_num,
                o.is_night_ist,
                o.is_post_launch_ist,
                c.experiment_group,
                o.status,
                (o.status = 'DELIVERED') AS is_delivered,
                (o.status = 'CANCELLED') AS is_cancelled,
                o.gmv_inr,
                o.discount_inr,
                o.delivery_fee_inr,
                COALESCE(o.promo_code, 'NO_PROMO') AS promo_code,
                o.promised_minutes,
                o.delivered_minutes
            FROM stg_clean_order_outcomes o
            INNER JOIN dim_store s ON o.store_id = s.store_id
            INNER JOIN dim_customer c ON o.customer_id = c.customer_id
            INNER JOIN dim_date d ON o.ist_date = d.date_ist
            INNER JOIN dim_hour h ON o.ist_hour = h.hour_ist
            """
        )

        # Store-night financial ledger (calendar-driven 896 rows, zero-order nights preserved!)
        con.execute(
            f"""
            CREATE TABLE fact_store_night_costs AS
            WITH night_agg AS (
                SELECT
                    store_id,
                    ist_date AS night_date,
                    COUNT(*) AS delivered_night_orders,
                    CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                    CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
                    CAST(SUM(net_gmv_inr) AS DECIMAL(18, 2)) AS net_gmv_inr,
                    CAST(SUM(net_revenue_inr) AS DECIMAL(18, 4)) AS net_revenue_inr,
                    CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 4)) AS variable_contribution_inr
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
                GROUP BY 1, 2
            )
            SELECT
                sn.store_id,
                sn.city,
                sn.night_date,
                sn.week_num,
                TRUE AS night_enabled,
                CAST(sn.fixed_store_night_cost_inr AS DECIMAL(18, 4)) AS fixed_store_night_cost_inr,
                COALESCE(a.delivered_night_orders, 0) AS delivered_night_orders,
                CAST(COALESCE(a.gross_gmv_inr, 0) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                CAST(COALESCE(a.refund_gmv_abs_inr, 0) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
                CAST(COALESCE(a.net_gmv_inr, 0) AS DECIMAL(18, 2)) AS net_gmv_inr,
                CAST(COALESCE(a.net_revenue_inr, 0) AS DECIMAL(18, 4)) AS net_revenue_inr,
                CAST(COALESCE(a.variable_contribution_inr, 0) AS DECIMAL(18, 4)) AS variable_contribution_inr,
                CAST(COALESCE(a.variable_contribution_inr, 0) - sn.fixed_store_night_cost_inr AS DECIMAL(18, 4)) AS operating_contribution_inr,
                CASE
                    WHEN COALESCE(a.delivered_night_orders, 0) > 0
                        THEN CAST((COALESCE(a.variable_contribution_inr, 0) - sn.fixed_store_night_cost_inr) / a.delivered_night_orders AS DECIMAL(18, 4))
                    ELSE NULL
                END AS contribution_per_order_inr,
                (COALESCE(a.delivered_night_orders, 0) = 0) AS is_zero_order_store_night,
                CASE
                    WHEN COALESCE(a.delivered_night_orders, 0) > 0 AND (a.variable_contribution_inr / a.delivered_night_orders) > 0
                        THEN CAST(CEIL(sn.fixed_store_night_cost_inr / (a.variable_contribution_inr / a.delivered_night_orders)) AS INTEGER)
                    ELSE NULL
                END AS break_even_orders
            FROM stg_eligible_store_nights sn
            LEFT JOIN night_agg a ON sn.store_id = a.store_id AND sn.night_date = a.night_date
            ORDER BY sn.store_id, sn.night_date
            """
        )

        # Descriptive order-level fixed-cost allocation helper view (never double counts; empty nights unallocated!)
        con.execute(
            """
            CREATE VIEW v_delivered_orders_with_alloc AS
            SELECT
                f.*,
                CASE
                    WHEN f.is_post_launch_ist AND f.is_night_ist AND sn.delivered_night_orders > 0
                        THEN CAST(sn.fixed_store_night_cost_inr / sn.delivered_night_orders AS DECIMAL(18, 6))
                    ELSE CAST(0 AS DECIMAL(18, 6))
                END AS allocated_store_night_cost_inr,
                CAST(
                    f.variable_contribution_inr - CASE
                        WHEN f.is_post_launch_ist AND f.is_night_ist AND sn.delivered_night_orders > 0
                            THEN sn.fixed_store_night_cost_inr / sn.delivered_night_orders
                        ELSE 0
                    END
                    AS DECIMAL(18, 4)
                ) AS allocated_operating_contribution_inr
            FROM fact_delivered_orders f
            LEFT JOIN fact_store_night_costs sn
              ON f.store_id = sn.store_id AND f.ist_date = sn.night_date AND f.is_night_ist = TRUE AND f.is_post_launch_ist = TRUE
            """
        )

        # ------------------------------------------------------------------
        # 4. EXPERIMENT ANALYTICAL SPINES (42,000 users & 336,000 user-weeks)
        # ------------------------------------------------------------------
        con.execute(
            """
            CREATE TABLE mart_experiment_user_activity AS
            WITH pre_agg AS (
                SELECT
                    customer_id,
                    COUNT(*) AS pre_launch_orders,
                    CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS pre_launch_gmv_inr
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = FALSE
                GROUP BY 1
            ),
            post_agg AS (
                SELECT
                    customer_id,
                    COUNT(*) FILTER (WHERE is_night_ist) AS post_night_orders,
                    COUNT(*) FILTER (WHERE NOT is_night_ist) AS post_day_orders,
                    COUNT(*) AS post_total_orders,
                    CAST(COALESCE(SUM(gmv_inr) FILTER (WHERE is_night_ist), 0) AS DECIMAL(18, 2)) AS post_night_gmv_inr,
                    CAST(COALESCE(SUM(discount_inr) FILTER (WHERE is_night_ist), 0) AS DECIMAL(18, 2)) AS post_night_discount_inr,
                    CAST(COALESCE(SUM(delivery_fee_inr) FILTER (WHERE is_night_ist), 0) AS DECIMAL(18, 2)) AS post_night_delivery_fee_inr,
                    CAST(COALESCE(SUM(variable_contribution_inr) FILTER (WHERE is_night_ist), 0) AS DECIMAL(18, 4)) AS post_night_var_contrib_inr,
                    CAST(COALESCE(SUM(refund_gmv_abs_inr) FILTER (WHERE is_night_ist), 0) AS DECIMAL(18, 2)) AS post_night_refund_inr,
                    CAST(COALESCE(SUM(variable_contribution_inr), 0) AS DECIMAL(18, 4)) AS post_total_var_contrib_inr
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = TRUE
                GROUP BY 1
            ),
            cancel_agg AS (
                SELECT
                    customer_id,
                    COUNT(*) FILTER (WHERE is_post_launch_ist AND is_night_ist) AS post_night_cancellations,
                    COUNT(*) FILTER (WHERE is_post_launch_ist) AS post_total_cancellations
                FROM fact_order_outcomes
                WHERE is_cancelled = TRUE
                GROUP BY 1
            )
            SELECT
                s.customer_id,
                s.experiment_group,
                s.customer_city,
                s.signup_date,
                s.assigned_at,
                COALESCE(pr.pre_launch_orders, 0) AS pre_launch_orders,
                CAST(COALESCE(pr.pre_launch_gmv_inr, 0) AS DECIMAL(18, 2)) AS pre_launch_gmv_inr,
                COALESCE(pa.post_night_orders, 0) AS post_night_orders,
                COALESCE(pa.post_day_orders, 0) AS post_day_orders,
                COALESCE(pa.post_total_orders, 0) AS post_total_orders,
                (COALESCE(pa.post_night_orders, 0) >= 1) AS converted_night,
                (COALESCE(pa.post_night_orders, 0) >= 2) AS repeat_night,
                CAST(COALESCE(pa.post_night_gmv_inr, 0) AS DECIMAL(18, 2)) AS post_night_gmv_inr,
                CAST(COALESCE(pa.post_night_discount_inr, 0) AS DECIMAL(18, 2)) AS post_night_discount_inr,
                CAST(COALESCE(pa.post_night_delivery_fee_inr, 0) AS DECIMAL(18, 2)) AS post_night_delivery_fee_inr,
                CAST(COALESCE(pa.post_night_var_contrib_inr, 0) AS DECIMAL(18, 4)) AS post_night_var_contrib_inr,
                CAST(COALESCE(pa.post_night_refund_inr, 0) AS DECIMAL(18, 2)) AS post_night_refund_inr,
                CAST(COALESCE(pa.post_total_var_contrib_inr, 0) AS DECIMAL(18, 4)) AS post_total_var_contrib_inr,
                COALESCE(ca.post_night_cancellations, 0) AS post_night_cancellations,
                COALESCE(ca.post_total_cancellations, 0) AS post_total_cancellations
            FROM stg_experiment_user_spine s
            LEFT JOIN pre_agg pr ON s.customer_id = pr.customer_id
            LEFT JOIN post_agg pa ON s.customer_id = pa.customer_id
            LEFT JOIN cancel_agg ca ON s.customer_id = ca.customer_id
            ORDER BY s.customer_id
            """
        )

        # Complete 42,000 x 8 post-launch weeks = 336,000 user-weeks spine
        con.execute(
            """
            CREATE TABLE mart_experiment_user_week AS
            WITH post_weeks AS (
                SELECT DISTINCT week_num, launch_relative_week
                FROM dim_date
                WHERE is_post_launch = TRUE
                ORDER BY week_num
            ),
            uw_orders AS (
                SELECT
                    customer_id,
                    week_num,
                    COUNT(*) FILTER (WHERE is_night_ist) AS night_orders,
                    COUNT(*) FILTER (WHERE NOT is_night_ist) AS day_orders,
                    CAST(COALESCE(SUM(gmv_inr) FILTER (WHERE is_night_ist), 0) AS DECIMAL(18, 2)) AS night_gmv_inr,
                    CAST(COALESCE(SUM(variable_contribution_inr) FILTER (WHERE is_night_ist), 0) AS DECIMAL(18, 4)) AS night_var_contrib_inr
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = TRUE
                GROUP BY 1, 2
            )
            SELECT
                s.customer_id,
                s.experiment_group,
                s.customer_city,
                w.week_num,
                w.launch_relative_week,
                COALESCE(u.night_orders, 0) AS night_orders,
                COALESCE(u.day_orders, 0) AS day_orders,
                CAST(COALESCE(u.night_gmv_inr, 0) AS DECIMAL(18, 2)) AS night_gmv_inr,
                CAST(COALESCE(u.night_var_contrib_inr, 0) AS DECIMAL(18, 4)) AS night_var_contrib_inr
            FROM stg_experiment_user_spine s
            CROSS JOIN post_weeks w
            LEFT JOIN uw_orders u ON s.customer_id = u.customer_id AND w.week_num = u.week_num
            """
        )

        # ------------------------------------------------------------------
        # 5. ANALYTICAL MARTS (compact, reusable, exact weighted math)
        # ------------------------------------------------------------------
        con.execute(
            """
            CREATE VIEW mart_executive_kpis AS
            WITH orders_agg AS (
                SELECT
                    COUNT(*) AS post_launch_delivered_orders,
                    COUNT(*) FILTER (WHERE is_night_ist) AS night_orders,
                    COUNT(*) FILTER (WHERE NOT is_night_ist) AS day_orders,
                    CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                    CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
                    CAST(SUM(net_gmv_inr) AS DECIMAL(18, 2)) AS net_gmv_inr,
                    CAST(SUM(variable_contribution_inr) FILTER (WHERE is_night_ist) AS DECIMAL(18, 4)) AS night_var_contrib_inr,
                    CAST(SUM(variable_contribution_inr) FILTER (WHERE NOT is_night_ist) AS DECIMAL(18, 4)) AS day_var_contrib_inr,
                    COUNT(*) FILTER (WHERE is_on_time) AS on_time_orders
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = TRUE
            ),
            sn_agg AS (
                SELECT CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18, 4)) AS fixed_cost_inr
                FROM fact_store_night_costs
            ),
            rep_agg AS (
                SELECT
                    COUNT(*) FILTER (WHERE post_night_orders >= 1) AS night_users,
                    COUNT(*) FILTER (WHERE post_night_orders >= 2) AS repeat_night_users
                FROM mart_experiment_user_activity
            )
            SELECT
                o.*,
                s.fixed_cost_inr AS night_fixed_cost_inr,
                CAST(o.night_var_contrib_inr - s.fixed_cost_inr AS DECIMAL(18, 4)) AS night_operating_contrib_inr,
                CAST((o.night_var_contrib_inr - s.fixed_cost_inr) / NULLIF(o.night_orders, 0) AS DECIMAL(18, 4)) AS night_contrib_per_order_inr,
                CAST(o.day_var_contrib_inr / NULLIF(o.day_orders, 0) AS DECIMAL(18, 4)) AS day_contrib_per_order_inr,
                ROUND(100.0 * o.night_orders / NULLIF(o.post_launch_delivered_orders, 0), 4) AS night_order_share_pct,
                ROUND(100.0 * o.on_time_orders / NULLIF(o.post_launch_delivered_orders, 0), 4) AS on_time_pct,
                ROUND(100.0 * r.repeat_night_users / NULLIF(r.night_users, 0), 4) AS night_repeat_rate_pct
            FROM orders_agg o, sn_agg s, rep_agg r
            """
        )

        con.execute(
            """
            CREATE TABLE mart_city_profitability AS
            WITH o AS (
                SELECT
                    city,
                    day_night_label,
                    COUNT(*) AS delivered_orders,
                    CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                    CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
                    CAST(SUM(net_gmv_inr) AS DECIMAL(18, 2)) AS net_gmv_inr,
                    CAST(SUM(discount_inr) AS DECIMAL(18, 2)) AS discount_inr,
                    CAST(SUM(delivery_fee_inr) AS DECIMAL(18, 2)) AS delivery_fee_inr,
                    CAST(SUM(net_revenue_inr) AS DECIMAL(18, 4)) AS net_revenue_inr,
                    CAST(SUM(rider_cost_inr) AS DECIMAL(18, 4)) AS rider_cost_inr,
                    CAST(SUM(packaging_cost_inr) AS DECIMAL(18, 4)) AS packaging_cost_inr,
                    CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 4)) AS variable_contribution_inr,
                    COUNT(*) FILTER (WHERE is_on_time) AS on_time_orders
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = TRUE
                GROUP BY 1, 2
            ),
            sn AS (
                SELECT city, CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18, 4)) AS fixed_cost_inr
                FROM fact_store_night_costs
                GROUP BY 1
            )
            SELECT
                o.city,
                o.day_night_label,
                o.delivered_orders,
                o.gross_gmv_inr,
                o.refund_gmv_abs_inr,
                o.net_gmv_inr,
                ROUND(CAST(o.gross_gmv_inr AS DOUBLE) / NULLIF(o.delivered_orders, 0), 2) AS aov_inr,
                ROUND(CAST(o.discount_inr AS DOUBLE) / NULLIF(o.delivered_orders, 0), 2) AS avg_discount_inr,
                o.discount_inr,
                o.delivery_fee_inr,
                o.net_revenue_inr,
                o.rider_cost_inr,
                o.packaging_cost_inr,
                o.variable_contribution_inr,
                CAST(CASE WHEN o.day_night_label = 'Night' THEN COALESCE(sn.fixed_cost_inr, 0) ELSE 0 END AS DECIMAL(18, 4)) AS fixed_store_night_cost_inr,
                CAST(o.variable_contribution_inr - CASE WHEN o.day_night_label = 'Night' THEN COALESCE(sn.fixed_cost_inr, 0) ELSE 0 END AS DECIMAL(18, 4)) AS operating_contribution_inr,
                ROUND(CAST(o.variable_contribution_inr - CASE WHEN o.day_night_label = 'Night' THEN COALESCE(sn.fixed_cost_inr, 0) ELSE 0 END AS DOUBLE) / NULLIF(o.delivered_orders, 0), 2) AS contribution_per_order_inr,
                ROUND(100.0 * CAST(o.refund_gmv_abs_inr AS DOUBLE) / NULLIF(CAST(o.gross_gmv_inr AS DOUBLE), 0), 4) AS refund_rate_pct,
                ROUND(100.0 * o.on_time_orders / NULLIF(o.delivered_orders, 0), 4) AS on_time_pct
            FROM o
            LEFT JOIN sn ON o.city = sn.city
            ORDER BY o.city, o.day_night_label
            """
        )

        con.execute(
            """
            CREATE TABLE mart_hourly_economics AS
            SELECT
                ist_hour,
                day_night_label,
                hour_band,
                COUNT(*) AS delivered_orders,
                CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
                CAST(SUM(net_gmv_inr) AS DECIMAL(18, 2)) AS net_gmv_inr,
                ROUND(CAST(SUM(gmv_inr) AS DOUBLE) / NULLIF(COUNT(*), 0), 2) AS aov_inr,
                ROUND(CAST(SUM(discount_inr) AS DOUBLE) / NULLIF(COUNT(*), 0), 2) AS avg_discount_inr,
                CAST(SUM(delivery_fee_inr) AS DECIMAL(18, 2)) AS delivery_fee_inr,
                CAST(SUM(net_revenue_inr) AS DECIMAL(18, 4)) AS net_revenue_inr,
                CAST(SUM(rider_cost_inr) AS DECIMAL(18, 4)) AS rider_cost_inr,
                CAST(SUM(packaging_cost_inr) AS DECIMAL(18, 4)) AS packaging_cost_inr,
                CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 4)) AS variable_contribution_inr,
                CAST(SUM(allocated_store_night_cost_inr) AS DECIMAL(18, 4)) AS allocated_fixed_cost_inr,
                CAST(SUM(allocated_operating_contribution_inr) AS DECIMAL(18, 4)) AS operating_contribution_allocated_inr,
                ROUND(CAST(SUM(allocated_operating_contribution_inr) AS DOUBLE) / NULLIF(COUNT(*), 0), 2) AS contribution_per_order_inr,
                ROUND(100.0 * CAST(SUM(refund_gmv_abs_inr) AS DOUBLE) / NULLIF(CAST(SUM(gmv_inr) AS DOUBLE), 0), 4) AS refund_rate_pct,
                ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / NULLIF(COUNT(*), 0), 4) AS on_time_pct
            FROM v_delivered_orders_with_alloc
            WHERE is_post_launch_ist = TRUE
            GROUP BY 1, 2, 3
            ORDER BY 1
            """
        )

        con.execute(
            """
            CREATE TABLE mart_city_hour_economics AS
            SELECT
                city,
                ist_hour,
                day_night_label,
                COUNT(*) AS delivered_orders,
                CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                CAST(SUM(net_gmv_inr) AS DECIMAL(18, 2)) AS net_gmv_inr,
                CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 4)) AS variable_contribution_inr,
                CAST(SUM(allocated_store_night_cost_inr) AS DECIMAL(18, 4)) AS allocated_fixed_cost_inr,
                CAST(SUM(allocated_operating_contribution_inr) AS DECIMAL(18, 4)) AS operating_contribution_allocated_inr,
                ROUND(CAST(SUM(allocated_operating_contribution_inr) AS DOUBLE) / NULLIF(COUNT(*), 0), 2) AS contribution_per_order_inr,
                ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / NULLIF(COUNT(*), 0), 4) AS on_time_pct
            FROM v_delivered_orders_with_alloc
            WHERE is_post_launch_ist = TRUE
            GROUP BY 1, 2, 3
            ORDER BY 1, 2
            """
        )

        con.execute(
            """
            CREATE TABLE mart_weekly_trends AS
            WITH o AS (
                SELECT
                    week_num,
                    launch_relative_week,
                    is_post_launch_ist,
                    day_night_label,
                    COUNT(*) AS delivered_orders,
                    CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                    CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
                    CAST(SUM(net_gmv_inr) AS DECIMAL(18, 2)) AS net_gmv_inr,
                    CAST(SUM(net_revenue_inr) AS DECIMAL(18, 4)) AS net_revenue_inr,
                    CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 4)) AS variable_contribution_inr,
                    COUNT(*) FILTER (WHERE is_on_time) AS on_time_orders
                FROM fact_delivered_orders
                GROUP BY 1, 2, 3, 4
            ),
            sn AS (
                SELECT week_num, CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18, 4)) AS fixed_cost_inr
                FROM fact_store_night_costs
                GROUP BY 1
            )
            SELECT
                o.*,
                CAST(CASE WHEN o.day_night_label = 'Night' AND o.is_post_launch_ist THEN COALESCE(sn.fixed_cost_inr, 0) ELSE 0 END AS DECIMAL(18, 4)) AS fixed_store_night_cost_inr,
                CAST(o.variable_contribution_inr - CASE WHEN o.day_night_label = 'Night' AND o.is_post_launch_ist THEN COALESCE(sn.fixed_cost_inr, 0) ELSE 0 END AS DECIMAL(18, 4)) AS operating_contribution_inr,
                ROUND(CAST(o.variable_contribution_inr - CASE WHEN o.day_night_label = 'Night' AND o.is_post_launch_ist THEN COALESCE(sn.fixed_cost_inr, 0) ELSE 0 END AS DOUBLE) / NULLIF(o.delivered_orders, 0), 2) AS contribution_per_order_inr,
                ROUND(100.0 * o.on_time_orders / NULLIF(o.delivered_orders, 0), 4) AS on_time_pct
            FROM o
            LEFT JOIN sn ON o.week_num = sn.week_num
            ORDER BY o.week_num, o.day_night_label
            """
        )

        con.execute(
            """
            CREATE TABLE mart_daily_trends AS
            SELECT
                ist_date,
                week_num,
                is_post_launch_ist,
                day_night_label,
                COUNT(*) AS delivered_orders,
                CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                CAST(SUM(net_gmv_inr) AS DECIMAL(18, 2)) AS net_gmv_inr,
                CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 4)) AS variable_contribution_inr,
                ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / NULLIF(COUNT(*), 0), 4) AS on_time_pct
            FROM fact_delivered_orders
            GROUP BY 1, 2, 3, 4
            ORDER BY 1, 4
            """
        )

        con.execute(
            """
            CREATE TABLE mart_store_performance AS
            SELECT
                store_id,
                city,
                COUNT(*) AS active_store_nights,
                COUNT(*) FILTER (WHERE is_zero_order_store_night) AS zero_order_nights,
                SUM(delivered_night_orders) AS night_orders,
                ROUND(AVG(delivered_night_orders), 2) AS avg_orders_per_store_night,
                CAST(SUM(gross_gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                CAST(SUM(net_gmv_inr) AS DECIMAL(18, 2)) AS net_gmv_inr,
                ROUND(CAST(SUM(gross_gmv_inr) AS DOUBLE) / NULLIF(SUM(delivered_night_orders), 0), 2) AS aov_inr,
                ROUND(CAST(SUM(variable_contribution_inr) AS DOUBLE) / NULLIF(SUM(delivered_night_orders), 0), 4) AS avg_var_contrib_per_order_inr,
                CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18, 2)) AS total_fixed_cost_inr,
                CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 2)) AS total_var_contrib_inr,
                CAST(SUM(operating_contribution_inr) AS DECIMAL(18, 2)) AS total_operating_contrib_inr,
                ROUND(CAST(SUM(operating_contribution_inr) AS DOUBLE) / NULLIF(SUM(delivered_night_orders), 0), 2) AS contrib_per_order_inr,
                COUNT(*) FILTER (WHERE operating_contribution_inr > 0) AS profitable_store_nights,
                COUNT(*) FILTER (WHERE operating_contribution_inr < 0) AS loss_making_store_nights
            FROM fact_store_night_costs
            GROUP BY 1, 2
            ORDER BY total_operating_contrib_inr ASC
            """
        )

        con.execute("CREATE VIEW mart_store_night_economics AS SELECT * FROM fact_store_night_costs")

        con.execute(
            """
            CREATE TABLE mart_promotion_performance AS
            SELECT
                day_night_label,
                promo_code,
                COUNT(*) AS delivered_orders,
                CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
                CAST(SUM(discount_inr) AS DECIMAL(18, 2)) AS total_discount_inr,
                ROUND(CAST(SUM(discount_inr) AS DOUBLE) / NULLIF(COUNT(*), 0), 2) AS avg_discount_inr,
                ROUND(100.0 * CAST(SUM(discount_inr) AS DOUBLE) / NULLIF(CAST(SUM(gmv_inr) AS DOUBLE), 0), 4) AS discount_pct_of_gmv,
                ROUND(CAST(SUM(gmv_inr) AS DOUBLE) / NULLIF(COUNT(*), 0), 2) AS aov_inr,
                CAST(SUM(delivery_fee_inr) AS DECIMAL(18, 2)) AS delivery_fee_inr,
                CAST(SUM(net_revenue_inr) AS DECIMAL(18, 2)) AS net_revenue_inr,
                CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 2)) AS variable_contribution_inr,
                ROUND(CAST(SUM(variable_contribution_inr) AS DOUBLE) / NULLIF(COUNT(*), 0), 2) AS var_contrib_per_order_inr,
                ROUND(100.0 * CAST(SUM(refund_gmv_abs_inr) AS DOUBLE) / NULLIF(CAST(SUM(gmv_inr) AS DOUBLE), 0), 4) AS refund_rate_pct,
                ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / NULLIF(COUNT(*), 0), 4) AS on_time_pct
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE
            GROUP BY 1, 2
            ORDER BY 1, delivered_orders DESC
            """
        )

        con.execute(
            """
            CREATE TABLE mart_refund_analysis AS
            SELECT
                parent_city AS city,
                CASE WHEN parent_is_night_ist THEN 'Night' ELSE 'Day' END AS parent_day_night,
                refund_type,
                COUNT(*) AS refund_events,
                CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS refund_gmv_abs_inr,
                COUNT(*) FILTER (WHERE is_trailing_after_order_window) AS trailing_events
            FROM fact_refund_events
            WHERE parent_is_post_launch_ist = TRUE
            GROUP BY 1, 2, 3
            ORDER BY 1, 2, 3
            """
        )

        con.execute(
            """
            CREATE TABLE mart_order_outcomes AS
            SELECT
                city,
                CASE WHEN is_night_ist THEN 'Night' ELSE 'Day' END AS day_night_label,
                COUNT(*) AS observed_attempts,
                COUNT(*) FILTER (WHERE is_delivered) AS delivered_orders,
                COUNT(*) FILTER (WHERE is_cancelled) AS cancelled_orders,
                ROUND(100.0 * COUNT(*) FILTER (WHERE is_cancelled) / NULLIF(COUNT(*), 0), 4) AS cancellation_rate_pct
            FROM fact_order_outcomes
            WHERE is_post_launch_ist = TRUE
            GROUP BY 1, 2
            ORDER BY 1, 2
            """
        )

        con.execute(
            """
            CREATE TABLE mart_delivery_quality AS
            SELECT
                city,
                day_night_label,
                COUNT(*) AS delivered_orders,
                COUNT(*) FILTER (WHERE is_on_time) AS on_time_orders,
                ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / NULLIF(COUNT(*), 0), 4) AS on_time_pct,
                ROUND(MEDIAN(CAST(delivered_minutes AS DOUBLE)), 2) AS median_delivered_min,
                ROUND(QUANTILE_CONT(CAST(delivered_minutes AS DOUBLE), 0.90), 2) AS p90_delivered_min,
                ROUND(AVG(CAST(lateness_minutes AS DOUBLE)), 2) AS avg_lateness_min,
                ROUND(100.0 * CAST(SUM(refund_gmv_abs_inr) AS DOUBLE) / NULLIF(CAST(SUM(gmv_inr) AS DOUBLE), 0), 4) AS refund_rate_pct
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE
            GROUP BY 1, 2
            ORDER BY 1, 2
            """
        )

        con.execute(
            """
            CREATE TABLE mart_rider_workload AS
            SELECT
                city,
                day_night_label,
                COUNT(*) AS delivered_orders,
                COUNT(DISTINCT rider_id) AS observed_distinct_rider_ids,
                ROUND(1.0 * COUNT(*) / NULLIF(COUNT(DISTINCT rider_id), 0), 2) AS orders_per_observed_rider_period,
                ROUND(AVG(CAST(delivered_minutes AS DOUBLE)), 2) AS avg_delivered_min
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE
            GROUP BY 1, 2
            ORDER BY 1, 2
            """
        )

        # Financial waterfall mart (post-launch Night vs Day)
        con.execute(
            """
            CREATE TABLE mart_financial_waterfall AS
            WITH base AS (
                SELECT
                    day_night_label,
                    CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gmv,
                    CAST(SUM(discount_inr) AS DECIMAL(18, 2)) AS discounts,
                    CAST(SUM(0.22 * (gmv_inr - discount_inr)) AS DECIMAL(18, 4)) AS goods_margin,
                    CAST(SUM(delivery_fee_inr) AS DECIMAL(18, 2)) AS delivery_fees,
                    CAST(SUM(net_revenue_inr) AS DECIMAL(18, 4)) AS net_revenue,
                    CAST(SUM(rider_cost_inr) AS DECIMAL(18, 4)) AS rider_cost,
                    CAST(SUM(packaging_cost_inr) AS DECIMAL(18, 4)) AS packaging_cost,
                    CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 4)) AS variable_contribution
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = TRUE
                GROUP BY 1
            ),
            sn AS (SELECT CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18, 4)) AS fixed_cost FROM fact_store_night_costs)
            SELECT day_night_label, 1 AS step_order, 'Gross GMV' AS line_item, CAST(gmv AS DECIMAL(18, 2)) AS amount_inr, 'absolute' AS measure FROM base
            UNION ALL SELECT day_night_label, 2, 'Less: Discounts', CAST(-discounts AS DECIMAL(18, 2)), 'relative' FROM base
            UNION ALL SELECT day_night_label, 3, 'Goods Margin (22%)', CAST(goods_margin AS DECIMAL(18, 2)), 'absolute' FROM base
            UNION ALL SELECT day_night_label, 4, 'Plus: Delivery Fees', CAST(delivery_fees AS DECIMAL(18, 2)), 'relative' FROM base
            UNION ALL SELECT day_night_label, 5, 'Official Net Revenue', CAST(net_revenue AS DECIMAL(18, 2)), 'total' FROM base
            UNION ALL SELECT day_night_label, 6, 'Less: Rider Cost', CAST(-rider_cost AS DECIMAL(18, 2)), 'relative' FROM base
            UNION ALL SELECT day_night_label, 7, 'Less: Packaging (₹7)', CAST(-packaging_cost AS DECIMAL(18, 2)), 'relative' FROM base
            UNION ALL SELECT day_night_label, 8, 'Variable Contribution', CAST(variable_contribution AS DECIMAL(18, 2)), 'total' FROM base
            UNION ALL SELECT base.day_night_label, 9, 'Less: Store-Night Fixed', CAST(CASE WHEN base.day_night_label = 'Night' THEN -sn.fixed_cost ELSE 0 END AS DECIMAL(18, 2)), 'relative' FROM base, sn
            UNION ALL SELECT base.day_night_label, 10, 'Operating Contribution', CAST(base.variable_contribution - CASE WHEN base.day_night_label = 'Night' THEN sn.fixed_cost ELSE 0 END AS DECIMAL(18, 2)), 'total' FROM base, sn
            ORDER BY 1, 2
            """
        )

        # Validation assertions inside build BEFORE atomic swap
        deliv_cnt = int(con.execute("SELECT COUNT(*) FROM fact_delivered_orders").fetchone()[0])
        out_cnt = int(con.execute("SELECT COUNT(*) FROM fact_order_outcomes").fetchone()[0])
        ref_cnt = int(con.execute("SELECT COUNT(*) FROM fact_refund_events").fetchone()[0])
        sn_cnt = int(con.execute("SELECT COUNT(*) FROM fact_store_night_costs").fetchone()[0])
        sn_fixed = con.execute("SELECT CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18,2)) FROM fact_store_night_costs").fetchone()[0]
        exp_cnt = int(con.execute("SELECT COUNT(*) FROM mart_experiment_user_activity").fetchone()[0])
        uw_cnt = int(con.execute("SELECT COUNT(*) FROM mart_experiment_user_week").fetchone()[0])
        alloc_sum = con.execute("SELECT CAST(SUM(allocated_store_night_cost_inr) AS DECIMAL(18,2)) FROM v_delivered_orders_with_alloc").fetchone()[0]

        if deliv_cnt != 316981:
            raise RuntimeError(f"Expected 316981 fact_delivered_orders, got {deliv_cnt}")
        if out_cnt != 325642:
            raise RuntimeError(f"Expected 325642 fact_order_outcomes, got {out_cnt}")
        if ref_cnt != 10005:
            raise RuntimeError(f"Expected 10005 fact_refund_events, got {ref_cnt}")
        if sn_cnt != 896:
            raise RuntimeError(f"Expected 896 fact_store_night_costs, got {sn_cnt}")
        if exp_cnt != 42000 or uw_cnt != 336000:
            raise RuntimeError(f"Experiment spine mismatch: users={exp_cnt}, user_weeks={uw_cnt}")

        peak_rss_mb = max(peak_rss_mb, proc.memory_info().rss / (1024 ** 2))
        table_counts = {
            r[0]: int(con.execute(f"SELECT COUNT(*) FROM {r[0]}").fetchone()[0])
            for r in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main' AND table_type = 'BASE TABLE' ORDER BY 1"
            ).fetchall()
        }
    finally:
        con.close()
        shutil.rmtree(spill_dir, ignore_errors=True)

    # Atomic swap into live warehouse file
    tmp_db.replace(db_path)

    elapsed = round(time.perf_counter() - t0, 2)
    vm_end = psutil.virtual_memory()
    summary = {
        "warehouse_version": WAREHOUSE_VERSION,
        "run_id": run_id,
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "warehouse_path": str(db_path.relative_to(PROJECT_ROOT)).replace("\\", "/") if PROJECT_ROOT in db_path.parents else str(db_path),
        "warehouse_size_bytes": db_path.stat().st_size,
        "runtime_seconds": elapsed,
        "peak_rss_mb": round(peak_rss_mb, 2),
        "system_ram_avail_start_gb": round(vm_start.available / 1024**3, 2),
        "system_ram_avail_end_gb": round(vm_end.available / 1024**3, 2),
        "table_row_counts": table_counts,
        "fixed_cost_ledger_inr": str(sn_fixed),
        "fixed_cost_allocated_sum_inr": str(alloc_sum),
        "fixed_cost_allocation_diff_inr": str(Decimal(str(sn_fixed)) - Decimal(str(alloc_sum))),
    }
    return summary
