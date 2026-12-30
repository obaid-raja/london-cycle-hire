"""Every page must work with TfL and weather feeds up, and with both down."""
import json

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from cycles import canvas, forecast, live
from cycles.db import ROOT

PAGES = ["Replay a day", "Live network", "Stations", "Plan a ride", "Demand", "How it works"]


def _feed():
    d = pd.read_csv(ROOT / "data/app/docks.csv", dtype={"station_id": str})
    d["bikes"] = d["docks"] // 2
    return d.assign(ebikes=1, free=d["docks"] - d["bikes"])


def _weather(days=7):
    i = pd.date_range(pd.Timestamp.now().normalize(), periods=days, name="day")
    return pd.DataFrame({"temp": 9.0, "rain": 1.0, "wind": 15.0}, index=i)


def _down(*a, **k):
    raise OSError("offline")


@pytest.mark.parametrize("online", [True, False], ids=["online", "offline"])
@pytest.mark.parametrize("page", PAGES)
def test_page(page, online, monkeypatch):
    monkeypatch.setattr(live, "fetch", _feed if online else _down)
    monkeypatch.setattr(forecast, "live_weather", _weather if online else _down)
    st.cache_data.clear()
    a = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90)
    a.session_state["page"] = page
    a.run()
    assert not a.exception, a.exception
    assert bool(a.warning) == (page == "Live network" and not online)


def test_live_feed_parsing():
    def point(**k):
        base = {"TerminalName": "1023", "Installed": "true", "Locked": "false", "NbBikes": "4", "NbEBikes": "1", "NbEmptyDocks": "14", "NbDocks": "19"}
        return {"commonName": "River Street , Clerkenwell", "lat": 51.5, "lon": -.1, "additionalProperties": [{"key": a, "value": b} for a, b in (base | k).items()]}
    s = live.parse([point(), point(TerminalName="2", Locked="true"), point(TerminalName="3", Installed="false")])
    assert s.to_dict("records") == [{"station_id": "001023", "name": "River Street, Clerkenwell", "lat": 51.5, "lon": -.1, "bikes": 4, "ebikes": 1, "free": 14, "docks": 19}]


def test_map_page_escapes_names_and_needs_no_network():
    html = canvas.stations([(51.5, -.1, 5, "#fff", "</script><b>x")])
    assert "</script><b>" not in html and "__DATA__" not in html and "https://" not in html.split("<script>")[1].split("const M=")[0]


def test_replay_days_match_the_published_totals():
    t = pd.read_parquet(ROOT / "data/app/replay_trips.parquet").groupby("day").size()
    d = pd.read_parquet(ROOT / "data/app/replay_days.parquet").set_index("day")["hires"]
    assert t.to_dict() == d.to_dict()
    n = json.loads((ROOT / "outputs/tables/headline_numbers.json").read_text())["journeys_clean"]
    assert pd.read_parquet(ROOT / "data/app/pulse.parquet")["hires"].sum() == n
