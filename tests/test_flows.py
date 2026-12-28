from cycles import db


def test_peak_boundaries_and_terminal_padding():
    con = db.connect(":memory:")
    con.execute("""CREATE TABLE clean AS
        SELECT ts AS start_time, ts + INTERVAL 20 MINUTE AS end_time,
               id AS start_station_id, 'A' AS start_station,
               '000999' AS end_station_id, 'B' AS end_station,
               ts::DATE AS day, isodow(ts)>5 AS is_weekend
        FROM (VALUES (TIMESTAMP '2025-01-06 06:55','1072'),
                     (TIMESTAMP '2025-01-06 07:00','001072'),
                     (TIMESTAMP '2025-01-06 09:55','1072'),
                     (TIMESTAMP '2025-01-07 16:00','1072'),
                     (TIMESTAMP '2025-01-11 08:00','1072')) t(ts,id)""")
    result = db.run_file(con, "09_station_flows.sql")
    assert len(result) == 4
    assert result.net_per_day.tolist() == [-1, 1, -0.5, 0.5]
    assert result.lat.notna().all()


def test_weather_and_outputs():
    con = db.connect(":memory:")
    con.execute("""CREATE TABLE clean AS SELECT day::DATE AS day
        FROM generate_series(DATE '2024-06-01', DATE '2026-05-31', INTERVAL 1 DAY) t(day)""")
    days = db.run_file(con, "10_weather.sql")
    assert len(days) == days.day.nunique() == 730
    assert not days.isna().any().any()
    assert (days.dry_baseline == 1).all()
    assert ((days.conditions == "Wet") == (days.rain_mm >= 1)).all()
