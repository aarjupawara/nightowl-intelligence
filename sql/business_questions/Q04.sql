-- Q04: What is the average order value (GMV) of night orders and of day orders since launch?
-- Official scope: Gross GMV AOV for cleaned DELIVERED orders since 2026-09-28 00:00 IST.
SELECT
    day_night_label,
    COUNT(*) AS delivered_orders,
    CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
    ROUND(CAST(SUM(gmv_inr) AS DOUBLE) / NULLIF(COUNT(*), 0), 2) AS aov_inr
FROM fact_delivered_orders
WHERE is_post_launch_ist = TRUE
GROUP BY day_night_label
ORDER BY day_night_label DESC;
