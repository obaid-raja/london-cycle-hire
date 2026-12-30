"""Plan van trips between stations: a mixed-integer programme solved with HiGHS through SciPy.

Each station has a safe range of bikes: enough to get through the next few hours, but with enough free docks for returns.
A trip carries up to one van load from a station with bikes to spare to one that needs them (or has room). The solver
picks the trips that remove the most shortage and overcrowding, with a small cost per kilometre to break ties.
"""
import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, vstack

KM_COST = 0.05


def km(lat1, lon1, lat2, lon2):
    """Straight-line distance in km. Accurate to well under 1% across London."""
    return np.hypot((np.asarray(lat1) - lat2) * 111.2, (np.asarray(lon1) - lon2) * 69.3)


def safe_range(docks, need_bikes, need_docks):
    """Lowest and highest safe number of bikes. If a station can't cover both needs, split its docks in proportion."""
    docks, a, b = (np.asarray(x, dtype=float) for x in (docks, need_bikes, need_docks))
    split = np.round(docks * a / np.maximum(a + b, 1))
    tight = a + b > docks
    return np.where(tight, split, a).astype(int), np.where(tight, split, docks - b).astype(int)


def solve(s, trips=20, capacity=20, max_km=3.0, neighbours=6, seconds=4):
    """s needs lat, lon, bikes, low, high. Returns one row per trip: from, to (row positions), bikes, km."""
    bikes, low, high = (s[c].to_numpy(dtype=float) for c in ("bikes", "low", "high"))
    short, over = np.maximum(0, low - bikes), np.maximum(0, bikes - high)
    spare, room = np.maximum(0, bikes - low), np.maximum(0, high - bikes)
    d = km(s["lat"].to_numpy()[:, None], s["lon"].to_numpy()[:, None], s["lat"].to_numpy(), s["lon"].to_numpy())
    useful = (spare[:, None] > 0) & (room > 0) & ((short > 0) | (over[:, None] > 0)) & (d <= max_km)
    np.fill_diagonal(useful, False)
    # keep the nearest options for each station that needs help
    dd = np.where(useful, d, np.inf)
    keep = np.zeros_like(useful)
    for j in np.flatnonzero(short > 0):
        keep[np.argsort(dd[:, j])[:neighbours], j] = True
    for i in np.flatnonzero(over > 0):
        keep[i, np.argsort(dd[i])[:neighbours]] = True
    i, j = np.nonzero(keep & useful)
    m, n = len(i), len(s)
    empty = pd.DataFrame({"from": [], "to": [], "bikes": [], "km": []}).astype({"from": int, "to": int, "bikes": int})
    if m == 0 or trips == 0:
        return empty
    # variables: bikes moved x (m), trip used z (m), shortage met c (n), overcrowding relieved r (n)
    e, ones = np.arange(m), np.ones(m)
    N = 2 * m + 2 * n

    def block(rows, cols, vals, height):
        return coo_matrix((vals, (rows, cols)), shape=(height, N))

    st = np.arange(n)
    A = vstack([
        block(i, e, ones, n), block(j, e, ones, n),                                               # stock and room
        block(np.r_[e, e], np.r_[e, m + e], np.r_[ones, -capacity * ones], m),                    # a load needs a trip
        block(np.r_[st, j], np.r_[2 * m + st, e], np.r_[np.ones(n), -ones], n),                   # met <= delivered
        block(np.r_[st, i], np.r_[2 * m + n + st, e], np.r_[np.ones(n), -ones], n),               # relieved <= taken
        block(np.zeros(m, int), m + e, ones, 1)])                                                 # number of trips
    upper = np.r_[spare, room, np.zeros(m), np.zeros(n), np.zeros(n), trips]
    cost = np.r_[np.zeros(m), KM_COST * d[i, j], -np.ones(2 * n)]
    res = milp(cost, constraints=LinearConstraint(A.tocsr(), -np.inf, upper),
               bounds=Bounds(0, np.r_[np.full(m, capacity), ones, short, over]),
               integrality=np.r_[np.zeros(m), ones, np.zeros(2 * n)], options={"time_limit": seconds, "mip_rel_gap": 0.02})
    if res.x is None:
        return empty
    x = np.floor(res.x[:m] + 1e-6).astype(int)
    out = pd.DataFrame({"from": i, "to": j, "bikes": x, "km": d[i, j]})[x > 0]
    return out.sort_values("bikes", ascending=False, ignore_index=True)


def apply(bikes, plan):
    """Stock at each station after the trips."""
    after = np.asarray(bikes).copy()
    np.subtract.at(after, plan["from"].to_numpy(), plan["bikes"].to_numpy())
    np.add.at(after, plan["to"].to_numpy(), plan["bikes"].to_numpy())
    return after
