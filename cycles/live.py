"""TfL's live feed: bikes and free docks at every station right now."""
import json
import urllib.request

import pandas as pd

URL = "https://api.tfl.gov.uk/BikePoint"


def parse(points):
    rows = []
    for p in points:
        v = {a["key"]: a["value"] for a in p["additionalProperties"]}
        if not v.get("TerminalName") or v.get("Installed") != "true" or v.get("Locked") == "true":
            continue
        rows.append({"station_id": v["TerminalName"].zfill(6), "name": " ".join(p["commonName"].replace(" ,", ",").split()),
                     "lat": p["lat"], "lon": p["lon"], "bikes": int(v["NbBikes"]), "ebikes": int(v.get("NbEBikes") or 0),
                     "free": int(v["NbEmptyDocks"]), "docks": int(v["NbDocks"])})
    return pd.DataFrame(rows).drop_duplicates("station_id", ignore_index=True)


def fetch(timeout=12):
    req = urllib.request.Request(URL, headers={"User-Agent": "LondonCycleHire/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return parse(json.load(r))
