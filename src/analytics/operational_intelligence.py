"""Operational intelligence: cancellations, SLA vs actual speed, rider workload & refund associations."""

from __future__ import annotations

from typing import Any

import duckdb
import pandas as pd


def run_operational_intelligence(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Build safe aggregate operational analytics without exposing individual rider/customer IDs."""
    # 1. Operational summary (city x day/night, city x hour, store, week)
    op_summary = con.execute(
        """
        WITH att AS (
            SELECT city, CASE WHEN is_night_ist THEN 'Night' ELSE 'Day' END AS day_night_label,
                   COUNT(*) AS observed_attempts, COUNT(*) FILTER (WHERE is_cancelled) AS cancelled_orders
            FROM fact_order_outcomes WHERE is_post_launch_ist = TRUE GROUP BY 1, 2
        ),
        del AS (
            SELECT city, day_night_label, COUNT(*) AS delivered_orders,
                   COUNT(*) FILTER (WHERE is_on_time) AS on_time_orders,
                   ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 4) AS on_time_pct,
                   ROUND(MEDIAN(CAST(delivered_minutes AS DOUBLE)), 2) AS median_min,
                   ROUND(QUANTILE_CONT(CAST(delivered_minutes AS DOUBLE), 0.90), 2) AS p90_min,
                   ROUND(AVG(CAST(promised_minutes AS DOUBLE)), 2) AS avg_promised_min,
                   ROUND(AVG(CAST(lateness_minutes AS DOUBLE)), 2) AS avg_lateness_min,
                   ROUND(100.0 * COUNT(*) FILTER (WHERE lateness_minutes >= 5) / COUNT(*), 4) AS pct_late_5m_plus,
                   ROUND(100.0 * CAST(SUM(refund_gmv_abs_inr) AS DOUBLE) / CAST(SUM(gmv_inr) AS DOUBLE), 4) AS refund_rate_pct
            FROM fact_delivered_orders WHERE is_post_launch_ist = TRUE GROUP BY 1, 2
        )
        SELECT 'city_day_night' AS slice_type, d.city, d.day_night_label,
               a.observed_attempts, d.delivered_orders, a.cancelled_orders,
               ROUND(100.0 * a.cancelled_orders / NULLIF(a.observed_attempts, 0), 4) AS cancellation_rate_pct,
               d.on_time_pct, d.median_min, d.p90_min, d.avg_promised_min, d.avg_lateness_min, d.pct_late_5m_plus, d.refund_rate_pct
        FROM del d INNER JOIN att a USING (city, day_night_label)
        ORDER BY d.city, d.day_night_label
        """
    ).df()

    # City x hour + store cancellation analysis
    canc_analysis = con.execute(
        """
        SELECT 'city_hour' AS slice_type, city AS dim1, CAST(ist_hour AS VARCHAR) AS dim2,
               COUNT(*) AS observed_attempts, COUNT(*) FILTER (WHERE is_delivered) AS delivered_orders,
               COUNT(*) FILTER (WHERE is_cancelled) AS cancelled_orders,
               ROUND(100.0 * COUNT(*) FILTER (WHERE is_cancelled) / NULLIF(COUNT(*), 0), 4) AS cancellation_rate_pct
        FROM fact_order_outcomes WHERE is_post_launch_ist = TRUE GROUP BY 1, 2, 3
        UNION ALL
        SELECT 'store', store_id, city,
               COUNT(*), COUNT(*) FILTER (WHERE is_delivered), COUNT(*) FILTER (WHERE is_cancelled),
               ROUND(100.0 * COUNT(*) FILTER (WHERE is_cancelled) / NULLIF(COUNT(*), 0), 4)
        FROM fact_order_outcomes WHERE is_post_launch_ist = TRUE GROUP BY 1, 2, 3
        UNION ALL
        SELECT 'experiment_group_night', experiment_group, 'Night',
               COUNT(*), COUNT(*) FILTER (WHERE is_delivered), COUNT(*) FILTER (WHERE is_cancelled),
               ROUND(100.0 * COUNT(*) FILTER (WHERE is_cancelled) / NULLIF(COUNT(*), 0), 4)
        FROM fact_order_outcomes WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE GROUP BY 1, 2, 3
        UNION ALL
        SELECT 'promo_code', promo_code, CASE WHEN is_night_ist THEN 'Night' ELSE 'Day' END,
               COUNT(*), COUNT(*) FILTER (WHERE is_delivered), COUNT(*) FILTER (WHERE is_cancelled),
               ROUND(100.0 * COUNT(*) FILTER (WHERE is_cancelled) / NULLIF(COUNT(*), 0), 4)
        FROM fact_order_outcomes WHERE is_post_launch_ist = TRUE GROUP BY 1, 2, 3
        UNION ALL
        SELECT 'week_night_day', 'W' || CAST(week_num AS VARCHAR), CASE WHEN is_night_ist THEN 'Night' ELSE 'Day' END,
               COUNT(*), COUNT(*) FILTER (WHERE is_delivered), COUNT(*) FILTER (WHERE is_cancelled),
               ROUND(100.0 * COUNT(*) FILTER (WHERE is_cancelled) / NULLIF(COUNT(*), 0), 4)
        FROM fact_order_outcomes WHERE is_post_launch_ist = TRUE GROUP BY 1, 2, 3
        ORDER BY slice_type, dim1, dim2
        """
    ).df()

    # 2. Explicit SLA vs actual speed & common absolute threshold comparison
    sla_df = con.execute(
        """
        SELECT
            city,
            day_night_label,
            COUNT(*) AS delivered_orders,
            ROUND(AVG(CAST(promised_minutes AS DOUBLE)), 2) AS avg_promised_min,
            ROUND(MIN(CAST(promised_minutes AS DOUBLE)), 2) AS min_promised_min,
            ROUND(MAX(CAST(promised_minutes AS DOUBLE)), 2) AS max_promised_min,
            ROUND(MEDIAN(CAST(delivered_minutes AS DOUBLE)), 2) AS median_actual_min,
            ROUND(QUANTILE_CONT(CAST(delivered_minutes AS DOUBLE), 0.90), 2) AS p90_actual_min,
            ROUND(AVG(CAST(lateness_minutes AS DOUBLE)), 2) AS avg_lateness_min,
            ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 4) AS on_time_vs_promised_pct,
            ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= 10) / COUNT(*), 4) AS within_10m_pct,
            ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= 15) / COUNT(*), 4) AS within_15m_pct,
            ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= 20) / COUNT(*), 4) AS within_20m_pct
        FROM fact_delivered_orders
        WHERE is_post_launch_ist = TRUE
        GROUP BY 1, 2
        UNION ALL
        SELECT
            'ALL_CITIES',
            day_night_label,
            COUNT(*),
            ROUND(AVG(CAST(promised_minutes AS DOUBLE)), 2),
            ROUND(MIN(CAST(promised_minutes AS DOUBLE)), 2),
            ROUND(MAX(CAST(promised_minutes AS DOUBLE)), 2),
            ROUND(MEDIAN(CAST(delivered_minutes AS DOUBLE)), 2),
            ROUND(QUANTILE_CONT(CAST(delivered_minutes AS DOUBLE), 0.90), 2),
            ROUND(AVG(CAST(lateness_minutes AS DOUBLE)), 2),
            ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 4),
            ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= 10) / COUNT(*), 4),
            ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= 15) / COUNT(*), 4),
            ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= 20) / COUNT(*), 4)
        FROM fact_delivered_orders
        WHERE is_post_launch_ist = TRUE
        GROUP BY 1, 2
        ORDER BY city, day_night_label
        """
    ).df()

    # 3. Observed rider workload at consistent rider-date-hour grain (NO rider_ids exposed!)
    rider_wl = con.execute(
        """
        WITH rdh AS (
            SELECT
                city,
                day_night_label,
                ist_date,
                ist_hour,
                rider_id,
                COUNT(*) AS orders_in_rdh,
                AVG(CAST(delivered_minutes AS DOUBLE)) AS avg_deliv_min,
                AVG(CAST(lateness_minutes AS DOUBLE)) AS avg_lateness_min,
                100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*) AS on_time_pct
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE
            GROUP BY 1, 2, 3, 4, 5
        )
        SELECT
            city,
            day_night_label,
            CASE
                WHEN orders_in_rdh = 1 THEN '1 order/hr'
                WHEN orders_in_rdh = 2 THEN '2 orders/hr'
                ELSE '3+ orders/hr'
            END AS workload_bucket,
            COUNT(*) AS rider_date_hours,
            SUM(orders_in_rdh) AS delivered_orders,
            ROUND(AVG(avg_deliv_min), 2) AS avg_delivered_min,
            ROUND(AVG(avg_lateness_min), 2) AS avg_lateness_min,
            ROUND(AVG(on_time_pct), 2) AS avg_on_time_pct
        FROM rdh
        GROUP BY 1, 2, 3
        ORDER BY city, day_night_label, MIN(orders_in_rdh)
        """
    ).df()

    # 4. Refund rate by delay band & time-ordered post-event repeat (14-day follow-up eligibility!)
    refund_delay = con.execute(
        """
        SELECT
            day_night_label,
            CASE
                WHEN lateness_minutes = 0 THEN '0m (On Time)'
                WHEN lateness_minutes BETWEEN 0.01 AND 2 THEN '1-2m Late'
                WHEN lateness_minutes BETWEEN 2.01 AND 5 THEN '3-5m Late'
                ELSE '6+m Late'
            END AS delay_band,
            COUNT(*) AS delivered_orders,
            COUNT(*) FILTER (WHERE has_refund) AS orders_with_refund,
            ROUND(100.0 * COUNT(*) FILTER (WHERE has_refund) / COUNT(*), 4) AS order_refund_incidence_pct,
            ROUND(100.0 * CAST(SUM(refund_gmv_abs_inr) AS DOUBLE) / NULLIF(CAST(SUM(gmv_inr) AS DOUBLE), 0), 4) AS gmv_refund_rate_pct,
            CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS refunded_gmv_inr
        FROM fact_delivered_orders
        WHERE is_post_launch_ist = TRUE
        GROUP BY 1, 2
        ORDER BY 1, MIN(lateness_minutes)
        """
    ).df()

    # Time-ordered 14-day subsequent order rate after cancellation / refund event
    post_event_rep = con.execute(
        """
        WITH max_dt AS (SELECT MAX(ist_date) AS cutoff FROM fact_delivered_orders),
        canc_ev AS (
            SELECT c.customer_id, c.ist_ts AS ev_ts, c.ist_date AS ev_date,
                   EXISTS (
                       SELECT 1 FROM fact_delivered_orders d
                       WHERE d.customer_id = c.customer_id
                         AND d.ist_ts > c.ist_ts
                         AND d.ist_ts <= c.ist_ts + INTERVAL 14 DAY
                   ) AS ordered_within_14d
            FROM fact_order_outcomes c, max_dt m
            WHERE c.is_cancelled = TRUE AND c.is_post_launch_ist = TRUE
              AND DATE_DIFF('day', c.ist_date, m.cutoff) >= 14
        ),
        ref_ev AS (
            SELECT r.customer_id, r.refund_ist_ts AS ev_ts, r.refund_ist_date AS ev_date,
                   EXISTS (
                       SELECT 1 FROM fact_delivered_orders d
                       WHERE d.customer_id = r.customer_id
                         AND d.ist_ts > r.refund_ist_ts
                         AND d.ist_ts <= r.refund_ist_ts + INTERVAL 14 DAY
                   ) AS ordered_within_14d
            FROM fact_refund_events r, max_dt m
            WHERE r.parent_is_post_launch_ist = TRUE
              AND DATE_DIFF('day', r.refund_ist_date, m.cutoff) >= 14
        )
        SELECT 'POST_CANCELLATION_14D' AS event_type, COUNT(*) AS eligible_events,
               COUNT(*) FILTER (WHERE ordered_within_14d) AS reordered_14d,
               ROUND(100.0 * COUNT(*) FILTER (WHERE ordered_within_14d) / COUNT(*), 2) AS reorder_14d_pct
        FROM canc_ev
        UNION ALL
        SELECT 'POST_REFUND_14D', COUNT(*),
               COUNT(*) FILTER (WHERE ordered_within_14d),
               ROUND(100.0 * COUNT(*) FILTER (WHERE ordered_within_14d) / COUNT(*), 2)
        FROM ref_ev
        """
    ).df()
    refund_delay_out = pd.concat(
        [
            refund_delay.assign(section="refund_by_delay_band", event_type=pd.NA, eligible_events=pd.NA, reordered_14d=pd.NA, reorder_14d_pct=pd.NA),
            post_event_rep.assign(section="post_event_14d_reorder", day_night_label=pd.NA, delay_band=pd.NA, delivered_orders=pd.NA, orders_with_refund=pd.NA, order_refund_incidence_pct=pd.NA, gmv_refund_rate_pct=pd.NA, refunded_gmv_inr=pd.NA),
        ],
        ignore_index=True,
    )

    # Also build city x hour on-time / speed matrix for Operational Intelligence heatmaps
    ch_ops = con.execute(
        """
        WITH att AS (
            SELECT city, ist_hour, COUNT(*) AS attempts, COUNT(*) FILTER (WHERE is_cancelled) AS cancelled
            FROM fact_order_outcomes WHERE is_post_launch_ist = TRUE GROUP BY 1, 2
        ),
        del AS (
            SELECT city, ist_hour, COUNT(*) AS delivered,
                   ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 2) AS on_time_pct,
                   ROUND(MEDIAN(CAST(delivered_minutes AS DOUBLE)), 2) AS median_min
            FROM fact_delivered_orders WHERE is_post_launch_ist = TRUE GROUP BY 1, 2
        )
        SELECT d.city, d.ist_hour, a.attempts, d.delivered, a.cancelled,
               ROUND(100.0 * a.cancelled / NULLIF(a.attempts, 0), 2) AS cancellation_rate_pct,
               d.on_time_pct, d.median_min
        FROM del d INNER JOIN att a USING (city, ist_hour)
        ORDER BY 1, 2
        """
    ).df()

    return {
        "op_summary_df": op_summary,
        "canc_analysis_df": canc_analysis,
        "sla_df": sla_df,
        "rider_wl_df": rider_wl,
        "refund_delay_df": refund_delay_out,
        "ch_ops_df": ch_ops,
    }
