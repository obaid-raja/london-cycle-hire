-- Four days to replay, chosen by rule rather than by eye, all from the latest year of journey files.
WITH d AS (
    SELECT day, count(*) AS hires, isodow(day) AS dow FROM clean WHERE day >= DATE '2025-06-01' GROUP BY day
), w AS (
    SELECT d.*, precipitation_sum AS rain_mm, temperature_2m_mean AS temp_c,
           median(hires) OVER (PARTITION BY dow > 5) AS typical
    FROM d JOIN read_csv('data/weather.csv') w ON w.time = d.day
)
(SELECT 'Typical weekday' AS label, * FROM w WHERE dow <= 5 ORDER BY abs(hires - typical), day LIMIT 1)
UNION ALL
(SELECT 'Typical weekend day', * FROM w WHERE dow > 5 ORDER BY abs(hires - typical), day LIMIT 1)
UNION ALL
(SELECT 'Busiest day', * FROM w ORDER BY hires DESC LIMIT 1)
UNION ALL
(SELECT 'Wettest weekday', * FROM w WHERE dow <= 5 ORDER BY rain_mm DESC LIMIT 1);
