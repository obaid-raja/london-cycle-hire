-- 03_reconciliation.sql
-- My monthly hire counts next to TfL's official published counts (quoted in the README).
WITH mine AS (
    SELECT month, count(*) AS my_hires FROM journeys WHERE start_time < DATE '2026-06-01' GROUP BY month
),
official AS (
    SELECT date_trunc('month', day)::DATE AS month, sum(hires) AS official_hires FROM official_daily GROUP BY 1
)
SELECT month, official_hires, my_hires,
       my_hires - official_hires                                     AS difference,
       round(100.0 * (my_hires - official_hires) / official_hires, 2) AS difference_pct
FROM mine JOIN official USING (month)
ORDER BY month;
