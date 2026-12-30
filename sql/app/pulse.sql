-- Average hires by day of week and hour, for each month and bike type.
WITH d AS (SELECT month, isodow(day) AS dow, count(DISTINCT day) AS n FROM clean GROUP BY ALL)
SELECT c.month, isodow(c.day)::TINYINT AS dow, c.hour::TINYINT AS hour, c.bike_model, count(*)::INT AS hires, any_value(n)::TINYINT AS days
FROM clean c JOIN d ON d.month = c.month AND d.dow = isodow(c.day)
GROUP BY ALL ORDER BY ALL;
