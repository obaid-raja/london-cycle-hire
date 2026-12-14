import duckdb
import pytest

from cycles import db


def _journeys(con, rows):
    con.execute("""CREATE TABLE journeys_raw (hire_id BIGINT, start_time TIMESTAMP, end_time TIMESTAMP,
        start_station_id VARCHAR, start_station VARCHAR, end_station_id VARCHAR, end_station VARCHAR,
        bike_id VARCHAR, bike_model VARCHAR, minutes DOUBLE)""")
    con.executemany("INSERT INTO journeys_raw VALUES (?, ?, ?, ?, '', ?, '', '1', ?, ?)", rows)


def test_both_tfl_date_formats_are_parsed():
    con = duckdb.connect()
    out = con.execute("""SELECT coalesce(try_strptime(s, '%Y-%m-%d %H:%M'), try_strptime(s, '%d/%m/%Y %H:%M'))::VARCHAR
                         FROM (VALUES ('14/08/2024 23:59'), ('2026-05-31 08:05')) t(s)""").fetchall()
    assert [r[0] for r in out] == ["2024-08-14 23:59:00", "2026-05-31 08:05:00"]


def test_cleaning_rules():
    con = duckdb.connect()
    _journeys(con, [
        (1, "2025-01-06 08:00", "2025-01-06 08:12", "A", "B", "Classic", 12.0),   # kept
        (2, "2025-01-06 08:00", "2025-01-06 08:00", "A", "A", "Classic", 0.5),    # re-docked within a minute
        (3, "2025-01-06 08:00", "2025-01-06 08:00", "A", "B", "Classic", 0.5),    # short but a real trip: kept
        (4, "2025-01-06 08:00", "2025-01-08 08:00", "A", "B", "E-bike", 2880.0),  # longer than 24 hours
        (5, "2025-01-06 08:00", None, "A", None, "E-bike", 30.0),                  # no end station
    ])
    sql = (db.SQL / "01_load.sql").read_text(encoding="utf-8")
    sql = sql[sql.index("CREATE OR REPLACE TABLE journeys AS"):sql.index("CREATE OR REPLACE TABLE official_daily")]
    con.execute(sql)
    got = dict(con.execute("SELECT hire_id, coalesce(excluded_reason, 'kept') FROM journeys").fetchall())
    assert got == {1: "kept", 2: "re-docked within a minute", 3: "kept", 4: "longer than 24 hours", 5: "no end station"}


def test_hourly_profile_averages_over_days_of_each_type():
    con = duckdb.connect()
    con.execute("""CREATE TABLE clean AS SELECT * FROM (VALUES
        (DATE '2025-01-06', 8, false), (DATE '2025-01-06', 8, false), (DATE '2025-01-07', 8, false),
        (DATE '2025-01-11', 8, true)) t(day, hour, is_weekend)""")
    out = db.run_file(con, "07_hourly_profile.sql").set_index("day_type")["avg_hires_per_day"]
    assert out["Weekday"] == pytest.approx(1.5)      # 3 hires over 2 weekdays, not 3
    assert out["Weekend"] == pytest.approx(1.0)


@pytest.fixture(scope="module")
def loaded():
    if not any((db.ROOT / "data" / "raw").glob("*JourneyDataExtract*.parquet")):
        pytest.skip("TfL journey files not downloaded")
    con = db.connect(":memory:")
    db.run_file(con, "01_load.sql")
    return con


def test_data_matches_official_tfl_counts(loaded):
    assert db.run_file(loaded, "02_checks.sql").empty


def test_every_analysis_query_runs(loaded):
    for f in db.analysis_files():
        assert len(db.run_file(loaded, f)) > 0, f
