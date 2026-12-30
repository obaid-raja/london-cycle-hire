-- Every station-to-station route with at least 50 hires in two years: how long it takes on each type of bike.
-- A median is only reported when at least 15 hires stand behind it.
WITH r AS (
    SELECT lpad(start_station_id, greatest(6, length(start_station_id))::INT, '0') AS from_id,
           lpad(end_station_id, greatest(6, length(end_station_id))::INT, '0')     AS to_id,
           bike_model, minutes, is_weekend, hour
    FROM clean
)
SELECT from_id, to_id, count(*)::INT AS hires,
       count(*) FILTER (WHERE bike_model = 'E-bike')::INT AS ebike_hires,
       CASE WHEN count(*) FILTER (WHERE bike_model = 'Classic') >= 15 THEN median(minutes) FILTER (WHERE bike_model = 'Classic') END::FLOAT AS classic_min,
       CASE WHEN count(*) FILTER (WHERE bike_model = 'E-bike') >= 15 THEN median(minutes) FILTER (WHERE bike_model = 'E-bike') END::FLOAT   AS ebike_min,
       quantile_cont(minutes, 0.1)::FLOAT AS p10, quantile_cont(minutes, 0.9)::FLOAT AS p90,
       (count(*) FILTER (WHERE is_weekend) / count(*))::FLOAT AS weekend_share,
       mode(hour)::TINYINT AS busiest_hour
FROM r GROUP BY from_id, to_id HAVING count(*) >= 50
ORDER BY from_id, hires DESC;
