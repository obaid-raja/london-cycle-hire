-- Compare within the same calendar month and weekday/weekend group.
WITH daily AS (
    SELECT day, count(*) AS hires FROM clean GROUP BY day
), matched AS (
    SELECT day, hires, temperature_2m_mean AS temp_c, precipitation_sum AS rain_mm,
           CASE WHEN precipitation_sum >= 1 THEN 'Wet' ELSE 'Dry' END AS conditions,
           date_trunc('month', day) AS period, isodow(day) <= 5 AS weekday
    FROM daily LEFT JOIN read_csv('data/weather.csv') w ON daily.day = w.time
)
SELECT day, hires, temp_c, rain_mm, conditions, weekday,
       round(avg(hires) FILTER (WHERE conditions='Dry') OVER (PARTITION BY period, weekday), 2) AS dry_baseline
FROM matched ORDER BY day;
