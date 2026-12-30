import numpy as np
import pandas as pd

from cycles import plan


def _stations(n=60, seed=1):
    r = np.random.default_rng(seed)
    docks = r.integers(15, 45, n)
    s = pd.DataFrame({"lat": 51.51 + r.normal(0, .012, n), "lon": -.12 + r.normal(0, .02, n), "bikes": (docks * r.random(n)).astype(int)})
    s["low"], s["high"] = plan.safe_range(docks, r.integers(1, 14, n), r.integers(1, 14, n))
    return s


def test_plan_respects_every_limit():
    s = _stations()
    p = plan.solve(s, trips=8, capacity=10, max_km=2)
    after = plan.apply(s["bikes"], p)
    assert 0 < len(p) <= 8 and p["bikes"].between(1, 10).all() and (p["km"] <= 2).all()
    assert after.sum() == s["bikes"].sum()
    gives, takes = p["from"].unique(), p["to"].unique()
    assert (after[gives] >= s["low"].to_numpy()[gives]).all()       # no donor is left short
    assert (after[takes] <= s["high"].to_numpy()[takes]).all()      # no receiver is overfilled


def test_more_trips_never_help_less():
    s = _stations()

    def problem(trips):
        a = plan.apply(s["bikes"], plan.solve(s, trips=trips, capacity=10))
        return (np.maximum(0, s["low"] - a) + np.maximum(0, a - s["high"])).sum()

    assert problem(0) >= problem(5) >= problem(15)


def test_finds_the_obvious_trip():
    s = pd.DataFrame({"lat": [51.51, 51.512, 51.53], "lon": [-.12, -.12, -.12], "bikes": [20, 0, 20], "low": [5, 8, 5], "high": [18, 20, 20]})
    p = plan.solve(s, trips=1)
    assert len(p) == 1 and tuple(p.loc[0, ["from", "to"]]) == (0, 1) and p.loc[0, "bikes"] >= 8


def test_nothing_to_do():
    s = pd.DataFrame({"lat": [51.51, 51.512], "lon": [-.12, -.12], "bikes": [10, 10], "low": [5, 5], "high": [15, 15]})
    assert plan.solve(s).empty


def test_safe_range_splits_the_docks_when_both_needs_cannot_fit():
    low, high = plan.safe_range([20, 20], [5, 30], [5, 10])
    assert low.tolist() == [5, 15] and high.tolist() == [15, 15]
