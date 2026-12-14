-- 01_load.sql
-- Load two years of TfL cycle hire journeys (June 2024 to May 2026) into one clean table.
--
-- One row = one hire. TfL's files changed date format part-way through: older files write 14/08/2024 23:59,
-- newer ones 2026-05-31 23:59. Both are parsed explicitly; 02_checks.sql stops the pipeline if any date fails.

CREATE OR REPLACE TABLE journeys_raw AS
SELECT
    "Number"::BIGINT                                                                AS hire_id,
    coalesce(try_strptime("Start date", '%Y-%m-%d %H:%M'),
             try_strptime("Start date", '%d/%m/%Y %H:%M'))                         AS start_time,
    coalesce(try_strptime("End date", '%Y-%m-%d %H:%M'),
             try_strptime("End date", '%d/%m/%Y %H:%M'))                           AS end_time,
    nullif(trim("Start station number"), '')                                         AS start_station_id,
    trim("Start station")                                                            AS start_station,
    nullif(trim("End station number"), '')                                           AS end_station_id,
    trim("End station")                                                              AS end_station,
    "Bike number"                                                                    AS bike_id,
    CASE WHEN "Bike model" = 'CLASSIC' THEN 'Classic' ELSE 'E-bike' END              AS bike_model,
    "Total duration (ms)"::BIGINT / 60000.0                                          AS minutes
FROM read_parquet('data/raw/*JourneyDataExtract*.parquet', union_by_name = true);

-- Cleaning rules. Each is counted in 03_cleaning_log.sql rather than silently dropped.
CREATE OR REPLACE TABLE journeys AS
SELECT *,
       start_time::DATE                                      AS day,
       date_trunc('month', start_time)::DATE                 AS month,
       hour(start_time)                                      AS hour,
       dayofweek(start_time) IN (0, 6)                       AS is_weekend,
       CASE
           WHEN start_time >= DATE '2026-06-01'                         THEN 'outside the period'
           WHEN end_station_id IS NULL                                  THEN 'no end station'
           WHEN minutes < 1 AND start_station_id = end_station_id       THEN 're-docked within a minute'
           WHEN minutes > 24 * 60                                       THEN 'longer than 24 hours'
           ELSE NULL
       END                                                   AS excluded_reason
FROM journeys_raw;

CREATE OR REPLACE VIEW clean AS
SELECT * EXCLUDE (excluded_reason) FROM journeys WHERE excluded_reason IS NULL;

-- TfL's official count of hires per day (London Datastore), July 2010 to the latest month
CREATE OR REPLACE TABLE official_daily AS
SELECT day::DATE AS day, hires::INTEGER AS hires
FROM read_csv('data/raw/official_daily_hires.csv', header = true);
