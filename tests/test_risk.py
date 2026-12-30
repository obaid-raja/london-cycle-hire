import json

import numpy as np
import pandas as pd
import pytest

from cycles import risk
from cycles.db import ROOT

APP = ROOT / "data/app"


def _quarters(rows):
    return pd.DataFrame(rows, columns=["station_id", "d", "q", "net"])


def test_extremes_follow_the_running_total():
    # from 08:00: -3, +1, -4 gives a lowest point of -6; the +9 falls outside the hour
    q = _quarters([("A", 0, 32, -3), ("A", 0, 33, 1), ("A", 0, 35, -4), ("A", 0, 36, 9)])
    net, active = risk.dense(q, ["A"])
    fall, rise = risk.extremes(net, 8, 1)
    assert fall[0, 0] == 6 and rise[0, 0] == 0
    assert risk.extremes(net, 8, 2)[1][0, 0] == 3
    assert active[0, 0] and not active[0, 1]


def test_late_evening_runs_into_the_next_day():
    net, _ = risk.dense(_quarters([("A", 0, 95, -1), ("A", 1, 2, -5)]), ["A"])
    assert risk.extremes(net, 23, 2)[0][0, 0] == 6


def test_probability_is_the_share_of_active_days():
    values, active = np.array([[5] * 10 + [0] * 30 + [9] * 10]), np.array([[True] * 40 + [False] * 10])
    p = risk.exceed(values, active)
    assert p[0, 4] == pytest.approx(0.25) and p[0, 5] == 0          # closed days are left out
    assert np.isnan(risk.exceed(values[:, :10], active[:, :10])).all()   # under 20 days of history


def test_lookup_and_needed_agree():
    z = np.load(APP / "risk.npz")
    i = np.arange(len(z["ids"]))
    need = risk.needed(z["table"][0], i, 1, 8, 3)
    p = risk.lookup(z["table"][0], i, 1, 8, 3, need)
    inside = need <= risk.LEVELS
    assert (p[inside & ~np.isnan(p)] <= 0.2).all()
    assert (risk.lookup(z["table"][0], i, 1, 8, 3, np.zeros(len(i), dtype=int)) == 1).all()


def test_more_stock_never_raises_the_risk():
    t = np.load(APP / "risk.npz")["table"].astype(int)
    assert (np.diff(t, axis=-1) <= 0).all()
    assert (np.diff(t, axis=-2)[t[..., 1:, :] < 255] >= 0).all()     # a longer look-ahead never lowers it


def test_day_classes():
    assert [risk.day_class(d) for d in ("2025-07-01", "2025-01-07", "2025-07-05", "2025-12-25")] == [0, 1, 2, 3]


def test_published_risks_are_calibrated_and_beat_the_benchmark():
    c = pd.read_csv(APP / "risk_calibration.csv")
    assert (c["predicted"] - c["observed"]).abs().max() < 0.03
    m = json.loads((APP / "models.json").read_text())["risk"]
    assert m["model"] < 0.75 * m["network_average"]
