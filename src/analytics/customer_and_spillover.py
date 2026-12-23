"""Customer retention, cohorts, segmentation, daytime spillover (Bonus 1) & promo-retention analytics."""

from __future__ import annotations

from typing import Any

import duckdb
import pandas as pd


def run_customer_and_spillover_analysis(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Generate safe aggregate customer, cohort, segment, spillover & promo-retention tables."""
    # 1. Daytime spillover Approach B (Observational: night adopters vs non-adopters, pre vs post 56-day windows)
    obs_spillover = con.execute(
        """
        WITH user_win AS (
            SELECT
                a.customer_id,
                (a.post_night_orders >= 1) AS is_night_adopter,
                a.pre_launch_orders AS pre_day_orders,
                CAST(a.pre_launch_gmv_inr AS DOUBLE) AS pre_day_gmv,
                COALESCE(pre_vc.pre_day_vc, 0.0) AS pre_day_vc,
                a.post_day_orders,
                COALESCE(pd.post_day_gmv, 0.0) AS post_day_gmv,
                COALESCE(pd.post_day_vc, 0.0) AS post_day_vc,
                a.post_night_orders,
                CAST(a.post_night_gmv_inr AS DOUBLE) AS post_night_gmv,
                CAST(a.post_total_var_contrib_inr AS DOUBLE) AS post_total_vc
            FROM mart_experiment_user_activity a
            LEFT JOIN (
                SELECT customer_id, CAST(SUM(variable_contribution_inr) AS DOUBLE) AS pre_day_vc
                FROM fact_delivered_orders WHERE is_post_launch_ist = FALSE GROUP BY 1
            ) pre_vc USING (customer_id)
            LEFT JOIN (
                SELECT customer_id, CAST(SUM(gmv_inr) AS DOUBLE) AS post_day_gmv, CAST(SUM(variable_contribution_inr) AS DOUBLE) AS post_day_vc
                FROM fact_delivered_orders WHERE is_post_launch_ist = TRUE AND is_night_ist = FALSE GROUP BY 1
            ) pd USING (customer_id)
        )
        SELECT
            CASE WHEN is_night_adopter THEN 'Night Adopter (>=1 night order)' ELSE 'Non-Adopter (0 night orders)' END AS cohort_group,
            COUNT(*) AS users,
            ROUND(AVG(pre_day_orders), 4) AS pre_day_orders_per_user,
            ROUND(AVG(post_day_orders), 4) AS post_day_orders_per_user,
            ROUND(AVG(post_day_orders) - AVG(pre_day_orders), 4) AS day_orders_delta_post_minus_pre,
            ROUND(AVG(pre_day_gmv), 2) AS pre_day_gmv_per_user,
            ROUND(AVG(post_day_gmv), 2) AS post_day_gmv_per_user,
            ROUND(AVG(post_day_gmv) - AVG(pre_day_gmv), 2) AS day_gmv_delta_post_minus_pre,
            ROUND(AVG(pre_day_vc), 2) AS pre_day_vc_per_user,
            ROUND(AVG(post_day_vc), 2) AS post_day_vc_per_user,
            ROUND(AVG(post_night_orders), 4) AS post_night_orders_per_user,
            ROUND(AVG(post_total_vc), 2) AS post_total_vc_per_user
        FROM user_win
        GROUP BY 1
        ORDER BY 1
        """
    ).df()
    obs_spillover["approach"] = "observational_non_causal"

    # 2. Retention summary with STRICT complete follow-up eligibility for 7/14/28-day windows
    retention_df = con.execute(
        """
        WITH max_dt AS (SELECT MAX(ist_date) AS cutoff FROM fact_delivered_orders),
        night_seq AS (
            SELECT
                customer_id,
                city,
                experiment_group,
                ist_date,
                ist_ts,
                ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY ist_ts, order_id) AS rn,
                LAG(ist_ts) OVER (PARTITION BY customer_id ORDER BY ist_ts, order_id) AS prev_ts
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
        ),
        cust_ret AS (
            SELECT
                n1.customer_id,
                n1.city,
                n1.experiment_group,
                n1.ist_date AS first_night_date,
                n2.ist_ts AS second_night_ts,
                DATE_DIFF('day', n1.ist_date, n2.ist_date) AS days_to_second,
                (m.cutoff - n1.ist_date) AS followup_days
            FROM night_seq n1
            CROSS JOIN max_dt m
            LEFT JOIN night_seq n2 ON n1.customer_id = n2.customer_id AND n2.rn = 2
            WHERE n1.rn = 1
        )
        SELECT 'ALL' AS slice_type, 'ALL' AS slice_value,
            COUNT(*) AS unique_night_customers,
            COUNT(*) FILTER (WHERE second_night_ts IS NOT NULL) AS repeat_night_customers,
            ROUND(100.0 * COUNT(*) FILTER (WHERE second_night_ts IS NOT NULL) / COUNT(*), 4) AS official_repeat_rate_pct,
            ROUND(MEDIAN(days_to_second), 1) AS median_days_to_second,
            COUNT(*) FILTER (WHERE followup_days >= 7) AS eligible_7d,
            ROUND(100.0 * COUNT(*) FILTER (WHERE followup_days >= 7 AND days_to_second IS NOT NULL AND days_to_second <= 7) / NULLIF(COUNT(*) FILTER (WHERE followup_days >= 7), 0), 4) AS retention_7d_pct,
            COUNT(*) FILTER (WHERE followup_days >= 14) AS eligible_14d,
            ROUND(100.0 * COUNT(*) FILTER (WHERE followup_days >= 14 AND days_to_second IS NOT NULL AND days_to_second <= 14) / NULLIF(COUNT(*) FILTER (WHERE followup_days >= 14), 0), 4) AS retention_14d_pct,
            COUNT(*) FILTER (WHERE followup_days >= 28) AS eligible_28d,
            ROUND(100.0 * COUNT(*) FILTER (WHERE followup_days >= 28 AND days_to_second IS NOT NULL AND days_to_second <= 28) / NULLIF(COUNT(*) FILTER (WHERE followup_days >= 28), 0), 4) AS retention_28d_pct
        FROM cust_ret
        UNION ALL
        SELECT 'city', city,
            COUNT(*), COUNT(*) FILTER (WHERE second_night_ts IS NOT NULL),
            ROUND(100.0 * COUNT(*) FILTER (WHERE second_night_ts IS NOT NULL) / COUNT(*), 4),
            ROUND(MEDIAN(days_to_second), 1),
            COUNT(*) FILTER (WHERE followup_days >= 7),
            ROUND(100.0 * COUNT(*) FILTER (WHERE followup_days >= 7 AND days_to_second IS NOT NULL AND days_to_second <= 7) / NULLIF(COUNT(*) FILTER (WHERE followup_days >= 7), 0), 4),
            COUNT(*) FILTER (WHERE followup_days >= 14),
            ROUND(100.0 * COUNT(*) FILTER (WHERE followup_days >= 14 AND days_to_second IS NOT NULL AND days_to_second <= 14) / NULLIF(COUNT(*) FILTER (WHERE followup_days >= 14), 0), 4),
            COUNT(*) FILTER (WHERE followup_days >= 28),
            ROUND(100.0 * COUNT(*) FILTER (WHERE followup_days >= 28 AND days_to_second IS NOT NULL AND days_to_second <= 28) / NULLIF(COUNT(*) FILTER (WHERE followup_days >= 28), 0), 4)
        FROM cust_ret GROUP BY city
        UNION ALL
        SELECT 'experiment_group', experiment_group,
            COUNT(*), COUNT(*) FILTER (WHERE second_night_ts IS NOT NULL),
            ROUND(100.0 * COUNT(*) FILTER (WHERE second_night_ts IS NOT NULL) / COUNT(*), 4),
            ROUND(MEDIAN(days_to_second), 1),
            COUNT(*) FILTER (WHERE followup_days >= 7),
            ROUND(100.0 * COUNT(*) FILTER (WHERE followup_days >= 7 AND days_to_second IS NOT NULL AND days_to_second <= 7) / NULLIF(COUNT(*) FILTER (WHERE followup_days >= 7), 0), 4),
            COUNT(*) FILTER (WHERE followup_days >= 14),
            ROUND(100.0 * COUNT(*) FILTER (WHERE followup_days >= 14 AND days_to_second IS NOT NULL AND days_to_second <= 14) / NULLIF(COUNT(*) FILTER (WHERE followup_days >= 14), 0), 4),
            COUNT(*) FILTER (WHERE followup_days >= 28),
            ROUND(100.0 * COUNT(*) FILTER (WHERE followup_days >= 28 AND days_to_second IS NOT NULL AND days_to_second <= 28) / NULLIF(COUNT(*) FILTER (WHERE followup_days >= 28), 0), 4)
        FROM cust_ret GROUP BY experiment_group
        ORDER BY slice_type, slice_value
        """
    ).df()

    # 3. Night frequency distribution & weekly active/returning customers
    freq_df = con.execute(
        """
        SELECT
            CASE
                WHEN post_night_orders = 1 THEN '1 order'
                WHEN post_night_orders = 2 THEN '2 orders'
                WHEN post_night_orders BETWEEN 3 AND 4 THEN '3-4 orders'
                WHEN post_night_orders BETWEEN 5 AND 9 THEN '5-9 orders'
                ELSE '10+ orders'
            END AS frequency_bucket,
            COUNT(*) AS customers,
            SUM(post_night_orders) AS total_night_orders
        FROM mart_experiment_user_activity
        WHERE post_night_orders >= 1
        GROUP BY 1
        ORDER BY MIN(post_night_orders)
        """
    ).df()
    weekly_act = con.execute(
        """
        WITH first_wk AS (
            SELECT customer_id, MIN(week_num) AS cohort_week
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
            GROUP BY 1
        ),
        wk_cust AS (
            SELECT DISTINCT o.week_num, o.customer_id, f.cohort_week
            FROM fact_delivered_orders o
            INNER JOIN first_wk f USING (customer_id)
            WHERE o.is_post_launch_ist = TRUE AND o.is_night_ist = TRUE
        )
        SELECT
            week_num,
            COUNT(*) AS active_night_customers,
            COUNT(*) FILTER (WHERE week_num = cohort_week) AS new_night_customers,
            COUNT(*) FILTER (WHERE week_num > cohort_week) AS returning_night_customers
        FROM wk_cust
        GROUP BY 1
        ORDER BY 1
        """
    ).df()
    repeat_summary_df = pd.concat(
        [
            freq_df.assign(section="frequency_distribution", week_num=pd.NA, active_night_customers=pd.NA, new_night_customers=pd.NA, returning_night_customers=pd.NA),
            weekly_act.assign(section="weekly_active_vs_returning", frequency_bucket=pd.NA, customers=pd.NA, total_night_orders=pd.NA),
        ],
        ignore_index=True,
    )

    # 4. Weekly first-night-order cohort retention matrix (NULL for incomplete follow-up weeks!)
    cohorts_df = con.execute(
        """
        WITH first_wk AS (
            SELECT customer_id, MIN(week_num) AS cohort_week
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
            GROUP BY 1
        ),
        cohort_size AS (
            SELECT cohort_week, COUNT(*) AS cohort_users FROM first_wk GROUP BY 1
        ),
        act AS (
            SELECT DISTINCT f.cohort_week, o.week_num - f.cohort_week AS week_offset, o.customer_id
            FROM fact_delivered_orders o
            INNER JOIN first_wk f USING (customer_id)
            WHERE o.is_post_launch_ist = TRUE AND o.is_night_ist = TRUE
        ),
        grid AS (
            SELECT cs.cohort_week, cs.cohort_users, off.week_offset
            FROM cohort_size cs
            CROSS JOIN generate_series(0, 7) AS t(week_offset)
            CROSS JOIN LATERAL (SELECT CAST(t.week_offset AS INTEGER) AS week_offset) off
        )
        SELECT
            g.cohort_week,
            g.cohort_users,
            g.week_offset,
            CASE WHEN g.cohort_week + g.week_offset <= 16 THEN COUNT(a.customer_id) ELSE NULL END AS retained_users,
            CASE WHEN g.cohort_week + g.week_offset <= 16 THEN ROUND(100.0 * COUNT(a.customer_id) / g.cohort_users, 2) ELSE NULL END AS retention_pct
        FROM grid g
        LEFT JOIN act a ON g.cohort_week = a.cohort_week AND g.week_offset = a.week_offset
        GROUP BY g.cohort_week, g.cohort_users, g.week_offset
        ORDER BY g.cohort_week, g.week_offset
        """
    ).df()

    # 5. Customer segmentation (mutually exclusive lifecycle + separate overlapping flags!)
    seg_lifecycle = con.execute(
        """
        WITH base AS (
            SELECT
                a.customer_id,
                a.post_night_orders,
                a.post_day_orders,
                a.post_total_orders,
                CAST(a.post_night_gmv_inr AS DOUBLE) + COALESCE(pd.day_gmv, 0.0) AS total_gmv,
                CAST(a.post_total_var_contrib_inr AS DOUBLE) AS total_vc,
                CAST(a.post_night_discount_inr AS DOUBLE) + COALESCE(pd.day_disc, 0.0) AS total_disc,
                CAST(a.post_night_refund_inr AS DOUBLE) + COALESCE(pd.day_ref, 0.0) AS total_ref,
                CASE
                    WHEN a.post_night_orders > 0 AND a.post_day_orders = 0 THEN 'Night-Only'
                    WHEN a.post_night_orders = 0 AND a.post_day_orders > 0 THEN 'Day-Only'
                    WHEN a.post_night_orders > 0 AND a.post_day_orders > 0 THEN 'Mixed Day & Night'
                    ELSE 'Inactive Post-Launch'
                END AS segment
            FROM mart_experiment_user_activity a
            LEFT JOIN (
                SELECT customer_id,
                    CAST(SUM(gmv_inr) AS DOUBLE) AS day_gmv,
                    CAST(SUM(discount_inr) AS DOUBLE) AS day_disc,
                    CAST(SUM(refund_gmv_abs_inr) AS DOUBLE) AS day_ref
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = TRUE AND is_night_ist = FALSE
                GROUP BY 1
            ) pd USING (customer_id)
        )
        SELECT
            'mutually_exclusive_lifecycle' AS segment_type,
            segment,
            COUNT(*) AS customers,
            ROUND(AVG(post_total_orders), 3) AS orders_per_customer,
            ROUND(AVG(total_gmv), 2) AS gmv_per_customer,
            ROUND(SUM(total_gmv) / NULLIF(SUM(post_total_orders), 0), 2) AS aov_inr,
            ROUND(SUM(total_disc) / NULLIF(SUM(total_gmv), 0) * 100.0, 2) AS discount_pct_gmv,
            ROUND(AVG(total_vc), 2) AS var_contrib_per_customer,
            ROUND(SUM(total_ref) / NULLIF(SUM(total_gmv), 0) * 100.0, 2) AS refund_rate_pct
        FROM base
        GROUP BY 1, 2
        ORDER BY customers DESC
        """
    ).df()

    seg_flags = con.execute(
        """
        WITH max_dt AS (SELECT MAX(ist_date) AS cutoff FROM fact_delivered_orders),
        u AS (
            SELECT
                a.customer_id,
                a.post_night_orders,
                a.post_total_orders,
                CAST(a.post_night_gmv_inr AS DOUBLE) AS night_gmv,
                CAST(a.post_night_var_contrib_inr AS DOUBLE) AS night_vc,
                COALESCE(p.promo_night_orders, 0) AS promo_night_orders,
                COALESCE(p.nonpromo_night_orders, 0) AS nonpromo_night_orders,
                p.last_night_date,
                m.cutoff
            FROM mart_experiment_user_activity a
            CROSS JOIN max_dt m
            LEFT JOIN (
                SELECT customer_id,
                    COUNT(*) FILTER (WHERE promo_code <> 'NO_PROMO') AS promo_night_orders,
                    COUNT(*) FILTER (WHERE promo_code = 'NO_PROMO') AS nonpromo_night_orders,
                    MAX(ist_date) AS last_night_date
                FROM fact_delivered_orders
                WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
                GROUP BY 1
            ) p USING (customer_id)
        )
        SELECT 'overlapping_behavioral_flag' AS segment_type, 'Repeat Night (>=2 orders)' AS segment,
            COUNT(*) FILTER (WHERE post_night_orders >= 2) AS customers,
            ROUND(AVG(post_night_orders) FILTER (WHERE post_night_orders >= 2), 3) AS orders_per_customer,
            ROUND(AVG(night_gmv) FILTER (WHERE post_night_orders >= 2), 2) AS gmv_per_customer,
            NULL AS aov_inr, NULL AS discount_pct_gmv,
            ROUND(AVG(night_vc) FILTER (WHERE post_night_orders >= 2), 2) AS var_contrib_per_customer, NULL AS refund_rate_pct
        FROM u
        UNION ALL
        SELECT 'overlapping_behavioral_flag', 'High-Freq Night (>=5 orders)',
            COUNT(*) FILTER (WHERE post_night_orders >= 5),
            ROUND(AVG(post_night_orders) FILTER (WHERE post_night_orders >= 5), 3),
            ROUND(AVG(night_gmv) FILTER (WHERE post_night_orders >= 5), 2), NULL, NULL,
            ROUND(AVG(night_vc) FILTER (WHERE post_night_orders >= 5), 2), NULL
        FROM u
        UNION ALL
        SELECT 'overlapping_behavioral_flag', 'Promo-Heavy Night (>=50% promo)',
            COUNT(*) FILTER (WHERE post_night_orders >= 1 AND 1.0 * promo_night_orders / post_night_orders >= 0.5),
            ROUND(AVG(post_night_orders) FILTER (WHERE post_night_orders >= 1 AND 1.0 * promo_night_orders / post_night_orders >= 0.5), 3),
            ROUND(AVG(night_gmv) FILTER (WHERE post_night_orders >= 1 AND 1.0 * promo_night_orders / post_night_orders >= 0.5), 2), NULL, NULL,
            ROUND(AVG(night_vc) FILTER (WHERE post_night_orders >= 1 AND 1.0 * promo_night_orders / post_night_orders >= 0.5), 2), NULL
        FROM u
        UNION ALL
        SELECT 'overlapping_behavioral_flag', 'Non-Promo Night Only',
            COUNT(*) FILTER (WHERE post_night_orders >= 1 AND promo_night_orders = 0),
            ROUND(AVG(post_night_orders) FILTER (WHERE post_night_orders >= 1 AND promo_night_orders = 0), 3),
            ROUND(AVG(night_gmv) FILTER (WHERE post_night_orders >= 1 AND promo_night_orders = 0), 2), NULL, NULL,
            ROUND(AVG(night_vc) FILTER (WHERE post_night_orders >= 1 AND promo_night_orders = 0), 2), NULL
        FROM u
        UNION ALL
        SELECT 'overlapping_behavioral_flag', 'Recently Inactive Night (>=14d)',
            COUNT(*) FILTER (WHERE post_night_orders >= 1 AND DATE_DIFF('day', last_night_date, cutoff) >= 14),
            ROUND(AVG(post_night_orders) FILTER (WHERE post_night_orders >= 1 AND DATE_DIFF('day', last_night_date, cutoff) >= 14), 3),
            ROUND(AVG(night_gmv) FILTER (WHERE post_night_orders >= 1 AND DATE_DIFF('day', last_night_date, cutoff) >= 14), 2), NULL, NULL,
            ROUND(AVG(night_vc) FILTER (WHERE post_night_orders >= 1 AND DATE_DIFF('day', last_night_date, cutoff) >= 14), 2), NULL
        FROM u
        """
    ).df()
    segments_df = pd.concat([seg_lifecycle, seg_flags], ignore_index=True)

    # 6. Promotion & retention intelligence (do repeat night users also place non-promo orders?)
    promo_ret_df = con.execute(
        """
        WITH cust_p AS (
            SELECT
                customer_id,
                COUNT(*) AS night_orders,
                COUNT(*) FILTER (WHERE promo_code = 'NIGHT15') AS night15_orders,
                COUNT(*) FILTER (WHERE promo_code = 'NO_PROMO') AS nopromo_orders,
                CAST(SUM(variable_contribution_inr) AS DOUBLE) AS night_vc
            FROM fact_delivered_orders
            WHERE is_post_launch_ist = TRUE AND is_night_ist = TRUE
            GROUP BY 1
        )
        SELECT
            CASE
                WHEN night15_orders = 0 THEN 'Never Used NIGHT15'
                WHEN nopromo_orders > 0 THEN 'Mixed (NIGHT15 + Non-Promo)'
                ELSE 'NIGHT15 Only'
            END AS promo_usage_group,
            COUNT(*) AS night_customers,
            COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
            ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*), 2) AS repeat_rate_pct,
            ROUND(AVG(night_orders), 3) AS avg_night_orders,
            ROUND(AVG(night_vc), 2) AS avg_night_var_contrib_inr
        FROM cust_p
        GROUP BY 1
        ORDER BY night_customers DESC
        """
    ).df()

    return {
        "obs_spillover_df": obs_spillover,
        "retention_df": retention_df,
        "repeat_summary_df": repeat_summary_df,
        "cohorts_df": cohorts_df,
        "segments_df": segments_df,
        "promo_ret_df": promo_ret_df,
    }
