-- Q07: Which city has the most negative official contribution margin per night order?
SELECT
    city,
    delivered_orders AS night_orders,
    CAST(variable_contribution_inr AS DECIMAL(18, 2)) AS variable_contribution_inr,
    CAST(fixed_store_night_cost_inr AS DECIMAL(18, 2)) AS fixed_store_night_cost_inr,
    CAST(operating_contribution_inr AS DECIMAL(18, 2)) AS operating_contribution_inr,
    contribution_per_order_inr
FROM mart_city_profitability
WHERE day_night_label = 'Night'
ORDER BY contribution_per_order_inr ASC;
