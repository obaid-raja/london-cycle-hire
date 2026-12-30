-- Every hire on the replay days (table replay_days), as minutes after midnight.
SELECT c.day, hour(start_time) * 60 + minute(start_time) AS start_min, greatest(1, round(minutes))::INT AS minutes,
       lpad(start_station_id, greatest(6, length(start_station_id))::INT, '0') AS from_id,
       lpad(end_station_id, greatest(6, length(end_station_id))::INT, '0')     AS to_id,
       bike_model = 'E-bike' AS ebike
FROM clean c JOIN replay_days r ON r.day = c.day
ORDER BY c.day, start_min, from_id, to_id;
