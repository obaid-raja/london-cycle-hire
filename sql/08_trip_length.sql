-- 08_trip_length.sql
-- Question: how long are hires, and do e-bikes get used differently from classic bikes?
-- Technique: bucket durations with CASE, count per bucket, then each bucket's share of that bike type's
-- hires with a window SUM() over the grouped counts.

WITH b AS (
    SELECT bike_model,
           CASE WHEN minutes < 10 THEN '1: under 10 min'
                WHEN minutes < 20 THEN '2: 10 to 20 min'
                WHEN minutes < 30 THEN '3: 20 to 30 min'
                WHEN minutes < 60 THEN '4: 30 to 60 min'
                ELSE '5: over an hour' END AS bucket
    FROM clean
),
counts AS (
    SELECT bucket, bike_model, count(*) AS hires FROM b GROUP BY bucket, bike_model
)
SELECT bucket, bike_model, hires,
       round(100.0 * hires / sum(hires) OVER (PARTITION BY bike_model), 1) AS share_of_model_pct
FROM counts
ORDER BY bucket, bike_model;
