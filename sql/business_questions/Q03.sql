-- Q03: What share of orders since launch are night orders (%)?
-- Official scope: Night = 00:00 inclusive to 04:00 exclusive IST; post-launch cleaned DELIVERED orders.
SELECT
    COUNT(*) FILTER (WHERE is_night_ist) AS night_orders,
    COUNT(*) AS total_post_launch_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_night_ist) / NULLIF(COUNT(*), 0), 4) AS night_order_share_pct
FROM fact_delivered_orders
WHERE is_post_launch_ist = TRUE;
