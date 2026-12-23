-- Q05: What is the on-time % (delivered within promised minutes) for night and day orders since launch?
-- Official scope: delivered_minutes <= promised_minutes on valid durations (0 nulls verified on DELIVERED).
SELECT
    day_night_label,
    COUNT(*) FILTER (WHERE delivered_minutes IS NOT NULL AND promised_minutes IS NOT NULL) AS valid_duration_orders,
    COUNT(*) FILTER (WHERE delivered_minutes IS NOT NULL AND promised_minutes IS NOT NULL AND delivered_minutes <= promised_minutes) AS on_time_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes IS NOT NULL AND promised_minutes IS NOT NULL AND delivered_minutes <= promised_minutes)
        / NULLIF(COUNT(*) FILTER (WHERE delivered_minutes IS NOT NULL AND promised_minutes IS NOT NULL), 0), 4) AS on_time_pct
FROM fact_delivered_orders
WHERE is_post_launch_ist = TRUE
GROUP BY day_night_label
ORDER BY day_night_label DESC;
