"""Interactive London map drawn on a canvas, with the street data embedded so it needs no tile server.

Two modes: `replay` animates every hire on one day; `stations` draws circles and flow lines.
"""
import base64
import json
from functools import lru_cache

import numpy as np

from cycles.db import ROOT


def xy(lat, lon):
    """Metres from central London, the projection used by cycles/basemap.py."""
    return round((lon + 0.12) * 69300), round((51.51 - lat) * 111200)


@lru_cache(maxsize=1)
def _template():
    page = (ROOT / "cycles/canvas.html").read_text(encoding="utf-8")
    return page.replace("__BASEMAP__", (ROOT / "data/london.json").read_text(encoding="utf-8").replace("<", r"\u003c"))


def _page(data):
    return _template().replace("__DATA__", json.dumps(data, separators=(",", ":")).replace("<", r"\u003c"))


def stations(points, lines=(), legend=(), focus=None):
    """points: (lat, lon, radius, colour, tooltip). lines: (from, to, width, colour), as positions in points."""
    s = [[*xy(p[0], p[1]), round(float(p[2]), 1), p[3], p[4]] for p in points]
    return _page({"mode": "stations", "stations": s, "lines": [list(x) for x in lines], "legend": list(legend),
                  "focus": [s[i] for i in focus] if focus else None})


def replay(trips, stations_, start=390):
    """trips: start_min, minutes, from_id, to_id, ebike, sorted by start. Hires over three hours are left out."""
    pos = {s: i for i, s in enumerate(stations_["station_id"])}
    t = trips[trips["from_id"].isin(pos) & trips["to_id"].isin(pos) & (trips["minutes"] <= 180)]

    def pack(v):
        return base64.b64encode(np.asarray(v, dtype="<u2").tobytes()).decode()

    s = [[*xy(r.lat, r.lon), 1, "#48626A", r.station] for r in stations_.itertuples()]
    return _page({"mode": "replay", "stations": s, "lines": [], "start": start,
                  "s": pack(t["start_min"]), "m": pack(t["minutes"]), "a": pack(t["from_id"].map(pos)),
                  "b": pack(t["to_id"].map(pos)), "e": pack(t["ebike"].astype(int)),
                  "legend": [["#FF7A5C", "Station has lost bikes since midnight"], ["#5BB8FF", "Station has gained bikes"]]})
