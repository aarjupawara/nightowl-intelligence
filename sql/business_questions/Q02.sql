-- Q02: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
-- Official scope: Post-launch cleaned DELIVERED orders with parent-cohort refund attribution.
SELECT
    city,
    CAST(SUM(gmv_inr) AS DECIMAL(18, 2)) AS gross_gmv_inr,
    CAST(SUM(refund_gmv_abs_inr) AS DECIMAL(18, 2)) AS refunded_gmv_inr,
    CAST(SUM(net_gmv_inr) AS DECIMAL(18, 2)) AS net_gmv_inr,
    ROW_NUMBER() OVER (ORDER BY SUM(net_gmv_inr) DESC) AS city_rank
FROM fact_delivered_orders
WHERE is_post_launch_ist = TRUE
GROUP BY city
ORDER BY net_gmv_inr DESC;
