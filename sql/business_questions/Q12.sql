-- Q12: Experiment — night orders per assigned user (free_delivery vs control) since launch, and % lift.
-- Denominator MUST include assigned users with zero orders (ITT population = 42,000).
WITH grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(post_night_orders) AS night_orders,
        CAST(SUM(post_night_orders) AS DOUBLE) / NULLIF(COUNT(*), 0) AS orders_per_assigned_user
    FROM mart_experiment_user_activity
    GROUP BY experiment_group
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.night_orders,
    ROUND(g.orders_per_assigned_user, 6) AS orders_per_assigned_user,
    CASE
        WHEN c.orders_per_assigned_user > 0
            THEN ROUND(100.0 * (g.orders_per_assigned_user - c.orders_per_assigned_user) / c.orders_per_assigned_user, 4)
        ELSE NULL
    END AS lift_vs_control_pct
FROM grp g
CROSS JOIN (SELECT orders_per_assigned_user FROM grp WHERE experiment_group = 'control') c
ORDER BY g.experiment_group DESC;
