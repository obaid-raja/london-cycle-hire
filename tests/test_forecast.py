import json

import numpy as np
import pandas as pd
import pytest

from cycles import forecast
from cycles.db import ROOT

APP = ROOT / "data/app"


@pytest.fixture(scope="module")
def history():
    d = pd.read_csv(APP / "daily.csv", parse_dates=["day"]).set_index("day")["hires"]
    w = pd.read_csv(APP / "weather_observed.csv", parse_dates=["day"]).set_index("day")
    return d[d >= 1000], w, pd.to_datetime(json.loads((APP / "bank_holidays.json").read_text()))


def test_forecasts_only_use_counts_tfl_had_published():
    assert forecast.cutoff(pd.Period("2026-03", "M")) == pd.Timestamp("2026-01-31")


def test_later_counts_cannot_change_a_forecast(history):
    hires, w, hol = history
    month = [pd.Period("2026-03", "M")]
    changed = hires.copy()
    changed.loc["2026-02-01":] = changed.loc["2026-02-01":] * 3
    a, b = (forecast.backtest(h, w, w, hol, month)["model"] for h in (hires, changed))
    assert np.allclose(a, b)


def test_rain_and_holidays_lower_demand(history):
    hires, w, hol = history
    m = forecast.fit(hires, w, hol)
    x = pd.DataFrame({"temp": [15, 15], "rain": [0, 10], "wind": [12, 12]}, index=pd.to_datetime(["2026-06-02"] * 2))
    dry, wet = forecast.predict(m, x, hol)
    assert wet < 0.9 * dry
    y = forecast.predict(m, pd.DataFrame({"temp": [15, 15], "rain": 0, "wind": 12}, index=pd.to_datetime(["2026-05-18", "2026-05-25"])), hol)
    assert y.iloc[1] < y.iloc[0]


def test_published_backtest():
    b = pd.read_csv(APP / "backtest.csv", parse_dates=["day"])
    m = json.loads((APP / "models.json").read_text())["forecast"]
    assert len(b) == m["test_days"] and forecast.mape(b, "model") == pytest.approx(m["mape"]["model"], abs=0.02)
    assert m["mape"]["model"] < m["mape"]["year_ago"] < m["mape"]["last_four_weeks"]
    r = b["actual"] / b["model"]
    assert r.between(m["lo80"], m["hi80"]).mean() == pytest.approx(0.8, abs=0.01)


def test_hourly_weather_is_reduced_to_the_riding_day():
    t = pd.date_range("2026-01-01", periods=24, freq="h")
    h = {"time": t.astype(str).tolist(), "temperature_2m": [0] * 7 + [10] * 14 + [0] * 3, "precipitation": [5] * 7 + [1] * 14 + [5] * 3, "wind_speed_10m": [8] * 24}
    assert forecast.daily_weather(h).iloc[0].tolist() == [10, 14, 8]
