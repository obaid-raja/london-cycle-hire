"""How likely is a station to run out of bikes, or out of docks, in the next few hours?

For every past day I add up arrivals minus departures from a start hour onwards and record the lowest and highest
points reached. A station holding 8 bikes runs empty if the running total falls by 8 or more. The risk is simply
the share of comparable past days (same day type, same season) on which that happened.
"""
import numpy as np
import pandas as pd

START = pd.Timestamp("2024-06-01")
DAYS, QUARTERS, HORIZONS, LEVELS = 730, 96, (1, 2, 3), 60
CLASSES = ["Weekday, Apr to Sep", "Weekday, Oct to Mar", "Weekend, Apr to Sep", "Weekend, Oct to Mar"]
# England bank holidays in the journey period. They behave like weekends, so they are grouped with them.
BANK_HOLIDAYS = pd.to_datetime([
    "2024-08-26", "2024-12-25", "2024-12-26", "2025-01-01", "2025-04-18", "2025-04-21", "2025-05-05", "2025-05-26",
    "2025-08-25", "2025-12-25", "2025-12-26", "2026-01-01", "2026-04-03", "2026-04-06", "2026-05-04", "2026-05-25"])


def day_class(date, holidays=BANK_HOLIDAYS):
    """0 to 3, an index into CLASSES."""
    date = pd.Timestamp(date).normalize()
    off = date.day_of_week >= 5 or date in holidays
    return 2 * int(off) + int(date.month >= 10 or date.month <= 3)


def dense(quarters, ids):
    """Station x day x quarter-hour array of net change in bikes, with 3 hours of the next day on the end."""
    pos = {s: i for i, s in enumerate(ids)}
    q = quarters[quarters["station_id"].isin(pos)]
    net = np.zeros((len(ids), DAYS + 1, QUARTERS), dtype=np.int16)
    net[q["station_id"].map(pos).to_numpy(), q["d"].to_numpy(), q["q"].to_numpy()] = q["net"].to_numpy()
    active = (net[:, :DAYS] != 0).any(axis=2)          # a closed station has no movements: leave those days out
    return np.concatenate([net[:, :DAYS], net[:, 1:, : 4 * max(HORIZONS)]], axis=2), active


def extremes(net, hour, horizon):
    """Largest fall and largest rise in bikes, station x day, over `horizon` hours from `hour`."""
    path = net[:, :, 4 * hour: 4 * (hour + horizon)].cumsum(axis=2)
    return np.maximum(0, -path.min(axis=2)), np.maximum(0, path.max(axis=2))


def exceed(values, active):
    """Share of active days on which the value reached 1, 2, ... LEVELS. Station x level, NaN if under 20 days."""
    v = np.where(active, np.minimum(values, LEVELS), -1)
    n = active.sum(axis=1)
    out = np.stack([(v >= b).sum(axis=1) for b in range(1, LEVELS + 1)], axis=1).astype(float)
    return np.where(n[:, None] >= 20, out / np.maximum(n, 1)[:, None], np.nan)


def fit(net, active, classes):
    """Percent table [empty/full, station, class, hour, horizon, level] as uint8, 255 where there is no history."""
    out = np.full((2, len(net), 4, 24, len(HORIZONS), LEVELS), 255, dtype=np.uint8)
    for h in range(24):
        for k, horizon in enumerate(HORIZONS):
            for side, v in enumerate(extremes(net, h, horizon)):
                for c in range(4):
                    m = classes == c
                    p = exceed(v[:, m], active[:, m])
                    out[side, :, c, h, k] = np.where(np.isnan(p), 255, np.round(100 * np.nan_to_num(p))).astype(np.uint8)
    return out


def lookup(table, station, cls, hour, horizon, stock):
    """Risk (0 to 1) for arrays of stations and stock. For 'full' pass free docks as stock. NaN if no history."""
    stock = np.asarray(stock)
    p = table[np.asarray(station), cls, hour, HORIZONS.index(horizon), np.clip(stock, 1, LEVELS) - 1].astype(float)
    return np.where(stock <= 0, 1.0, np.where(p == 255, np.nan, p / 100))


def needed(table, station, cls, hour, horizon, tolerance=0.2):
    """Smallest stock that keeps the risk at or below `tolerance`. 0 where there is no history."""
    p = table[np.asarray(station), cls, hour, HORIZONS.index(horizon)].astype(float)
    p[p == 255] = 0
    return (p > 100 * tolerance).sum(axis=1) + 1


def validate(net, active, classes, hours=(7, 8, 12, 16, 17, 20), stocks=(2, 4, 6, 8, 12, 16)):
    """Learn from the first year, score on the second. Benchmark: the network average for that hour and stock."""
    train = np.arange(DAYS) < 365
    rows = []
    for h in hours:
        for side, v in zip(("empty", "full"), extremes(net, h, 3)):
            for c in range(4):
                a, b = train & (classes == c), ~train & (classes == c)
                off = classes // 2 == c // 2
                own = exceed(v[:, a], active[:, a])
                no_season = exceed(v[:, train & off], active[:, train & off])
                for s in stocks:
                    p, flat = own[:, s - 1], no_season[:, s - 1]
                    ok = ~np.isnan(p) & ~np.isnan(flat)
                    mean = (v[:, a] >= s)[active[:, a]].mean()
                    n = active[ok][:, b].sum(axis=1)
                    hit = ((v[ok][:, b] >= s) & active[ok][:, b]).sum(axis=1)
                    rows.append(pd.DataFrame({"side": side, "hour": h, "class": c, "stock": s, "n": n, "hits": hit,
                                              "p": p[ok], "p_no_season": flat[ok], "p_average": mean}))
    return pd.concat(rows, ignore_index=True)


def brier(v, col):
    """Mean squared error of the probability, over station-days."""
    return float((v["hits"] * (1 - v[col]) ** 2 + (v["n"] - v["hits"]) * v[col] ** 2).sum() / v["n"].sum())


def calibration(v):
    """When the model said 30%, how often did it happen?"""
    band = np.minimum((v["p"] * 10).astype(int), 9)
    g = v.assign(band=band, said=v["p"] * v["n"]).groupby("band")[["said", "hits", "n"]].sum()
    return pd.DataFrame({"predicted": g["said"] / g["n"], "observed": g["hits"] / g["n"], "station_days": g["n"]}).reset_index()
