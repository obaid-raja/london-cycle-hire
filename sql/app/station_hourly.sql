-- Departures and arrivals per station and hour in the latest year, for an average weekday and weekend day.
-- Arrivals are counted at the time the hire ENDS, not when it started.
WITH events AS (
    SELECT lpad(start_station_id, greatest(6, length(start_station_id))::INT, '0') AS station_id, start_time AS ts, 1 AS dep, (bike_model = 'E-bike')::INT AS ebike FROM clean
    UNION ALL
    SELECT lpad(end_station_id, greatest(6, length(end_station_id))::INT, '0'), end_time, 0, 0 FROM clean
), days AS (
    SELECT isodow(day) > 5 AS is_weekend, count(DISTINCT day) AS n FROM clean WHERE day >= DATE '2025-06-01' GROUP BY 1
)
SELECT station_id, isodow(ts) > 5 AS is_weekend, hour(ts)::TINYINT AS hour,
       round(sum(dep) / any_value(n), 3)::FLOAT       AS departures,
       round(sum(1 - dep) / any_value(n), 3)::FLOAT   AS arrivals,
       round(sum(ebike) / any_value(n), 3)::FLOAT     AS ebike_departures
FROM events JOIN days ON days.is_weekend = (isodow(ts) > 5)
WHERE ts >= DATE '2025-06-01' AND ts < DATE '2026-06-01'
GROUP BY ALL
ORDER BY ALL;
