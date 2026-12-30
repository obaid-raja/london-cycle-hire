-- One row per docking station that can be placed on the map, with its latest name.
-- TfL writes some terminal numbers with leading zeros and some without, so they are padded to six digits.
WITH ends AS (
    SELECT lpad(start_station_id, greatest(6, length(start_station_id))::INT, '0') AS station_id, start_station AS station, start_time AS ts FROM clean
    UNION ALL
    SELECT lpad(end_station_id, greatest(6, length(end_station_id))::INT, '0'), end_station, end_time FROM clean
)
SELECT station_id, arg_max(station, ts) AS station, count(*) AS movements, max(ts)::DATE AS last_used, any_value(lat) AS lat, any_value(lon) AS lon
FROM ends JOIN read_csv('data/stations.csv', types = {'station_id': 'VARCHAR'}) USING (station_id)
GROUP BY station_id
ORDER BY station_id;
