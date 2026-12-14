-- 05_monthly.sql
-- Question: month by month, how many hires, how many on e-bikes, and how does it compare with a year earlier?
-- The journey files stop in May 2026; TfL's official daily counts run later, so they extend the total.
-- Technique: LEFT JOIN of two monthly series, LAG(..., 12) for the year-on-year change.

WITH journeys_m AS (
    SELECT month,
           count(*)                                         AS hires,
           count(*) FILTER (WHERE bike_model = 'E-bike')    AS ebike_hires,
           median(minutes)                                  AS median_minutes
    FROM clean GROUP BY month
),
official_m AS (
    SELECT date_trunc('month', day)::DATE AS month, sum(hires) AS official_hires
    FROM official_daily
    WHERE day >= DATE '2023-06-01'
    GROUP BY 1
)
SELECT
    o.month,
    o.official_hires,
    round(100.0 * (o.official_hires - LAG(o.official_hires, 12) OVER (ORDER BY o.month))
          / LAG(o.official_hires, 12) OVER (ORDER BY o.month), 1)            AS official_change_vs_last_year_pct,
    j.hires                                                                   AS clean_hires,
    j.ebike_hires,
    round(100.0 * j.ebike_hires / j.hires, 1)                                 AS ebike_share_pct,
    round(j.median_minutes, 1)                                                AS median_minutes
FROM official_m o LEFT JOIN journeys_m j USING (month)
WHERE o.month >= DATE '2024-06-01'
ORDER BY o.month;
