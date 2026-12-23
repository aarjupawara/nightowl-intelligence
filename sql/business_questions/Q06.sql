-- Q06: Official contribution margin per order for night and day orders since launch,
-- including eligible night-store fixed costs (even store-nights with zero orders).
WITH orders_agg AS (
    SELECT
        day_night_label,
        COUNT(*) AS delivered_orders,
        CAST(SUM(net_revenue_inr) AS DECIMAL(18, 4)) AS net_revenue_inr,
        CAST(SUM(rider_cost_inr) AS DECIMAL(18, 4)) AS rider_cost_inr,
        CAST(SUM(packaging_cost_inr) AS DECIMAL(18, 4)) AS packaging_cost_inr,
        CAST(SUM(variable_contribution_inr) AS DECIMAL(18, 4)) AS variable_contribution_inr
    FROM fact_delivered_orders
    WHERE is_post_launch_ist = TRUE
    GROUP BY day_night_label
),
fixed_sn AS (
    SELECT CAST(SUM(fixed_store_night_cost_inr) AS DECIMAL(18, 4)) AS total_fixed_cost_inr
    FROM fact_store_night_costs
)
SELECT
    o.day_night_label,
    o.delivered_orders,
    CAST(o.variable_contribution_inr AS DECIMAL(18, 2)) AS variable_contribution_inr,
    CAST(CASE WHEN o.day_night_label = 'Night' THEN f.total_fixed_cost_inr ELSE 0 END AS DECIMAL(18, 2)) AS store_night_fixed_cost_inr,
    CAST(o.variable_contribution_inr - CASE WHEN o.day_night_label = 'Night' THEN f.total_fixed_cost_inr ELSE 0 END AS DECIMAL(18, 2)) AS operating_contribution_inr,
    ROUND(CAST(o.variable_contribution_inr - CASE WHEN o.day_night_label = 'Night' THEN f.total_fixed_cost_inr ELSE 0 END AS DOUBLE) / NULLIF(o.delivered_orders, 0), 2) AS contribution_per_order_inr
FROM orders_agg o, fixed_sn f
ORDER BY o.day_night_label DESC;
