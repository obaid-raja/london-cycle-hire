-- Net change in bikes (arrivals minus departures) per station, day and quarter hour. Feeds the empty/full risk model.
WITH events AS (
    SELECT lpad(start_station_id, greatest(6, length(start_station_id))::INT, '0') AS station_id, start_time AS ts, -1 AS change FROM clean
    UNION ALL
    SELECT lpad(end_station_id, greatest(6, length(end_station_id))::INT, '0'), end_time, 1 FROM clean
)
SELECT station_id, date_diff('day', DATE '2024-06-01', ts::DATE)::INT AS d,
       (hour(ts) * 4 + minute(ts) // 15)::INT AS q, sum(change)::INT AS net
FROM events WHERE ts >= DATE '2024-06-01' AND ts < DATE '2026-06-01'
GROUP BY ALL HAVING sum(change) <> 0;
