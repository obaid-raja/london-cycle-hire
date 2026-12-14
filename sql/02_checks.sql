-- 02_checks.sql
-- Every row returned is a failed check; the pipeline stops unless this returns nothing.
-- The key check: my count of hires per month matches TfL's officially published count.

WITH mine AS (
    SELECT month, count(*) AS hires                -- all hires, before cleaning, as TfL counts them
    FROM journeys WHERE start_time < DATE '2026-06-01'
    GROUP BY month
),
official AS (
    SELECT date_trunc('month', day)::DATE AS month, sum(hires) AS hires
    FROM official_daily GROUP BY 1
),
checks AS (
    SELECT 'start dates that did not parse, or end dates on completed hires' AS problem, count(*) AS n
    FROM journeys_raw WHERE start_time IS NULL OR (end_time IS NULL AND end_station_id IS NOT NULL)
  UNION ALL
    SELECT 'duplicate hire ids', count(*) FROM (SELECT hire_id FROM journeys_raw GROUP BY 1 HAVING count(*) > 1)
  UNION ALL
    SELECT 'months missing', 24 - count(*) FROM mine
  UNION ALL
    SELECT 'a month differs from the official TfL count by more than 0.5%', count(*)
    FROM mine JOIN official USING (month)
    WHERE abs(mine.hires - official.hires) > 0.005 * official.hires
  UNION ALL
    SELECT 'cleaning removed more than 2% of hires',
           (count(*) FILTER (WHERE excluded_reason IS NOT NULL) > 0.02 * count(*))::INT FROM journeys
  UNION ALL
    SELECT 'negative durations', count(*) FROM journeys_raw WHERE minutes < 0
)
SELECT * FROM checks WHERE n > 0;
