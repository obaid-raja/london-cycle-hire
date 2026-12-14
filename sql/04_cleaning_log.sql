-- 04_cleaning_log.sql
-- How many hires each cleaning rule removed. Nothing is dropped without being counted.
SELECT coalesce(excluded_reason, 'kept')                 AS rule,
       count(*)                                          AS hires,
       round(100.0 * count(*) / sum(count(*)) OVER (), 3) AS pct_of_all
FROM journeys
GROUP BY 1
ORDER BY hires DESC;
