-- Q08: Night repeat rate — of customers with >=1 night order since launch, what % placed 2 or more?
SELECT
    COUNT(*) FILTER (WHERE post_night_orders >= 1) AS night_customers,
    COUNT(*) FILTER (WHERE post_night_orders >= 2) AS repeat_night_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE post_night_orders >= 2)
        / NULLIF(COUNT(*) FILTER (WHERE post_night_orders >= 1), 0), 4) AS night_repeat_rate_pct
FROM mart_experiment_user_activity;
