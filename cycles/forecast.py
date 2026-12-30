"""Forecast daily hires for the whole network from the calendar and the weather.

A regression on log hires, solved with NumPy: day of week, bank holidays, Christmas, a yearly cycle, temperature, rain and
wind. The level is then adjusted using the latest four weeks of counts. TfL publishes counts with a delay, so a
forecast for month M only uses counts up to the end of month M-2, in the backtest and in the app.
"""
import json
import urllib.request

import numpy as np
import pandas as pd

LAT_LON = "latitude=51.507&longitude=-0.128&timezone=Europe%2FLondon"
VARS = ["temperature_2m", "precipitation", "wind_speed_10m"]
TRAIN_FROM = pd.Timestamp("2023-01-01")      # after the September 2022 price change, which cut hires sharply
RIDGE = 1.0


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "LondonCycleHire/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def daily_weather(hourly, suffix=""):
    """Hourly values to one row a day over the riding day, 07:00 to 20:59."""
    h = pd.DataFrame({v: hourly[v + suffix] for v in VARS} | {"time": pd.to_datetime(hourly["time"])})
    h = h[h["time"].dt.hour.between(7, 20)]
    g = h.groupby(h["time"].dt.normalize())
    d = pd.DataFrame({"temp": g["temperature_2m"].mean(), "rain": g["precipitation"].sum(min_count=14), "wind": g["wind_speed_10m"].mean()})
    d.index.name = "day"
    return d.dropna()


def live_weather(days=7):
    j = _get(f"https://api.open-meteo.com/v1/forecast?{LAT_LON}&hourly={','.join(VARS)}&forecast_days={days}")
    return daily_weather(j["hourly"])


def archive_weather(start, end, ahead=False):
    """Observed weather, or with ahead=True what was forecast one day before."""
    s = "_previous_day1" if ahead else ""
    host = "previous-runs-api.open-meteo.com/v1/forecast" if ahead else "archive-api.open-meteo.com/v1/archive"
    j = _get(f"https://{host}?{LAT_LON}&start_date={start}&end_date={end}&hourly={','.join(v + s for v in VARS)}")
    return daily_weather(j["hourly"], s)


def features(weather, holidays):
    i = weather.index
    doy = 2 * np.pi * i.day_of_year.to_numpy() / 365.25
    hol = i.isin(holidays)
    xmas = ((i.month == 12) & (i.day >= 24)) | ((i.month == 1) & (i.day == 1))
    t = weather["temp"].to_numpy() / 10
    cols = [np.ones(len(i))]
    cols += [((i.day_of_week == d) & ~hol).astype(float) for d in range(1, 7)]
    cols += [hol.astype(float), xmas.astype(float)]
    cols += [f(k * doy) for k in (1, 2, 3) for f in (np.sin, np.cos)]
    rain = np.log1p(weather["rain"].to_numpy())
    cols += [t, t ** 2, np.maximum(0, t - 2.4), rain, rain * (i.day_of_week >= 5), weather["wind"].to_numpy() / 10]
    return np.column_stack([np.asarray(c, dtype=float) for c in cols])


def fit(hires, weather, holidays):
    """hires: Series by day. Returns the coefficients and the level adjustment from the last 28 days."""
    d = pd.concat([hires.rename("hires"), weather], axis=1, join="inner").loc[TRAIN_FROM:].dropna()
    X, y = features(d, holidays), np.log(d["hires"].to_numpy())
    P = RIDGE * np.eye(X.shape[1])
    P[0, 0] = 0
    w = np.ones(len(y))
    for _ in range(5):                       # down-weight strikes and closures so they don't distort the fit
        b = np.linalg.solve(X.T @ (X * w[:, None]) + P, X.T @ (w * y))
        r = y - X @ b
        s = 1.4826 * np.median(np.abs(r))
        w = np.minimum(1, 2 * s / np.maximum(np.abs(r), 1e-9))
    return b, float(np.median(r[-28:]))


def predict(model, weather, holidays):
    b, level = model
    return pd.Series(np.exp(features(weather, holidays) @ b + level), index=weather.index)


def cutoff(month):
    """Last day of counts a forecast for this month may use."""
    return (pd.Period(month, "M") - 2).end_time.normalize()


def backtest(hires, observed, ahead, holidays, months):
    """Refit for each month on what was known; use the weather forecast issued the day before, not the actual weather."""
    out = []
    for m in months:
        known = hires.loc[:cutoff(m)]
        days = hires.loc[str(m)].index.intersection(ahead.index)
        model = fit(known, observed, holidays)
        recent = known.iloc[-28:]
        year_ago = pd.Series([hires.get(d - pd.Timedelta(days=364), np.nan) for d in days], index=days)
        out.append(pd.DataFrame({
            "actual": hires.loc[days], "model": predict(model, ahead.loc[days], holidays),
            "last_four_weeks": recent.groupby(recent.index.day_of_week).mean().reindex(days.day_of_week).to_numpy(),
            "year_ago": year_ago}))
    return pd.concat(out)


def mape(b, col):
    return float(100 * (b[col] / b["actual"] - 1).abs().mean())
