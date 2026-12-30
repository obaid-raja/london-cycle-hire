-- Hires starting at each station by month, split by bike type.
SELECT lpad(start_station_id, greatest(6, length(start_station_id))::INT, '0') AS station_id, month,
       count(*)::INT AS hires, count(*) FILTER (WHERE bike_model = 'E-bike')::INT AS ebike_hires
FROM clean GROUP BY ALL ORDER BY ALL;
