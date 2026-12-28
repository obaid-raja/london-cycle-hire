-- Count each endpoint at its own local time. Include zero-flow weekdays in the denominator.
WITH events AS (
    SELECT start_time AS ts, lpad(start_station_id, greatest(6, length(start_station_id))::INT, '0') AS station_id, start_station AS station, 1 AS departure FROM clean
    UNION ALL
    SELECT end_time, lpad(end_station_id, greatest(6, length(end_station_id))::INT, '0'), end_station, 0 FROM clean
), totals AS (
    SELECT station_id, arg_max(station, ts) AS station,
           CASE WHEN hour(ts) < 10 THEN 'AM' ELSE 'PM' END AS peak,
           sum(departure)::BIGINT AS departures, sum(1-departure)::BIGINT AS arrivals
    FROM events
    WHERE isodow(ts) <= 5 AND hour(ts) IN (7,8,9,16,17,18)
      AND ts >= DATE '2024-06-01' AND ts < DATE '2026-06-01'
    GROUP BY station_id, peak
), days AS (
    SELECT count(DISTINCT day) AS weekdays FROM clean WHERE NOT is_weekend
)
SELECT totals.*, weekdays, round((arrivals-departures)/weekdays, 2) AS net_per_day, lat, lon
FROM totals CROSS JOIN days
LEFT JOIN read_csv('data/stations.csv', types={'station_id':'VARCHAR'}) USING (station_id)
ORDER BY peak, net_per_day, station_id;
