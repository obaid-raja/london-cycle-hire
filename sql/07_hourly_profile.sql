-- 07_hourly_profile.sql
-- Question: when do people ride? Average hires starting in each hour, on weekdays and at weekends.
-- Technique: count hires per day and hour first, then average over the days of each type,
-- so a type with more days (weekdays) is not counted five times over.

WITH per_day_hour AS (
    SELECT day, hour, is_weekend, count(*) AS hires
    FROM clean GROUP BY ALL
),
days AS (
    SELECT is_weekend, count(DISTINCT day) AS n_days FROM clean GROUP BY 1
)
SELECT
    p.hour,
    CASE WHEN p.is_weekend THEN 'Weekend' ELSE 'Weekday' END     AS day_type,
    round(sum(p.hires) / d.n_days, 1)                            AS avg_hires_per_day
FROM per_day_hour p JOIN days d USING (is_weekend)
GROUP BY p.hour, p.is_weekend, d.n_days
ORDER BY day_type, p.hour;
