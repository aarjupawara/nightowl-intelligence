-- Q09: Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
-- Official scope: Parent DELIVERED order cohort attribution (prevents daytime refunds shifting to night).
SELECT
    day_night_label,
    CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
    CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS refunded_gmv_inr,
    ROUND(100.0 * CAST(SUM(refund_gmv_abs_inr) AS DOUBLE) / NULLIF(CAST(SUM(gmv_inr) AS DOUBLE), 0), 4) AS refund_rate_pct
FROM fact_delivered_orders
WHERE is_post_launch_ist = TRUE
GROUP BY day_night_label
ORDER BY day_night_label DESC;
