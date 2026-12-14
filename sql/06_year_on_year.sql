-- 06_year_on_year.sql
-- Question: did more or fewer people hire bikes in the second year than the first, and on which bikes?
-- Year 1 = June 2024 to May 2025, year 2 = June 2025 to May 2026.

WITH y AS (
    SELECT CASE WHEN start_time < DATE '2025-06-01' THEN 'Jun 2024 to May 2025'
                ELSE 'Jun 2025 to May 2026' END              AS period,
           bike_model, minutes
    FROM clean
)
SELECT period,
       count(*)                                                       AS hires,
       count(*) FILTER (WHERE bike_model = 'Classic')                 AS classic_hires,
       count(*) FILTER (WHERE bike_model = 'E-bike')                  AS ebike_hires,
       round(100.0 * count(*) FILTER (WHERE bike_model = 'E-bike') / count(*), 1) AS ebike_share_pct,
       round(median(minutes) FILTER (WHERE bike_model = 'Classic'), 1)  AS classic_median_minutes,
       round(median(minutes) FILTER (WHERE bike_model = 'E-bike'), 1)   AS ebike_median_minutes
FROM y
GROUP BY period
ORDER BY period;
