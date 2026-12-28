"""Refresh the small public reference tables separately from the journey archive."""
import json
from urllib.request import Request, urlopen

import pandas as pd

from cycles.db import ROOT


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": "LondonCycleHire/1.0 (github.com/obaid-raja/london-cycle-hire)"}), timeout=60) as response:
        return json.load(response)


def refresh():
    points = fetch("https://api.tfl.gov.uk/BikePoint")
    rows = []
    for point in points:
        props = {p["key"]: p["value"] for p in point["additionalProperties"]}
        if props.get("TerminalName"):
            rows.append((props["TerminalName"], point["lat"], point["lon"]))
    stations = pd.DataFrame(rows, columns=["station_id", "lat", "lon"]).sort_values("station_id")
    weather = pd.DataFrame(fetch(
        "https://archive-api.open-meteo.com/v1/archive?latitude=51.507&longitude=-0.128"
        "&start_date=2024-06-01&end_date=2026-05-31&daily=temperature_2m_mean,precipitation_sum"
        "&timezone=Europe%2FLondon")["daily"])
    if not len(stations) or stations.station_id.duplicated().any():
        raise ValueError("Missing or duplicate TfL terminal IDs")
    if weather.time.tolist() != pd.date_range("2024-06-01", "2026-05-31").strftime("%Y-%m-%d").tolist() or weather.isna().any().any():
        raise ValueError("Incomplete weather archive")
    stations.to_csv(ROOT / "data/stations.csv", index=False)
    weather.to_csv(ROOT / "data/weather.csv", index=False)


if __name__ == "__main__":
    refresh()
